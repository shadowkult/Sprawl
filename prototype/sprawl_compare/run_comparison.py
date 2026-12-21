#!/usr/bin/env python3
"""
Run the fixed 3B-vs-7B comparison query set against a llama-server chat endpoint
and append one JSON line per call to a JSONL log.

Stdlib only (Python 3.12). Examples:
  python3 run_comparison.py --label 3b --url http://127.0.0.1:8080/v1/chat/completions --out run_3b.jsonl
  python3 run_comparison.py --label 7b-cpu --url http://127.0.0.1:8080/v1/chat/completions --out run_7b_cpu.jsonl
"""
import argparse
import json
import re
import sqlite3
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

ROUTER_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "mode": {"type": "string", "enum": ["direct", "verify_dag"]},
        "search_query": {"type": "string"},
        "reason": {"type": "string"},
    },
    "required": ["mode", "search_query", "reason"],
    "additionalProperties": False,
}

JACK_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["PASS", "FLAG"]},
        "constraints_checked": {"type": "array", "items": {"type": "string"}},
        "findings": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["status", "constraints_checked", "findings"],
    "additionalProperties": False,
}

WINTERMUTE_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "bottleneck": {"type": "string"},
        "verdict": {"type": "string", "enum": ["PROCEED", "HALT"]},
        "next_check": {"type": "string"},
    },
    "required": ["bottleneck", "verdict", "next_check"],
    "additionalProperties": False,
}

SCHEMAS = {"router": ROUTER_SCHEMA, "jack": JACK_SCHEMA, "wintermute": WINTERMUTE_SCHEMA}


def mem_available_mb() -> int:
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) // 1024
    except OSError:
        pass
    return -1


def server_peak_rss_mb(pid: Optional[int]) -> int:
    if not pid:
        return -1
    try:
        with open(f"/proc/{pid}/status", "r", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("VmHWM:"):
                    return int(line.split()[1]) // 1024
    except OSError:
        pass
    return -1


def fetch_fts5_snippets(db_path: Optional[str], query: str, limit: int = 2) -> List[str]:
    if not db_path:
        return []
    terms = re.findall(r"[A-Za-z0-9_]+", query)
    if not terms:
        return []
    fts_query = " OR ".join(f"{t}*" for t in terms[:6])
    try:
        conn = sqlite3.connect(db_path)
        rows = conn.execute(
            """
            SELECT id, title, snippet(notes_fts, 3, '>>>', '<<<', '...', 24)
            FROM notes_fts
            WHERE notes_fts MATCH ?
            ORDER BY bm25(notes_fts, 10.0, 5.0, 1.0)
            LIMIT ?;
            """,
            (fts_query, limit),
        ).fetchall()
        conn.close()
        return [f"[{r[0]} | {r[1]}]: {r[2]}" for r in rows]
    except sqlite3.Error:
        return []


def call_llama(url: str, system_prompt: str, user_prompt: str,
               max_tokens: int = 350, json_schema: Optional[Dict[str, Any]] = None,
               timeout: int = 180) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.2,
        "max_tokens": max_tokens,
    }
    if json_schema is not None:
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "cmp_step", "strict": True, "schema": json_schema},
        }
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise RuntimeError(f"llama-server unreachable at {url}: {exc}") from exc
    wall = time.perf_counter() - t0
    usage = body.get("usage", {}) or {}
    timings = usage.get("timings", {}) or {}
    return {
        "content": body["choices"][0]["message"]["content"],
        "wall_s": round(wall, 3),
        "prompt_tokens": usage.get("prompt_tokens", 0),
        "completion_tokens": usage.get("completion_tokens", 0),
        "tok_s_gen": round(timings.get("predicted_per_second", 0.0), 2),
        "tok_s_prompt": round(timings.get("prompt_per_second", 0.0), 2),
    }


STOPWORDS = {"the", "and", "for", "with", "from", "that", "this", "not", "are", "was", "has", "but"}


def snippet_overlap(answer: str, snippets: List[str]) -> Optional[float]:
    if not snippets:
        return None
    words = set(re.findall(r"[a-z0-9]+", " ".join(snippets).lower())) - STOPWORDS
    if not words:
        return None
    ans = answer.lower()
    return round(sum(1 for w in words if w in ans) / len(words), 3)


def json_ok(text: str) -> bool:
    try:
        json.loads(text)
        return True
    except (json.JSONDecodeError, TypeError):
        return False


def run_query(q: Dict[str, Any], args: argparse.Namespace, snippets: List[str]) -> Dict[str, Any]:
    task = q["task"]
    rec: Dict[str, Any] = {
        "run": args.label, "q_id": q["id"], "task": task,
        "mem_before_mb": mem_available_mb(),
        "mem_after_mb": -1,
        "server_peak_rss_mb": server_peak_rss_mb(args.server_pid),
        "wall_s": 0.0, "tok_s_gen": 0.0,
        "prompt_tokens": 0, "completion_tokens": 0,
        "json_valid": None, "snippet_overlap": None, "quality": None,
        "answer_chars": 0, "notes": "",
    }
    ctx = "\n".join(snippets) if snippets else "(No local FTS5 snippets matched.)"

    if task == "verify":
        t0 = time.perf_counter()
        jack = call_llama(args.url,
                          "You are Automatic Jack (Hardware & Cleanroom Tolerances). Audit and return JSON matching the schema.",
                          f"Context:\n{ctx}\n\nAudit Target: {q['prompt']}",
                          max_tokens=220, json_schema=JACK_SCHEMA)
        winter = call_llama(args.url,
                            "You are Wintermute (First-Principles De-Risking). Identify the single hardest bottleneck and issue PROCEED or HALT. Return JSON.",
                            f"Target: {q['prompt']}\nHardware Audit JSON: {jack['content']}",
                            max_tokens=180, json_schema=WINTERMUTE_SCHEMA)
        final = call_llama(args.url,
                           "You are the Lagosian Librarian. Synthesize the two findings concisely.",
                           f"Query: {q['prompt']}\nJack Audit: {jack['content']}\nWintermute Verdict: {winter['content']}",
                           max_tokens=350)
        total_s = time.perf_counter() - t0
        total_toks = jack["completion_tokens"] + winter["completion_tokens"] + final["completion_tokens"]
        rec.update(
            wall_s=round(total_s, 3),
            tok_s_gen=round(total_toks / max(total_s, 1e-9), 2),
            json_valid=(json_ok(jack["content"]) and json_ok(winter["content"])),
            answer_chars=len(final["content"]),
            notes=(f"jack={jack['wall_s']}s winter={winter['wall_s']}s final={final['wall_s']}s"),
        )
        if args.answers_dir:
            with open(f"{args.answers_dir}/{args.label}_q{q['id']:02d}_verify.txt", "w", encoding="utf-8") as fh:
                fh.write(final["content"])
    else:
        schema = SCHEMAS.get(q.get("schema"))
        sys_p = ("Return JSON only, matching the schema."
                 if schema else
                 "You are the Lagosian Librarian. Answer concisely and strictly from the provided context.")
        res = call_llama(args.url, sys_p, f"Context:\n{ctx}\n\nQuery: {q['prompt']}",
                         max_tokens=q.get("max_tokens", 350), json_schema=schema)
        rec.update(
            wall_s=res["wall_s"], tok_s_gen=res["tok_s_gen"],
            prompt_tokens=res["prompt_tokens"], completion_tokens=res["completion_tokens"],
            answer_chars=len(res["content"]),
        )
        if schema:
            rec["json_valid"] = json_ok(res["content"])
        rec["snippet_overlap"] = snippet_overlap(res["content"], snippets)
        if args.answers_dir:
            with open(f"{args.answers_dir}/{args.label}_q{q['id']:02d}_{task}.txt", "w", encoding="utf-8") as fh:
                fh.write(res["content"])

    rec["mem_after_mb"] = mem_available_mb()
    return rec


def main() -> None:
    ap = argparse.ArgumentParser(description="3B vs 7B comparison runner")
    ap.add_argument("--label", required=True, help="Run label, e.g. 3b or 7b-cpu")
    ap.add_argument("--url", default="http://127.0.0.1:8080/v1/chat/completions")
    ap.add_argument("--queries", default="comparison_queries.json")
    ap.add_argument("--db", default=None, help="SQLite FTS5 vault path")
    ap.add_argument("--out", required=True, help="JSONL log to append to")
    ap.add_argument("--answers-dir", default=None, help="Directory for raw answers (manual quality scoring)")
    ap.add_argument("--server-pid", type=int, default=None, help="llama-server PID for peak-RSS logging")
    args = ap.parse_args()

    with open(args.queries, "r", encoding="utf-8") as fh:
        queries = json.load(fh)

    with open(args.out, "a", encoding="utf-8") as out:
        for q in queries:
            snippets = fetch_fts5_snippets(args.db, q["prompt"], limit=2)
            rec = run_query(q, args, snippets)
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(f"[{args.label}] q{q['id']:02d} {q['task']:<7} wall={rec['wall_s']}s tok/s={rec['tok_s_gen']}")


if __name__ == "__main__":
    main()

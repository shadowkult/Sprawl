#!/usr/bin/env python3
"""sprawl_twin_chat.py — headless text-only twin seat.

Usage: python3 sprawl_twin_chat.py --name ben [--core http://127.0.0.1:11435/v1/chat/completions] [--card persona-ben.md]

Plain stdin/stdout: type a line, get the chair's reply. Every exchange is
receipted to ~/.sprawl/twin-ledger.jsonl (sha-chained). No GUI, so the
cockpit stays free and the same widget runs on Victus and Omen.
"""
import argparse, json, hashlib, os, time, urllib.request

CARDS = {
    "ben": "You are BEN, the direct twin seat. Terse, technical, answers first, asks second.",
    "freddie": "You are FREDDIE, the reflective twin seat. Thoughtful, questions assumptions, proposes alternatives.",
}

def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()

def receipt(ledger, prev, event, detail):
    r = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "event": event,
         "detail": detail, "prev": prev, "sha": ""}
    r["sha"] = sha(json.dumps(r, sort_keys=True))
    with open(ledger, "a") as f:
        f.write(json.dumps(r) + "\n")
    return r["sha"]

def ask(core, name, card, history):
    body = {"model": "local", "messages": [{"role": "system", "content": card}] + history,
            "temperature": 0.7, "max_tokens": 512}
    req = urllib.request.Request(core, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["choices"][0]["message"]["content"]

HEDGES = ("maybe", "perhaps", "might", "i think", "sort of", "kind of", "arguably")

def drift_report(ledger):
    import re
    per = {}
    with open(ledger) as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            if r["event"] != "exchange":
                continue
            d = per.setdefault(r["detail"]["name"], {"n": 0, "chars": 0, "questions": 0, "hedges": 0})
            out = r["detail"]["out"]
            d["n"] += 1
            d["chars"] += len(out)
            d["questions"] += out.count("?")
            d["hedges"] += sum(out.lower().count(h) for h in HEDGES)
    print("== twin drift report ==")
    for name, d in per.items():
        if not d["n"]:
            continue
        avg = d["chars"] / d["n"]
        q = d["questions"] / d["n"]
        h = d["hedges"] / d["n"]
        score = round(100 * (h + 0.5 * q) / (avg / 100 + 1), 1)
        print(f"{name:8s} n={d['n']:3d} avg_chars={avg:6.0f} q/exch={q:.2f} hedge/exch={h:.2f} drift_score={score}")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="ben", choices=sorted(CARDS))
    ap.add_argument("--core", default=os.environ.get("SPRAWL_CORE_URL", "http://127.0.0.1:11435/v1/chat/completions"))
    ap.add_argument("--card", default=None)
    ap.add_argument("--report", action="store_true", help="print drift report from the ledger and exit")
    a = ap.parse_args()
    ledger = os.path.expanduser("~/.sprawl/twin-ledger.jsonl")
    if a.report:
        drift_report(ledger)
        return
    card = open(a.card).read() if a.card else CARDS[a.name]
    ledger = os.path.expanduser("~/.sprawl/twin-ledger.jsonl")
    os.makedirs(os.path.dirname(ledger), exist_ok=True)
    prev = ""
    if os.path.exists(ledger):
        with open(ledger) as f:
            lines = [l for l in f if l.strip()]
        if lines:
            prev = json.loads(lines[-1])["sha"]
    prev = receipt(ledger, prev, "session_open", {"name": a.name, "core": a.core})
    print(f"[twin:{a.name}] core={a.core} ledger={ledger} — Ctrl-D to quit")
    history = []
    while True:
        try:
            line = input(f"{a.name}> ")
        except EOFError:
            break
        if not line.strip():
            continue
        history.append({"role": "user", "content": line})
        try:
            reply = ask(a.core, a.name, card, history)
        except Exception as e:
            reply = f"[core error: {e}]"
        history.append({"role": "assistant", "content": reply})
        print(reply)
        prev = receipt(ledger, prev, "exchange", {"name": a.name, "in": line[:200], "out": reply[:200]})
    receipt(ledger, prev, "session_close", {"name": a.name})

if __name__ == "__main__":
    main()

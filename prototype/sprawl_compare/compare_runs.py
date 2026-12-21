#!/usr/bin/env python3
"""
Summarize run_*.jsonl logs produced by run_comparison.py into a comparison table.

Stdlib only. Usage:
  python3 compare_runs.py run_3b.jsonl run_7b_cpu.jsonl [run_7b_gpu.jsonl]
"""
import argparse
import json
import statistics
import sys
from collections import defaultdict
from typing import Any, Dict, List


def med(xs: List[float]) -> Any:
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 2) if xs else None


def mean(xs: List[float]) -> Any:
    xs = [x for x in xs if x is not None]
    return round(statistics.mean(xs), 2) if xs else None


def pct(xs: List[bool]) -> Any:
    xs = [x for x in xs if x is not None]
    return f"{100.0 * sum(xs) / len(xs):.0f}%" if xs else "n/a"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("logs", nargs="+")
    args = ap.parse_args()

    runs: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for path in args.logs:
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    rec = json.loads(line)
                    runs[rec["run"]].append(rec)

    if not runs:
        sys.exit("no records found")

    tasks = ["direct", "fts5", "json", "long", "verify"]
    header = f"{'run':<10} {'n':>3} {'tok/s all':>9} {'wall direct':>11} {'wall verify':>11} {'json ok':>7} {'fts5 ovl':>8} {'mem min MB':>10} {'peak RSS':>8}"
    print(header)
    print("-" * len(header))
    for run in sorted(runs):
        recs = runs[run]
        direct = [r for r in recs if r["task"] == "direct"]
        verify = [r for r in recs if r["task"] == "verify"]
        jsonrecs = [r for r in recs if r["json_valid"] is not None]
        ftsrecs = [r for r in recs if r["task"] == "fts5" and r["snippet_overlap"] is not None]
        mems = [r["mem_after_mb"] for r in recs if r["mem_after_mb"] and r["mem_after_mb"] > 0]
        peaks = [r["server_peak_rss_mb"] for r in recs if r.get("server_peak_rss_mb", -1) > 0]
        print(f"{run:<10} {len(recs):>3} {med([r['tok_s_gen'] for r in recs]):>9} "
              f"{med([r['wall_s'] for r in direct]):>11} {med([r['wall_s'] for r in verify]):>11} "
              f"{pct([r['json_valid'] for r in jsonrecs]):>7} {mean([r['snippet_overlap'] for r in ftsrecs]):>8} "
              f"{min(mems) if mems else 'n/a':>10} {max(peaks) if peaks else 'n/a':>8}")

    print()
    for run in sorted(runs):
        recs = runs[run]
        print(f"--- {run} per-task ---")
        for task in tasks:
            sub = [r for r in recs if r["task"] == task]
            if not sub:
                continue
            print(f"  {task:<7} n={len(sub):>2} tok/s={med([r['tok_s_gen'] for r in sub])} "
                  f"wall={med([r['wall_s'] for r in sub])}s "
                  f"json={pct([r['json_valid'] for r in sub if r['json_valid'] is not None])} "
                  f"overlap={mean([r['snippet_overlap'] for r in sub if r['snippet_overlap'] is not None])}")

    print()
    print("Decision hints (criteria agreed in protocol):")
    base = runs.get("3b") or next(iter(runs.values()))
    base_direct_tok = med([r["tok_s_gen"] for r in base if r["task"] == "direct"]) or 0.0
    for run in sorted(runs):
        recs = runs[run]
        tok = med([r["tok_s_gen"] for r in recs if r["task"] == "direct"]) or 0.0
        ratio = round(tok / base_direct_tok, 2) if base_direct_tok else 0.0
        print(f"  {run:<10} direct tok/s vs baseline: {ratio}x")


if __name__ == "__main__":
    main()

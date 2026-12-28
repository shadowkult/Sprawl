#!/usr/bin/env python3
"""markovchat_digest.py — weekly read-only digest of MarkovChat/MarkovExperiment activity.
Writes a receipt row to the delegate ledger; never writes to the source repo.
State (last-run ISO timestamp) lives in last_run.txt next to this script.
"""
import json, pathlib, subprocess, sys, time

ROOT = pathlib.Path(__file__).resolve().parent
REPO = "shadowkult/MarkovExperiment"
STATE = ROOT / "last_run.txt"
LEDGER = ROOT.parent / "ledger.jsonl"

def gh(args):
    return subprocess.run(["gh", "api", args], capture_output=True, text=True, check=True).stdout

def main():
    since = STATE.read_text().strip() if STATE.exists() else time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 7*86400))
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    commits = json.loads(gh(f"repos/{REPO}/commits?since={since}&per_page=20"))
    issues = json.loads(gh(f"repos/{REPO}/issues?state=all&since={since}&per_page=20"))
    digest = {
        "ts": now, "event": "markovchat_digest", "repo": REPO, "since": since,
        "new_commits": len(commits), "new_issues": len(issues),
        "highlights": [c["commit"]["message"].splitlines()[0][:80] for c in commits[:5]],
    }
    with LEDGER.open("a") as f:
        f.write(json.dumps(digest) + "\n")
    STATE.write_text(now)
    print(json.dumps(digest, indent=1)[:800])
    return 0

if __name__ == "__main__":
    sys.exit(main())

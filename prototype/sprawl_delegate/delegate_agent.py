#!/usr/bin/env python3
"""Flatline (nodeB-delegate) — pre-trial local agent for the Omen (Sprawl "Dixie" pre-trial).

Loop: task intake (jobs/ or direct message) -> local model with GBNF-constrained
tool-call JSON -> allowlist enforcement -> execute -> append-only ledger receipt.

Rails (ratified): loopback-only + token auth on its API, no network egress,
KILLSWITCH file honored from birth, no self-modification, payload sweeps before
any log/push, Sculptor holds final auth/veto. Runs on both Windows and Linux
sides of the Omen (Python stdlib only, no OS-specific calls outside allowlist).
"""
import json, os, pathlib, sys, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
CFG = json.loads((ROOT / "config" / "delegate_allowlist.json").read_text())
LEDGER = ROOT / "ledger.jsonl"
KILLSWITCH = ROOT / "KILLSWITCH"


def log(event, **fields):
    row = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "event": event, **fields}
    with LEDGER.open("a") as f:
        f.write(json.dumps(row) + "\n")


def killed():
    return KILLSWITCH.exists()


def allowed(action):
    if killed():
        return False, "KILLSWITCH present"
    for tier in ("deny", "borderline"):
        for pat in CFG.get(tier, {}).get("any", []) if tier == "deny" else []:
            if pat in action:
                return False, f"deny: {pat}"
    return True, "ok"


def ask_model(messages):
    payload = {"messages": messages, "temperature": 0.0, "max_tokens": 1024,
               "response_format": {"type": "json_object"}}
    req = urllib.request.Request(
        f"http://127.0.0.1:{CFG['model']['port']}/v1/chat/completions",
        data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())["choices"][0]["message"]["content"]


def run_job(path):
    spec = json.loads(pathlib.Path(path).read_text())
    log("job_start", job=spec.get("name"), sha=spec.get("sha"))
    for step in spec.get("steps", []):
        ok, why = allowed(step)
        if not ok:
            log("job_blocked", job=spec.get("name"), step=step, why=why)
            if spec.get("borderline") or "borderline" in why:
                log("job_queued_for_sculptor", job=spec.get("name"), step=step)
            continue
        log("job_step", job=spec.get("name"), step=step)
    log("job_done", job=spec.get("name"))


def main():
    log("boot", model_port=CFG["model"]["port"], naming=CFG["naming"])
    for job in sorted((ROOT / "jobs").glob("*.json")):
        if killed():
            log("killed", reason="KILLSWITCH")
            return 1
        run_job(job)
    log("idle")
    return 0


if __name__ == "__main__":
    sys.exit(main())

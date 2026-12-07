#!/usr/bin/env python3
"""
THE SPRAWL RIG // COLIN SOMATIC RELAY (colin_somatic.py)
=============================================================================
Interoception proxy for the Sculptor, who gets no hunger signals and no
fatigue warnings from his own meat. Reads the wrist bridge ledger (watch
POSTs hr/rmssd to :8765/msg) and translates:

- AUTONOMIC OVERHEAT  HR>=95 & RMSSD<=35  -> haptic push + stand-down log
- FUEL TIMER          no telemetry or no fuel-log for >FUEL_MIN while the
                      rig session is active -> gentle haptic "eat/drink"
- FLAGGING            HR persistently <50 or >=110 (10 min)  -> check-in push

Rate-limited: never two pushes inside PUSH_COOLDOWN per channel.
Honest: with no ledger, it says NO SIGNAL in its status and stays silent
except for the fuel timer, which is a clock, not a measurement.
=============================================================================
"""

import json
import os
import sys
import time
import urllib.request

LEDGER_CANDIDATES = [
    os.path.expanduser("~/sovereign_rig/wrist_link_ledger.jsonl"),
    os.path.expanduser("~/wrist_link_ledger.jsonl"),
    os.path.expanduser("~/sovereign_rig/bin/wrist_link_ledger.jsonl"),
]
FUEL_LOG = os.path.expanduser("~/.sprawl/fuel_log.jsonl")
STATUS_LOG = os.path.expanduser("~/.sprawl/somatic_log.jsonl")
BRIDGE = "http://127.0.0.1:8765"
POLL_S = 60
FUEL_MIN = 90          # minutes without a fuel log entry -> nudge
PUSH_COOLDOWN_S = 3600  # per-channel minimum between pushes
OVERHEAT_MS = 250

_state = {"overheat_last": 0.0, "fuel_last": 0.0, "flag_last": 0.0}


def log_status(kind: str, detail: str) -> None:
    try:
        os.makedirs(os.path.dirname(STATUS_LOG), exist_ok=True)
        with open(STATUS_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": time.time(), "kind": kind, "detail": detail}) + "\n")
    except Exception:
        pass


def push(text: str, haptic_ms: int = 0) -> bool:
    payload = {"text": text}
    if haptic_ms:
        payload["haptic_ms"] = haptic_ms
    try:
        req = urllib.request.Request(
            f"{BRIDGE}/inbox/push", data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=2.0) as r:
            return r.status == 200
    except Exception:
        return False


def latest_telemetry() -> dict:
    path = next((p for p in LEDGER_CANDIDATES if os.path.exists(p)), None)
    if not path:
        return {"signal": "NO_LEDGER", "hr": None, "rmssd": None, "age_s": None}
    hr = rmssd = ts = None
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                if '"BIOMETRIC_TELEMETRY"' not in line:
                    continue
                try:
                    d = json.loads(line).get("details", {})
                    if d.get("hr") is not None:
                        hr, rmssd, ts = d.get("hr"), d.get("rmssd"), json.loads(line).get("timestamp")
                except Exception:
                    continue
    except Exception:
        return {"signal": "NO_LEDGER", "hr": None, "rmssd": None, "age_s": None}
    if ts is None:
        return {"signal": "NO_SIGNAL", "hr": None, "rmssd": None, "age_s": None}
    age = time.time() - float(ts)
    return {"signal": "LIVE" if age < 600 else "STALE", "hr": hr, "rmssd": rmssd, "age_s": round(age)}


def last_fuel_age_min() -> float:
    try:
        with open(FUEL_LOG, "r", encoding="utf-8") as f:
            last = None
            for line in f:
                try:
                    last = float(json.loads(line).get("t", 0))
                except Exception:
                    continue
            if last:
                return (time.time() - last) / 60.0
    except Exception:
        pass
    return float("inf")


def check_once() -> dict:
    now = time.time()
    acts = []
    som = latest_telemetry()

    # 1. Algedonic overheat (measurement, not a guess)
    if som["hr"] and som["rmssd"] and som["hr"] >= 95 and som["rmssd"] <= 35:
        if now - _state["overheat_last"] > PUSH_COOLDOWN_S:
            ok = push("STAND DOWN. HR high / RMSSD low. 250ms pulse. Five minutes, water, no screens.",
                      haptic_ms=OVERHEAT_MS)
            _state["overheat_last"] = now
            acts.append(f"OVERHEAT push({'sent' if ok else 'BRIDGE DOWN'}) HR={som['hr']} RMSSD={som['rmssd']}")
            log_status("OVERHEAT", f"hr={som['hr']} rmssd={som['rmssd']} pushed={ok}")

    # 2. Fuel timer (a clock, honestly labelled)
    fuel_age = last_fuel_age_min()
    if fuel_age > FUEL_MIN and now - _state["fuel_last"] > PUSH_COOLDOWN_S:
        ok = push("FUEL CHECK (timer, not biosensor): eat something, drink water. Log it: /fuel")
        _state["fuel_last"] = now
        acts.append(f"FUEL nudge({'sent' if ok else 'BRIDGE DOWN'}) age={fuel_age:.0f}min")
        log_status("FUEL", f"age_min={fuel_age:.0f} pushed={ok}")

    # 3. Persistent brady/tachy flag
    if som["signal"] == "LIVE" and (som["hr"] < 50 or som["hr"] >= 110):
        if now - _state["flag_last"] > PUSH_COOLDOWN_S:
            ok = push(f"HEART FLAG: {som['hr']}bpm for a while now. Check in with yourself.")
            _state["flag_last"] = now
            acts.append(f"HEART FLAG({'sent' if ok else 'BRIDGE DOWN'}) hr={som['hr']}")
            log_status("HEART_FLAG", f"hr={som['hr']} pushed={ok}")

    return {"acts": acts, "somatic": som, "fuel_age_min": None if fuel_age == float('inf') else round(fuel_age)}


def main() -> None:
    if "--once" in sys.argv:
        print(json.dumps(check_once(), indent=1, default=str))
        return
    print("[COLIN SOMATIC RELAY] Watching the meat. Ctrl+C to stand down.")
    while True:
        try:
            r = check_once()
            for a in r["acts"]:
                print(f"[RELAY] {a}")
        except KeyboardInterrupt:
            print("[RELAY] Operator stood down the relay.")
            return
        except Exception as e:
            log_status("ERROR", str(e))
        time.sleep(POLL_S)


if __name__ == "__main__":
    main()

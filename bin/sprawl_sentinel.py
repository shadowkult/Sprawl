#!/usr/bin/env python3
"""
THE SPRAWL RIG // SPRAWL SENTINEL v2 // AUTOKILL-AWARE AUTOLAUNCH WATCHDOG
==========================================================================
Redeemed from quarantine (the original sprawl_sentinel.py, legacy v1).

Doctrine:
  - Launches the cockpit and watches it.
  - CLEAN exit (code 0, operator closed the window): stand down. The
    operator is the gate; the sentinel does not resurrect against their will.
  - ABNORMAL death (SIGKILL / OOM / crash): log, cool down, relaunch. The
    cockpit restores its session checkpoint on startup (Rung 4).
Run:  python3 ~/sovereign_rig/bin/sprawl_sentinel.py
Stop: Ctrl+C (never kills the cockpit itself).
"""

import subprocess
import sys
import time

COCKPIT_CMD = [sys.executable, sys.argv[1] if len(sys.argv) > 1 else "/mnt/c/sprawlstaging/sprawl_v7.py"]
COOLDOWN_S = 3.0

def main():
    print("[SENTINEL v2] Watching the cockpit. Ctrl+C to stand down.", flush=True)
    while True:
        t0 = time.time()
        try:
            code = subprocess.call(COCKPIT_CMD)
        except KeyboardInterrupt:
            print("[SENTINEL v2] Operator stood down the sentinel.", flush=True)
            return 0
        dt = time.time() - t0
        if code == 0:
            print(f"[SENTINEL v2] Clean exit after {dt:.0f}s. Standing down.", flush=True)
            return 0
        tag = "OOM KILL (SIGKILL)" if code in (-9, 137) else f"ABNORMAL DEATH (exit {code})"
        print(f"[SENTINEL v2] {tag} after {dt:.0f}s. Relaunching in {COOLDOWN_S:.0f}s...", flush=True)
        time.sleep(COOLDOWN_S)

if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("[SENTINEL v2] Stood down.", flush=True)
        sys.exit(0)

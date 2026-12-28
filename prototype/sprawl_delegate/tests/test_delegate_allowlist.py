#!/usr/bin/env python3
"""Tests for the nodeB-delegate allowlist + kill-switch. Run: python3 tests/test_delegate_allowlist.py"""
import importlib.util, json, pathlib, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("delegate_agent", ROOT / "delegate_agent.py")
da = importlib.util.module_from_spec(spec)
spec.loader.exec_module(da)

FAILS = []
def check(label, cond):
    print(("PASS " if cond else "FAIL ") + label)
    if not cond:
        FAILS.append(label)

check("killswitch blocks everything", (lambda: (da.KILLSWITCH.touch(), da.allowed("git status")[0] is False, da.KILLSWITCH.unlink())[1])())
ok, _ = da.allowed("git -C clone status")
check("allow-tier read passes when not killed", ok)
ok, why = da.allowed("git push --force")
check("deny-tier force-push blocked", not ok)
ok, why = da.allowed("cat EXOCORTEX.md")
check("deny-tier codex read blocked", not ok)

cfg = json.loads((ROOT / "config" / "delegate_allowlist.json").read_text())
check("naming rule present (5-turn deferral)", "5 turns" in cfg["naming"] or "5-turn" in cfg["naming"])
check("model is pluggable (port configurable)", cfg["model"]["port"] in (11435, 11436))
check("comms tier = general messages only, no per-message auth but sweeps apply",
      "sweeps still apply" in cfg["allow"]["comms"][0])

sys.exit(1 if FAILS else 0)

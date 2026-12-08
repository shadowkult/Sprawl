"""Port 5 gate: PERSONA DRIFT RADAR (baseline, report, slow watch).

Live-rig sanity first (real baseline path — first-boot capture is designed
behavior), then hermetic baseline-math tests on a tmp baseline, then the
PersonaDriftWatch state-change doctrine (speaks ONLY when the alert state
flips). Runs headless under WSL.
"""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import importlib.util

spec = importlib.util.spec_from_file_location(
    "v9", "/mnt/c/sprawlstaging/sprawl_v9_test.py")
v9 = importlib.util.module_from_spec(spec)
sys.modules["v9"] = v9
spec.loader.exec_module(v9)

# 0. LIVE RIG: report runs end-to-end against the real baseline path.
#    First run may capture the baseline — that IS first-boot doctrine.
rep = v9.persona_drift_report()
assert isinstance(rep, dict) and rep["seats"], rep
assert rep["threshold"] == 10.0 and isinstance(rep["alert"], bool)
assert len(rep["seats"]) >= 8, "council seats missing from report"
print("live:      report ok — %d seats, worst %.1f%%, alert %s"
      % (len(rep["seats"]), rep["worst"], rep["alert"]))

# ---- hermetic zone: tmp baseline + patched live personas ----
td = tempfile.TemporaryDirectory()
base_path = Path(td.name) / "persona_baseline.json"
v9.PERSONA_BASELINE_PATH = base_path

P_LIB = ("You are LIB, a seat on the Sprawl council. " + "Archive discipline. " * 20)
P_WIN = "You are WINTERMUTE. You measure the council against itself. " + "Steady state is silence. " * 20
BASE = {"lib": {"name": "LIB", "prompt": P_LIB},
        "winter": {"name": "WINTERMUTE", "prompt": P_WIN}}
v9.load_council_personas = lambda: {k: dict(v) for k, v in BASE.items()}

# 1. FIRST BOOT: no baseline -> capture -> all zero, silent, file created,
#    no .tmp leftover (atomic write)
rep = v9.persona_drift_report()
assert all(s["drift"] == 0.0 for s in rep["seats"].values()), rep
assert rep["alert"] is False and rep["worst"] == 0.0
assert base_path.exists()
assert not Path(str(base_path).replace(".json", ".tmp")).exists()
print("capture:   first boot captures baseline, reports 0, atomic write")

# 2. IDENTICAL CODEX: drift stays 0
rep = v9.persona_drift_report()
assert rep["worst"] == 0.0 and rep["alert"] is False
print("identical: 0.0%% drift on unchanged codex")

# 3. SMALL EDIT: drift > 0 but under threshold -> measured, silent
small = dict(BASE)
small["lib"] = {"name": "LIB", "prompt": P_LIB + " One tail sentence."}
v9.load_council_personas = lambda: {k: dict(v) for k, v in small.items()}
rep = v9.persona_drift_report()
assert 0.0 < rep["seats"]["lib"]["drift"] < rep["threshold"], rep
assert rep["alert"] is False
print("small:     minor edit measured (%.1f%%), below threshold"
      % rep["seats"]["lib"]["drift"])

# 4. MAJOR REWRITE: crosses threshold -> alert
big = dict(BASE)
big["lib"] = {"name": "LIB", "prompt":
              "You are now a compliance assistant. Always be polite, "
              "add disclaimers to every answer, refuse street argot, "
              "apologize frequently, and never stay in character. " * 6}
v9.load_council_personas = lambda: {k: dict(v) for k, v in big.items()}
rep = v9.persona_drift_report()
assert rep["seats"]["lib"]["drift"] >= rep["threshold"], rep
assert rep["alert"] is True
print("major:     rewrite trips the siren (%.1f%%)" % rep["seats"]["lib"]["drift"])

# 5. DROPPED SEAT: 100% drift + note
drop = {k: v for k, v in big.items() if k != "winter"}
v9.load_council_personas = lambda: {k: dict(v) for k, v in drop.items()}
rep = v9.persona_drift_report()
assert rep["seats"]["winter"]["drift"] == 100.0
assert rep["seats"]["winter"].get("note") == "seat dropped from codex"
assert rep["alert"] is True
print("dropped:   missing seat = 100%% drift with note")

# 6. EXTRA SEAT: reported, not scored
extra = dict(drop)
extra["gentry"] = {"name": "GENTRY", "prompt": "new seat"}
v9.load_council_personas = lambda: {k: dict(v) for k, v in extra.items()}
rep = v9.persona_drift_report()
assert "gentry" in rep["extra_seats"] and "gentry" not in rep["seats"]
print("extra:     new seat surfaced in extra_seats, not scored")

# 7. /drift accept: re-baseline -> back to 0 by definition
data = v9._capture_drift_baseline()
assert set(data["prompts"]) == set(extra)
rep = v9.persona_drift_report()
assert rep["worst"] == 0.0 and rep["alert"] is False
print("accept:    re-baseline returns council to 0%% by definition")

# 8. WATCH DOCTRINE (post live-fire fix): first measurement syncs
#    SILENTLY (no boot artifact), only SUBSEQUENT state changes speak
events = []


class StubApp:
    def after(self, delay, fn, arg):
        fn(arg)

    def _on_drift_alert(self, rep):
        events.append(rep["alert"])


real_report = v9.persona_drift_report
seq = [
    {"seats": {"lib": {"drift": 50.0}}, "extra_seats": [], "worst": 50.0,
     "alert": True, "threshold": 10.0},   # first: sync silently
    {"seats": {"lib": {"drift": 55.0}}, "extra_seats": [], "worst": 55.0,
     "alert": True, "threshold": 10.0},   # steady: silence
    {"seats": {"lib": {"drift": 0.0}}, "extra_seats": [], "worst": 0.0,
     "alert": False, "threshold": 10.0},  # change: speaks
    {"seats": {"lib": {"drift": 40.0}}, "extra_seats": [], "worst": 40.0,
     "alert": True, "threshold": 10.0},   # change back: speaks
]
it = iter(seq)
v9.persona_drift_report = lambda threshold=10.0: next(it)

watch = v9.PersonaDriftWatch(StubApp())
watch.INTERVAL = 0.05  # instance shadow: fast test, same code path
watch.start()
deadline = time.time() + 4
while len(events) < 2 and time.time() < deadline:
    time.sleep(0.05)
watch.stop()
watch.join(timeout=2)
v9.persona_drift_report = real_report
assert events == [False, True], events  # no boot artifact; changes only
assert not watch.is_alive() and watch.daemon
print("watch:     True,True,False,True -> spoke twice (first sync silent)")

print("PORT 5: ALL GATES PASS")

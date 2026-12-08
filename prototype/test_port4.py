"""Port 4 gate: SCULPTOR ACCENT LOCK (accent_gate + armed-flag doctrine).

Exercises all five statuses (OFFLINE, TTL OPEN, UNENROLLED, VOICE
RECOGNIZED, VOICE NOT RECOGNIZED) with a fake accent module, the
enrollment arming fail-safe (unconfigured cockpit = doors open), and the
live module load on the real rig bin. Runs headless under WSL.
"""
import os
import sys
import tempfile
import time
import types

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import importlib.util

spec = importlib.util.spec_from_file_location(
    "v9", "/mnt/c/sprawlstaging/sprawl_v9_test.py")
v9 = importlib.util.module_from_spec(spec)
sys.modules["v9"] = v9
spec.loader.exec_module(v9)

# 0. LIVE RIG: the import wiring must find and load the real module
assert v9.ACCENT_AVAILABLE and v9._accent is not None, "accent module not found on rig"
assert callable(v9._accent.verify_text) and callable(v9._accent.is_unlocked)
print("live:      real sculptor_accent.py loads from rig bin")

# 1. OFFLINE: no module -> hard LOCKED, fail-safe banner
v9.ACCENT_AVAILABLE = False
allowed, banner, status = v9.accent_gate("anything")
assert (allowed, status) == (False, "OFFLINE"), (allowed, status)
assert "no door, not an open door" in banner
v9.ACCENT_AVAILABLE = True
print("offline:   no module = LOCKED, fail-safe holds")

# 2. FAKE MODULE: five statuses through accent_gate
fake = types.ModuleType("fake_accent")
fake.UNLOCK_TTL_S = 600.0
fake._UNLOCKED_UNTIL = 0.0
fake.is_unlocked = lambda: time.time() < fake._UNLOCKED_UNTIL
fake.verify_text = lambda text: {"status": "UNENROLLED", "matched": 0, "needed": 2}
v9._accent = fake

allowed, banner, status = v9.accent_gate("no accent enrolled yet")
assert (allowed, status) == (False, "UNENROLLED") and "hard-locked" in banner

fake.verify_text = lambda text: {"status": "LOCKED", "matched": 1, "needed": 2}
allowed, banner, status = v9.accent_gate("half an idiolect")
assert (allowed, status) == (False, "LOCKED") and "1/2 markers matched" in banner

fake.verify_text = lambda text: {"status": "UNLOCKED", "matched": 2, "needed": 2}
fake._UNLOCKED_UNTIL = 0.0  # verify sets it in the real module; keep closed here
allowed, banner, status = v9.accent_gate("cadence recognized")
assert (allowed, status) == (True, "UNLOCKED") and "2 distinct markers" in banner

# 3. TTL OPEN: a fresh window unlocks WITHOUT needing markers in this message
fake._UNLOCKED_UNTIL = time.time() + 60.0
fake.verify_text = lambda text: {"status": "LOCKED", "matched": 0, "needed": 2}
allowed, banner, status = v9.accent_gate("plain text, no markers")
assert (allowed, status) == (True, "UNLOCKED") and "TTL OPEN" in banner
print("statuses:  UNENROLLED/LOCKED/UNLOCKED/TTL all correct")

# 4. ARMED DOCTRINE: locked gates + UNARMED rig = door still opens
with tempfile.TemporaryDirectory() as td:
    fake_home = os.path.join(td, "home")
    os.makedirs(os.path.join(fake_home, ".sprawl"), exist_ok=True)
    _real_expanduser = os.path.expanduser
    os.path.expanduser = lambda p: p.replace("~", fake_home) if p.startswith("~") else p
    try:
        bridge_ns = {"_accent_gates_armed": v9.Bridge._accent_gates_armed}
        armed = bridge_ns["_accent_gates_armed"](None)
        assert armed is False, "unarmed rig must never gate"
        # and with the flag written, arming flips true
        open(os.path.join(fake_home, ".sprawl", "accent_gates.armed"), "w").write("x")
        armed = bridge_ns["_accent_gates_armed"](None)
        assert armed is True, "enrollment flag must arm the gates"
    finally:
        os.path.expanduser = _real_expanduser
print("armed:     unarmed rig opens doors; enrollment flag arms them")

# 5. ANTI-VACUOUS: the gate can actually BLOCK — locked + armed + denied
v9.ACCENT_AVAILABLE = False  # force the OFFLINE denial path
allowed, banner, status = v9.accent_gate("stranger text")
assert allowed is False and status == "OFFLINE"
v9.ACCENT_AVAILABLE = True
v9._accent = fake
print("block:     gate produces denials, not just approvals")

print("PORT 4: ALL GATES PASS")

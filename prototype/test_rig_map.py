"""Rig map gate: census, map, offline ask (stubbed core), live online ask.

The core is NOT touched — the offline path is tested by stubbing probe_core
inside the module, never by stopping the real server.
"""
import contextlib
import io
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import importlib.util

spec = importlib.util.spec_from_file_location(
    "rig_map", "/mnt/c/sprawlstaging/rig_map.py")
rm = importlib.util.module_from_spec(spec)
sys.modules["rig_map"] = rm
spec.loader.exec_module(rm)

# 1. MAP: renders the full arborescence with honest markers
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    rm.cmd_map()
out = buf.getvalue()
for marker in ("LIVE ARBORESCENCE", "GROUND", "WRIST", "BRIDGE", "COCKPIT",
               "COUNCIL", "SCULPTOR", "antechamber"):
    assert marker in out, marker
# the diagram COMPUTES its bin count — must equal the live census, so the
# diagram can never go stale by "correcting" it by hand
n_disk = len(list(rm.BIN_DIR.glob("*.py")))
assert ("bin_ast_health (%d" % n_disk) in out, "diagram bin count is baked"
print("map:       full arborescence renders; bin count computes (%d = disk)"
      % n_disk)

# 2. CENSUS: real bin, wrist_link found running, class structure sane
rows = rm.census()
assert rows, "census empty"
names = [r.split("]")[1].split()[0] for r in rows]
assert "wrist_link" in names, "wrist_link missing from census"
wl_row = [r for r in rows if "wrist_link " in r][0]
assert "LIVE" in wl_row, wl_row
klasses = {r.split()[0] for r in rows}
assert klasses <= {"DAEMON", "TOOL", "VERIFY", "LINEAGE"}, klasses
print("census:    %d scripts classified %s; wrist_link marked LIVE"
      % (len(rows), sorted(klasses)))

# 3. STATUS + GROUND TRUTH: deterministic facts from the live rig
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    rm.cmd_status()
out = buf.getvalue()
assert "vault_notes_count: 205" in out, "ground truth lost the real count"
assert "core:" in out and "bridge:" in out and "drift_baseline:" in out
print("status:    ground truth = live facts (205 notes, core/bridge probed)")

# 4. OFFLINE ASK: core stubbed DOWN -> facts only, explicit CORE OFFLINE,
#    never a fabrication
real_probe = rm.probe_core
rm.probe_core = lambda timeout=1.0: (False, "simulated-down")
try:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rm.cmd_ask("how many vault notes are there")
    out = buf.getvalue()
finally:
    rm.probe_core = real_probe
assert "CORE OFFLINE" in out and "deterministic facts only" in out
assert "vault_notes_count: 205" in out
assert "CORE SYNTHESIS" not in out
print("offline:   core down -> facts verbatim, offline declared, no synthesis")

# 5. ONLINE ASK: LIVE core up -> same facts + core synthesis header
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    rm.cmd_ask("how many vault notes are there")
out = buf.getvalue()
assert "CORE SYNTHESIS" in out, out[-200:]
assert "vault_notes_count: 205" in out  # facts still shown verbatim
print("online:    core up -> facts + core synthesis (grounded path)")

# 6. LEDGER TAIL: reads without crashing whatever state it is in
tail = rm.ledger_tail(3)
assert isinstance(tail, str) and tail
print("ledger:    tail readable (%d chars)" % len(tail))

# 7. REFAUSALS: unknown commands + empty vault queries refuse honestly
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    rm.dispatch(["frobnicate"])
assert "No grounded record of that command." in buf.getvalue()
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    rm.dispatch(["vault", "zzz qqq xyzzy"])
assert "No grounded record of that." in buf.getvalue()
print("refusal:   unknown command + unmatched vault query refuse honestly")

# 8. DOGFOOD: the map now lives in bin/ — bin_ast_health must stay all-green
import importlib.util as ilu
spec9 = ilu.spec_from_file_location(
    "v9_check", "/mnt/c/sprawlstaging/sprawl_v9_test.py")
v9 = ilu.module_from_spec(spec9)
sys.modules["v9_check"] = v9
spec9.loader.exec_module(v9)
ok, bad, tot = v9.bin_ast_health()
assert bad == [], bad
assert ok == tot, (ok, tot)
print("dogfood:   bin_ast_health %d/%d — rig_map.py parses with the pack"
      % (ok, tot))

print("RIG MAP: ALL GATES PASS")

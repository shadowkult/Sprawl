"""Final merge smoke: the /status path, headless.

The GUI launch itself is the Sculptor's full rig test — this smoke proves
every function the /status branch names exists on the live build and
returns sane values, and that the branch references nothing undefined.
The one Tk-bound call (frame_ms_avg) is verified structurally, not live.
"""
import ast
import builtins
import io
import os
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import importlib.util

spec = importlib.util.spec_from_file_location(
    "v9", "/mnt/c/sprawlstaging/sprawl_v9_test.py")
v9 = importlib.util.module_from_spec(spec)
import sys
sys.modules["v9"] = v9
spec.loader.exec_module(v9)

# 1. Every module-level function /status names exists and answers
b = v9.bridge_status()
assert isinstance(b, bool), type(b)
batt = v9.watch_battery()
assert batt is None or isinstance(batt, int), type(batt)
hr, age = v9.latest_hr()
assert (hr is None and age is None) or (isinstance(hr, (int, float))
                                        and isinstance(age, (int, float)))
ok, bad, tot = v9.bin_ast_health()
assert bad == [] and ok == tot and ok >= 81, (ok, bad, tot)
print("calls:     bridge=%s battery=%s hr=%s bin=%d/%d"
      % (b, batt, hr, ok, tot))

# 2. STRUCTURAL: the /status branch references only defined names
src = Path("/mnt/c/sprawlstaging/sprawl_v9_test.py").read_text(encoding="utf-8")
tree = ast.parse(src)
# collect the /status elif branch (structural match, not text)
branch = None
for node in ast.walk(tree):
    t = node.test if isinstance(node, ast.If) else None
    if (isinstance(t, ast.Compare) and isinstance(t.left, ast.Name)
            and t.left.id == "low" and len(t.ops) == 1
            and isinstance(t.ops[0], ast.Eq) and len(t.comparators) == 1
            and isinstance(t.comparators[0], ast.Constant)
            and t.comparators[0].value == "/status"):
        branch = node
assert branch is not None, "/status branch not found"
called = {n.func.id for n in ast.walk(branch)
          if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
module_names = {n.name for n in ast.walk(tree)
                if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
builtin_names = set(dir(builtins))
undefined = {c for c in called
             if c not in module_names and c not in builtin_names
             and not c.startswith("_")}
assert not undefined, "undefined calls in /status: %s" % undefined
assert {"bridge_status", "watch_battery",
        "bin_ast_health"} <= called, called
# HR arrives via the _tick_hr feeder (15 s), not a direct /status call:
# the branch must read self._hr, and _tick_hr must call latest_hr.
src_attrs = {n.attr for n in ast.walk(branch)
             if isinstance(n, ast.Attribute)}
assert "_hr" in src_attrs, "status branch must read self._hr"
tick = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
            and n.name == "_tick_hr")
tick_calls = {n.func.id for n in ast.walk(tick)
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
assert "latest_hr" in tick_calls, tick_calls
print("branch:    /status wired — %s direct + self._hr via _tick_hr"
      % sorted({"bridge_status", "watch_battery", "bin_ast_health"}))

# 3. frame_ms_avg: exists once, reads self._ft, guards the empty buffer
#    (the GUI smoke itself happens at first launch — Tk needs the glass)
m = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
     and n.name == "frame_ms_avg"]
assert len(m) == 1, "frame_ms_avg missing/duplicated"
src_line = ast.unparse(m[0])
assert "self._ft" in src_line and "if self._ft" in src_line, src_line
print("frame:     frame_ms_avg present, empty-buffer guarded (0.0)")

print("FINAL SMOKE: ALL PASS — build is launch-ready")

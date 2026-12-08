"""Port 3 gate: bin_ast_health (spitter's surviving successor).

Asserts on the LIVE rig bin (ok >= 1, no broken files), a negative case
(broken .py in a temp dir is caught and listed), and the empty/missing
dir cases. Runs headless under WSL with SDL dummy drivers.
"""
import os
import sys
import tempfile

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import importlib.util

spec = importlib.util.spec_from_file_location(
    "v9", "/mnt/c/sprawlstaging/sprawl_v9_test.py")
v9 = importlib.util.module_from_spec(spec)
sys.modules["v9"] = v9
spec.loader.exec_module(v9)

# 1. LIVE RIG: every .py in ~/sovereign_rig/bin parses, at least one file
ok, bad, tot = v9.bin_ast_health()
assert ok >= 1, (ok, bad, tot)
assert bad == [], bad
assert tot == ok, (ok, tot)
print("rig bin:  %d/%d parse clean" % (ok, tot))

# 2. NEGATIVE: a temp dir with one broken script must be caught, listed,
#    and not counted as ok
with tempfile.TemporaryDirectory() as td:
    with open(os.path.join(td, "broken.py"), "w") as f:
        f.write("def f(:\n")
    with open(os.path.join(td, "good.py"), "w") as f:
        f.write("x = 1\n")
    ok, bad, tot = v9.bin_ast_health(bin_dir=td)
    assert ok == 1 and tot == 2, (ok, tot)
    assert len(bad) == 1 and bad[0].endswith("broken.py"), bad
    print("negative: broken.py caught, good.py counted — ok")

# 3. EMPTY DIR: zero files -> (0, [], 0), not an error
with tempfile.TemporaryDirectory() as td:
    ok, bad, tot = v9.bin_ast_health(bin_dir=td)
    assert (ok, bad, tot) == (0, [], 0), (ok, bad, tot)
    print("empty:    (0, [], 0) — ok")

# 4. MISSING DIR: never raises, reports (0, [], 0)
ok, bad, tot = v9.bin_ast_health(bin_dir="/tmp/nonexistent_dir_9f3a")
assert (ok, bad, tot) == (0, [], 0), (ok, bad, tot)
print("missing:  (0, [], 0) — ok")

print("PORT 3: ALL GATES PASS")

#!/usr/bin/env python3
"""Full verification gate for rebuilt sprawl_v6.py (Rungs 1, 1.5, 1.6, 3)."""
import ast
import importlib.util

SRC = "/mnt/c/sprawlstaging/sprawl_v6.py"

ast.parse(open(SRC, encoding="utf-8").read())
print("AST GATE: PASS")

spec = importlib.util.spec_from_file_location("sprawl_v6", SRC)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
print("MODULE IMPORT: PASS")

# Rung presence audit
checks = {
    "Rung 1   StreamAborted": hasattr(m, "StreamAborted"),
    "Rung 1   scrub_gremlins": hasattr(m, "scrub_gremlins"),
    "Rung 1   GREMLIN_TRANSLATION": hasattr(m, "GREMLIN_TRANSLATION"),
}
for name, ok in checks.items():
    print(("  [OK] " if ok else "  [!!] ") + name)
assert all(checks.values()), "MISSING RUNG COMPONENTS"

import inspect
app_src = open(SRC, encoding="utf-8").read()
for marker, label in [
    ("ema_tps", "Rung 1   EMA meter"),
    ("abort_requested", "Rung 1.5 abort state"),
    ("_on_runway_paste", "Rung 1.6 paste interdiction"),
    ("_run_gremlin_clean", "Rung 1.6 /clean"),
    ("_dispatch_async_command", "Rung 3 async dispatcher"),
    ("ASYNC_COMMAND_PREFIXES", "Rung 3 async prefix table"),
    ("StreamAborted", "Rung 1.5 abort raise path"),
]:
    print(("  [OK] " if marker in app_src else "  [!!] ") + label)
    assert marker in app_src, f"MISSING: {label}"

# Functional scrubber test (the gremlin from the field)
sample = 'cd /mnt/c/sprawlstaging && git init \u201cSOTA\u201d >/dev/null \u2014force\r\necho done\u2026'
cleaned, changes = m.scrub_gremlins(sample)
assert "&" not in cleaned and ">" not in cleaned, "ENTITY LEAK"
assert "&&" in cleaned and "\r" not in cleaned, "OVER-SCRUB"
print("SCRUBBER FUNCTIONAL: PASS ->", repr(cleaned[:60]) + "...")

print("ALL GATES: PASS")

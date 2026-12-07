#!/usr/bin/env python3
"""Rung 4 gate: AST + import + Sycophancy Phage functional tests."""
import ast
import importlib.util

SRC = "/mnt/c/sprawlstaging/sprawl_v6.py"
ast.parse(open(SRC, encoding="utf-8").read())
print("AST GATE: PASS")

spec = importlib.util.spec_from_file_location("sprawl_v6", SRC)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
print("MODULE IMPORT: PASS")

sp = m.scrub_sycophancy_prefix
sr = m.scrub_sycophancy

# Test 1: tonight's exact crime
t1, c1 = sp("Certainly, Sculptor. As we traverse the Sprawl, the current topology...")
assert t1.startswith("As we traverse"), f"FAIL1: {t1!r}"
assert c1 and "certainly" in c1[0].lower()
print("T1 opener strip (live gate):      PASS ->", repr(t1[:50]))

# Test 2: innocent opener must survive
t2, c2 = sp("Topology of the Sprawl involves three islands.")
assert t2.startswith("Topology") and not c2
print("T2 innocent opener preserved:     PASS")

# Test 3: case/space variants
for bad in ["Sure, let me explain.", "Of course — the lattice...", "Hello! The vault..."]:
    t, c = sp(bad)
    assert c, f"FAIL3: no catch for {bad!r}"
print("T3 variant openers caught:        PASS")

# Test 4: closer scrub on canonical record
t4, c4 = sr("The vault holds 125 notes.\nWould you like to delve into any specific aspect of this topology further?")
assert t4.startswith("The vault holds 125 notes.") and "Would you like" not in t4
assert c4 and "trailing" in c4[-1]
print("T4 closer elision (record):       PASS ->", repr(t4))

# Test 5: clean reply untouched
t5, c5 = sr("Three islands, one gate, zero leakage.")
assert t5 == "Three islands, one gate, zero leakage." and not c5
print("T5 clean reply untouched:         PASS")

print("RUNG 4 LAYER 1: ALL TESTS PASS")

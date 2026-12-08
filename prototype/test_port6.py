"""Port 6 gate: VAULT SCAN + GROUND TRUTH.

Live-rig sanity first (205-note vault, real lattice cache), then hermetic
scan math on a tmp vault, ground-truth counting (never payloads), absence
reporting, and an AST-level wiring check that _speak_to_active really
fortifies its system prompt. Runs headless under WSL.
"""
import ast
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import importlib.util

spec = importlib.util.spec_from_file_location(
    "v9", "/mnt/c/sprawlstaging/sprawl_v9_test.py")
v9 = importlib.util.module_from_spec(spec)
sys.modules["v9"] = v9
spec.loader.exec_module(v9)

# 0. LIVE RIG: ground truth reports the real vault + lattice, never guesses.
block = v9.get_ground_truth_block()
assert block.startswith("\n[GROUND TRUTH"), block[:60]
count_line = [l for l in block.splitlines() if l.startswith("vault_notes_count")]
assert len(count_line) == 1 and int(count_line[0].split(":")[1]) == 205, count_line
lat_lines = [l for l in block.splitlines() if l.startswith("lattice_")]
assert lat_lines and not any("nodes" in l and ":" not in l for l in lat_lines)
print("live:      ground truth = 205 vault notes, lattice lines: %d" % len(lat_lines))

# 1. LIVE SCAN: well-formed even when nothing matches
assert v9.scan_vault_notes("zzz qqq xyzzy") == ""
print("live:      no-match query returns empty string")

# ---- hermetic zone: tmp vault + tmp lattice ----
td = tempfile.TemporaryDirectory()
vauld = Path(td.name) / "notes"
vauld.mkdir()
(vauld / "note_a.md").write_text(
    "# Heading Line\nalpha beta gamma delta epsilon\nbody line two\n"
    "body line three\nbody line four\n", encoding="utf-8")
(vauld / "note_b.md").write_text("alpha beta only here\n", encoding="utf-8")
(vauld / "note_c.md").write_text("totally unrelated content\n", encoding="utf-8")
v9.VAULT_NOTES_DIR = vauld

# 2. TWO-WORD OVERLAP: notes with >=2 distinct query words surface, top 3,
#    headings excluded, first 3 content lines only
rag = v9.scan_vault_notes("alpha beta zeta")
assert "[TRANSLOCATED CANONICAL VAULT CONTEXT]" in rag
assert "[note_a.md]:" in rag and "[note_b.md]:" in rag
assert "[note_c.md]:" not in rag
assert "Heading Line" not in rag and "body line two" in rag
assert "body line four" not in rag  # capped at 3 content lines
print("scan:      >=2-word overlap works, headings excluded, 3-line cap")

# 3. ONE-WORD OVERLAP: the >=2 rule holds (vacuous gate would pass anything)
assert v9.scan_vault_notes("alpha zulu tango") == ""
print("single:    1-word overlap is NOT enough")

# 4. SHORT WORDS ONLY: \w{4,} filter leaves no query
assert v9.scan_vault_notes("dog cat ran") == ""
print("short:     sub-4-char queries match nothing")

# 5. MISSING VAULT: absence reported as empty, never invented
v9.VAULT_NOTES_DIR = Path(td.name) / "does_not_exist"
assert v9.scan_vault_notes("alpha beta") == ""
block = v9.get_ground_truth_block()
assert "vault_notes_count: 0" in block
print("missing:   no vault -> 0 notes, empty scan, no fiction")

# 6. GROUND TRUTH: counts only, never payloads
v9.VAULT_NOTES_DIR = vauld
lat = Path(td.name) / "lattice.json"
lat.write_text(json.dumps({
    "nodes": {"SECRET_NODE_NAME_XYZ": {"domain": "x"},
              "b": {"domain": "y"}, "c": {"domain": "z"}},
    "edges": [1, 2, 3, 4]}), encoding="utf-8")
v9.LATTICE_CACHE_PATH = lat
block = v9.get_ground_truth_block()
assert "vault_notes_count: 3" in block
assert "lattice_nodes: 3" in block and "lattice_edges: 4" in block
assert "SECRET_NODE_NAME_XYZ" not in block and "domain" not in block
print("truth:     counts only — payload strings never enter the block")

# 6b. BIOMETRICS (live-fire fix 19:25): HR + battery ride in the block,
#     with sample age — the seat can answer from the wire, never invent
block = v9.get_ground_truth_block()
hr_lines = [l for l in block.splitlines() if l.startswith("last_recorded_hr")]
assert len(hr_lines) == 1, hr_lines
assert ("sampled" in hr_lines[0]) or ("ABSENT OR STALE" in hr_lines[0]), hr_lines
batt_lines = [l for l in block.splitlines() if l.startswith("watch_battery")]
assert len(batt_lines) == 1, batt_lines
assert "ACTION BOUNDARY" in v9.GIBSONIAN_INVARIANT
assert "You have no hands" in v9.GIBSONIAN_INVARIANT
print("bio:       HR carries sample age; action-boundary invariant armed")

# 7. UNREADABLE LATTICE: absence is stated, not speculated
lat.write_text("{broken json", encoding="utf-8")
block = v9.get_ground_truth_block()
assert "lattice_cache: UNREADABLE" in block
os.remove(lat)
block = v9.get_ground_truth_block()
assert "lattice_cache: ABSENT" in block
print("absent:    unreadable/absent lattice reported, never guessed")

# 8. WIRING: _speak_to_active must actually fortify its system prompt
src = Path("/mnt/c/sprawlstaging/sprawl_v9_test.py").read_text(encoding="utf-8")
tree = ast.parse(src)
speak = next(n for n in ast.walk(tree)
             if isinstance(n, ast.FunctionDef) and n.name == "_speak_to_active")
called = {n.func.id for n in ast.walk(speak)
          if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
assert "scan_vault_notes" in called and "get_ground_truth_block" in called, called
assert "GIBSONIAN_INVARIANT" in src
names = [n.id for n in ast.walk(speak) if isinstance(n, ast.Name)]
assert "GIBSONIAN_INVARIANT" in names and "vault_rag" in names
print("wiring:    _speak_to_active fortifies with invariant + RAG + truth")

# 9. /vault COMMAND: on the glass, with the canonical refusal line
assert 'low == "/vault"' in src and "No grounded record of that." in src
print("command:   /vault [query] wired, refusal line canonical")

print("PORT 6: ALL GATES PASS")

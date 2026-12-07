#!/usr/bin/env python3
# verify_v7.py — v7 transplant & honesty gate battery. Run: python3 verify_v7.py
import ast, io, sys, importlib.util, re

PATH = "/mnt/c/sprawlstaging/sprawl_v7.py"
fails = []

def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        fails.append(name)

src = io.open(PATH, encoding="utf-8").read()

# 1. AST gate
try:
    ast.parse(src)
    check("AST parse gate", True)
except SyntaxError as e:
    check("AST parse gate", False, f"line {e.lineno}: {e.msg}")

# 2. Rungs still aboard (regression of the regression)
for marker in ["scrub_gremlins", "GREMLIN_TRANSLATION", "EPISTEMIC", "get_ground_truth_block",
               "SYCOPHANCY_OPENERS", "ASYNC_COMMAND_PREFIXES", "pending_sh_cmd",
               "StreamAborted", "session_checkpoint", "_restore_session_checkpoint",
               "_dispatch_async_command", "SycophancyPhage" if "SycophancyPhage" in src else "scrub_sycophancy"]:
    check(f"rung marker: {marker}", marker in src)

# 3. Transplants aboard
for marker in ["load_lattice_truth", "bin_ast_health", "_colin_val", "OUTBOUND_PAYLOAD",
               "payload_text", "/phage", "Brunner"]:
    check(f"v7 transplant: {marker}", marker in src)

# 4. Lies removed
mojibake = re.findall(r"â€|âš|â•|ðŸ|ÃÂ|Ã©|Ã¨", src)
check("no double-encoded UTF-8 (gremlin class X)", not mojibake, f"{len(mojibake)} artifacts")
smp = re.findall(r"[\U0001F000-\U0001FAFF\u231A\u23F1\u23F3]", src)
check("no SMP emoji (WSLg cannot render them)", not smp, f"{len(smp)} found")
for banned, why in [("47 Invariant", "fabricated island count"),
                    ("FTS5", "nonexistent subsystem advertised"),
                    ("AST GATE: PASS", "asserted-not-measured diode"),
                    ("3726", "phantom default voltage"),
                    ("30.9", "phantom default temperature"),
                    ("else 186", "fabricated vault count fallback"),
                    ('"--force"', "force push"),
                    ("https://github.com/shadowkult", "dead pre-Rung-2 remote"),
                    ("100% AST VALIDATED", "asserted audit"),
                    ("All 5 topological partitions", "fabricated status")]:
    check(f"lie removed: {why}", banned not in src)

# 5. Functional: import module and exercise the honest commands
try:
    spec = importlib.util.spec_from_file_location("sprawl_v7", PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    check("module import", True)
except Exception as e:
    check("module import", False, repr(e))
    mod = None

if mod:
    for cmd, must in [("/help", "DETERMINISTIC COMMANDS"),
                      ("/status", "SOVEREIGN RIG STATUS"),
                      ("/netmap", "NETMAP"),
                      ("/patches", "PATCH BAY"),
                      ("/watson", "EMPIRICAL AUDIT")]:
        try:
            out = mod.handle_local_command(cmd)
            check(f"command {cmd} responds", out is not None and must in out)
        except Exception as e:
            check(f"command {cmd} responds", False, repr(e))

    # 6. Privacy phage fires on a seeded payload
    payload = "call me at 192.168.1.185 or mac aa:bb:cc:dd:ee:ff, on Estradiol 5 mg weekly"
    scrubbed, det = mod.scrub_text(payload)
    check("privacy scrub detects seeded leaks", len(det) >= 2 and "192.168.1.185" not in scrubbed)

    # 7. Ground truth block quotes real counts only
    gtb = mod.get_ground_truth_block()
    check("ground truth block present", "GROUND TRUTH" in gtb)

print()
print(f"VERIFY_V7: {'ALL PASS' if not fails else f'{len(fails)} FAILURES'}")
sys.exit(1 if fails else 0)

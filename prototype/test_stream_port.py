import os
import sys
import threading

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import importlib.util

spec = importlib.util.spec_from_file_location(
    "v9", "/mnt/c/sprawlstaging/sprawl_v9_test.py")
v9 = importlib.util.module_from_spec(spec)
sys.modules["v9"] = v9
try:
    spec.loader.exec_module(v9)
except SystemExit:
    pass

# --- scrubber unit checks (v7 parity) ---
r1 = v9.scrub_sycophancy("Certainly, Sculptor. The cure ratio is 4:1.")
assert r1[0] == "The cure ratio is 4:1.", r1
r2 = v9.scrub_sycophancy(
    "The gate seals at 60 um.\nLet me know if you have any other questions.")
assert "Let me know" not in r2[0], r2
r3 = v9.scrub_sycophancy("Rolling offset is 0.35 mm.")
assert r3[0] == "Rolling offset is 0.35 mm.", r3
r4 = v9.scrub_sycophancy_prefix("Certainly, Sculptor. The ")
assert r4[0].startswith("The "), r4
print("SCRUBBERS: 4/4 pass")

# --- live streaming test against the real core on :8080 ---
core = v9.LlamaCore()
tokens = []
done_ev = threading.Event()
result = {}


def on_tok(t):
    tokens.append(t)


def on_done(txt):
    result["reply"] = txt
    done_ev.set()


def on_err(e):
    result["err"] = e
    done_ev.set()


core.ask(
    [{"role": "user", "content": "Say exactly: STREAM TEST OK"}],
    on_done, on_err, on_token=on_tok)

if not done_ev.wait(timeout=90):
    print("STREAM: TIMEOUT (no completion in 90s)")
    sys.exit(2)
if "err" in result:
    print("STREAM: ERROR:", result["err"])
    sys.exit(3)
print("STREAM: tokens=%d reply=%r" % (len(tokens), str(result["reply"])[:80]))
assert len(tokens) > 0, "no streaming tokens arrived"
assert "STREAM TEST OK" in str(result["reply"]), result["reply"]
print("ALL PORT CHECKS PASS")

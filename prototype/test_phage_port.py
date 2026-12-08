import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import importlib.util

spec = importlib.util.spec_from_file_location(
    "v9", "/mnt/c/sprawlstaging/sprawl_v9_test.py")
v9 = importlib.util.module_from_spec(spec)
sys.modules["v9"] = v9
spec.loader.exec_module(v9)

# 1. pinned node + port (bait built from rig config, never a literal IP)
s, d = v9.scrub_text("node %s:5555 online" % v9._pinned_node())
assert "[LOCAL_PINNED_NODE:PORT]" in s and v9._pinned_node() not in s, s
# 2. MAC
s, d = v9.scrub_text("mac AA:BB:CC:DD:EE:FF seen")
assert "[MAC_ADDR_SCRUBBED]" in s and "AA:BB" not in s, s
# 3. endocrine vector + dosage (two families on one string)
s, d = v9.scrub_text("Testoviron 200 mg weekly")
cats = {x["category"] for x in d}
assert "ENDOCRINE_VECTOR" in cats and "ENDOCRINE_DOSAGE" in cats, d
assert "Testoviron" not in s and "200 mg" not in s, s
# 4. SSID
s, d = v9.scrub_text("ssid HomeNet")
assert "[SSID_ANONYMIZED]" in s and "HomeNet" not in s, s
# 5. GPS pair
s, d = v9.scrub_text("gps 51.50740,0.12780")
assert "[GEO_COORDINATE_MASKED]" in s, s
# 6. clean text passes through untouched, zero detections
clean = "The cure ratio is 4:1 and the gate seals at 60 um."
s, d = v9.scrub_text(clean)
assert s == clean and d == [], (s, d)
# 7. audit report shape
report = v9.format_audit_report("TEST", d if d else v9.scrub_text("mac AA:BB:CC:DD:EE:FF")[1], 30, 12)
assert "PRIVACY AUDIT" in report and "BRUNNER PHAGE" in report
# 8. /phage self-test bait must fire >= 4 rule families (the command's own gate)
bait = ("node %s:5555 mac AA:BB:CC:DD:EE:FF "
        "Testoviron 200 mg weekly ssid HomeNet gps 51.50740,0.12780"
        % v9._pinned_node())
_, det = v9.scrub_text(bait)
assert len(det) >= 4, det
print("PHAGE: 8/8 checks pass (%d rule families on bait)" % len(det))

#!/usr/bin/env python3
"""
THE SPRAWL // V9 TEST — MERGED COCKPIT (NC Bridge + v7 organs)
=============================================================================
TEST VERSION. The v8 NC Bridge body with the v7 organs grafted in:
  * Llama Core (8080) — plain text goes to the ACTIVE CHAIR's persona
  * council personas from the md codex, temp/max_tokens from cortex json
  * /msg <text>  -> wrist bridge inbox/push to Colin (honest receipts)
  * /kick [ms]   -> haptic broadcast to the kiosk, LRA fallback
  * WristInboxWatch — Colin's voice off the ledger lands in the transcript
  * HR ring live from ledger (red pulse, purple beat)
NOT ported (still v7-only): drift radar, vault scanning.
RETIRED for v9 (not merely unported): the EmbeddedCodeSpitter — its payload
was a stale v3 watchface b64, its manifest is dead, and autonomous git push
violates operator-blessing doctrine. Its one live successor is bin_ast_health
(ported 2026-12-08): parses every .py in ~/sovereign_rig/bin, surfaces via
/ast and /status, so the rig's own scripts get the AST gate the mirror has.
Accent lock PORTED 2026-12-08 (port 4): accent_gate + armed-flag doctrine
from v7, wired to v9's one off-device door (/msg wrist push). Gates arm only
at enrollment; unconfigured = every door opens.
Drift radar PORTED 2026-12-08 (port 5): persona_drift_report + drift
baseline (~/.sprawl/persona_baseline.json) + PersonaDriftWatch (5-min slow
watch, speaks only on alert-state change) + /drift and /drift accept.
Vault scan PORTED 2026-12-08 (port 6): scan_vault_notes (>=2-word overlap,
top 3) + get_ground_truth_block (deterministic counts, never payloads) +
GIBSONIAN_INVARIANT; wired into _speak_to_active's fortified system prompt
and surfaced via /vault [query]. FTS5 upgrade later.
SpecialistRouter NOT ported — retired upstream in v7 itself (Teglon
is the sole router; the class is autopsy-only there).
Teglon dispatch DOCUMENTED v7-only 2026-12-08 (merge decision): v9 routes
by active chair + deterministic interceptor. Rationale: Teglon is a router,
the class that caused v7's dual-router persona bleed in live fire; the
think-track eval battery judges whether dispatch earns its way in. Its
state file (teglon_state.json) and the Poincare disk stay v7 surfaces.
Phage PORTED 2026-12-08: scrub_text + format_audit_report + /phage self-test;
outbound scrub active on /msg payloads and LLM context.
=============================================================================
"""

import json
import math
import os
import re
import subprocess
import threading
import time
import tkinter as tk
import urllib.request
from collections import deque
from pathlib import Path

import pygame
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageTk

# ---------------------------------------------------------------------------
# NC palette
# ---------------------------------------------------------------------------
NC_BG      = "#060608"
NC_YELLOW  = "#fcee0a"
NC_BLUE    = "#3fb6ff"    # the frame
NC_RED     = "#ff1e28"    # heart rate — deep red, no pink
NC_PURPLE  = "#8c28ff"    # the beat — true violet
NC_GREEN   = "#00ff9c"    # live state
NC_GREEN_DIM = "#0f7a52"
NC_CYAN    = "#00f0ff"
NC_WHITE   = "#e8f6ff"
NC_DIM     = "#3a3f4a"
NC_PANEL   = "#0a0a10"

NC_BLUE_RGB   = (63, 182, 255)
NC_RED_RGB    = (255, 42, 109)
NC_PURPLE_RGB = (140, 40, 255)
NC_GREEN_RGB  = (0, 255, 156)

# Pinned watch node (LAN) — loaded from rig config so the public mirror
# carries no real address (SANITIZE 2026-12-08).
def _pinned_node():
    try:
        p = Path("/home/shadowkult/sovereign_rig/config/watch_node.txt")
        if p.exists():
            val = p.read_text(encoding="utf-8", errors="replace").strip()
            if val:
                return val
    except Exception:
        pass
    return "192.168.1.xxx"


COLIN_ADB = _pinned_node() + ":5555"
LEDGERS = [
    os.path.expanduser("~/sovereign_rig/wrist_link_ledger.jsonl"),
    os.path.expanduser("~/wrist_link_ledger.jsonl"),
    os.path.expanduser("~/sovereign_rig/bin/wrist_link_ledger.jsonl"),
]
CORTEX_JSON = os.path.expanduser("~/sovereign_rig/config/sprawl_council_cortex.json")
PERSONAS_MD = os.path.expanduser("~/sovereign_rig/config/sprawl_council_personas.md")
import os
LLAMA_URL = os.environ.get("SPRAWL_CORE_URL", "http://127.0.0.1:8080/v1/chat/completions")
BRIDGE_URL = os.environ.get("SPRAWL_BRIDGE_URL", "http://127.0.0.1:8765")

# ---------------------------------------------------------------------------
# council geometry (verified in v7)
# ---------------------------------------------------------------------------

def _pc_add(u, v): return (u[0] + v[0], u[1] + v[1])
def _pc_mul(u, v): return (u[0] * v[0] - u[1] * v[1], u[0] * v[1] + u[1] * v[0])
def _pc_conj(u): return (u[0], -u[1])
def _pc_abs2(u): return u[0] * u[0] + u[1] * u[1]

def _pc_div(u, v):
    d = v[0] * v[0] + v[1] * v[1]
    if d < 1e-12:
        return (0.0, 0.0)
    return ((u[0] * v[0] + u[1] * v[1]) / d, (u[1] * v[0] - u[0] * v[1]) / d)

def _pc_translation(z0):
    r2 = _pc_abs2(z0)
    if r2 >= 0.999:
        s = 0.995 / (r2 ** 0.5)
        z0 = (z0[0] * s, z0[1] * s)
        r2 = _pc_abs2(z0)
    denom = max(1e-6, 1.0 - r2) ** 0.5
    return ((1.0 / denom, 0.0), (-z0[0] / denom, -z0[1] / denom))

def _pc_apply(m, z):
    a, b = m
    return _pc_div(_pc_add(_pc_mul(a, z), b),
                   _pc_add(_pc_mul(_pc_conj(b), z), _pc_conj(a)))

def _pc_normalize(m):
    a, b = m
    det = _pc_abs2(a) - _pc_abs2(b)
    if det <= 1e-9:
        return ((1.0, 0.0), (0.0, 0.0))
    s = 1.0 / (det ** 0.5)
    return ((a[0] * s, a[1] * s), (b[0] * s, b[1] * s))

def _pc_compose(m1, m2):
    a1, b1 = m1
    a2, b2 = m2
    a = _pc_add(_pc_mul(a1, a2), _pc_mul(b1, _pc_conj(b2)))
    b = _pc_add(_pc_mul(a1, b2), _pc_mul(b1, _pc_conj(a2)))
    return _pc_normalize((a, b))

def _pc_inverse(m):
    a, b = m
    return (_pc_conj(a), (-b[0], -b[1]))

def _pc_geodesic(p1, p2, samples=32):
    det = p1[0] * p2[1] - p1[1] * p2[0]
    if abs(det) < 1e-6:
        return [p1, p2]
    s1 = (_pc_abs2(p1) + 1.0) * 0.5
    s2 = (_pc_abs2(p2) + 1.0) * 0.5
    cx = (s1 * p2[1] - s2 * p1[1]) / det
    cy = (p1[0] * s2 - p2[0] * s1) / det
    r2 = cx * cx + cy * cy - 1.0
    if r2 <= 1e-9:
        return [p1, p2]
    r = r2 ** 0.5
    a1 = math.atan2(p1[1] - cy, p1[0] - cx)
    a2 = math.atan2(p2[1] - cy, p2[0] - cx)
    best = None
    for delta in (((a2 - a1 + math.pi) % (2 * math.pi)) - math.pi,
                  (((a1 - a2 + math.pi) % (2 * math.pi)) - math.pi)):
        pts, inside = [], 0
        for i in range(samples + 1):
            ang = a1 + delta * i / samples
            px, py = cx + r * math.cos(ang), cy + r * math.sin(ang)
            pts.append((px, py))
            if px * px + py * py <= 1.0:
                inside += 1
        if best is None or inside > best[0]:
            best = (inside, pts)
    return best[1]

_MAIN_OVERRIDE = os.environ.get("SPRAWL_MAIN", "").strip().lower()
COUNCIL = [
    ("lib",         "LIBRARIAN", (0.28, 0.20),  (255, 210, 60),  "MAIN"),
    ("winter",      "WINTERMUTE",   (-0.22, 0.24), (0, 240, 255),   "CANONICAL"),
    ("jack",        "JACK",     (-0.42, -0.26), (255, 140, 30), "CANONICAL"),
    ("chrome",      "CHROME",   (0.44, -0.30), (120, 220, 255), "CANONICAL"),
    ("watson",      "WATSON",   (0.14, -0.56), (252, 238, 10),  "CANONICAL"),
    ("colin",       "COLIN",    (-0.64, 0.16), (60, 255, 140),  "HARDWARE"),
    ("neuro",       "NEUROMANCER",    (-0.54, 0.56), (80, 140, 255),  "CANONICAL"),
    ("dixie",       "DIXIE",    (0.68, 0.42),  (0, 255, 190),   "CANONICAL"),
    ("gentry",      "GENTRY",   (0.18, 0.84),  (200, 80, 255),  "CANONICAL"),
    ("antechamber", "CONCLAVE", (-0.24, -0.85), (255, 42, 109), "QUARANTINED"),
]
if _MAIN_OVERRIDE:
    COUNCIL = [(pid, lbl, pos, rgb, ("MAIN" if pid == _MAIN_OVERRIDE else
                ("QUARANTINED" if st == "QUARANTINED" else "CANONICAL")))
               for pid, lbl, pos, rgb, st in COUNCIL]
EDGES = [("core", "lib"), ("core", "chrome"), ("core", "colin"), ("winter", "neuro")]

# ---------------------------------------------------------------------------
# live data
# ---------------------------------------------------------------------------

def latest_hr():
    for path in LEDGERS:
        if not os.path.exists(path):
            continue
        hr = ts = None
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    if "BIOMETRIC_TELEMETRY" not in line:
                        continue
                    try:
                        rec = json.loads(line)
                        det = rec.get("details", {})
                        if det.get("hr") is not None:
                            hr, ts = det.get("hr"), rec.get("timestamp")
                    except Exception:
                        continue
        except Exception:
            continue
        if hr is not None:
            try:
                return float(hr), time.time() - float(ts)
            except Exception:
                return float(hr), None
    return None, None


def bridge_status():
    try:
        with urllib.request.urlopen(BRIDGE_URL + "/status", timeout=1.0) as r:
            return r.status == 200
    except Exception:
        return False


def watch_battery():
    try:
        res = subprocess.run(["adb", "-s", COLIN_ADB, "shell", "dumpsys", "battery"],
                             capture_output=True, text=True, timeout=2.5)
        for ln in res.stdout.splitlines():
            if "level" in ln:
                return int(ln.strip().split()[-1])
    except Exception:
        pass
    return None

# ---------------------------------------------------------------------------
# personas: md codex over generic skeleton, temps from cortex json
# ---------------------------------------------------------------------------

def load_council_personas():
    personas = {}
    for pid, label, _u, _rgb, status in COUNCIL:
        personas[pid] = {
            "name": label,
            "prompt": (f"You are {label}, a seat on the Sprawl council — a "
                       f"cyberpunk crew of intelligences run by the Sculptor "
                       f"from the {os.environ.get('SPRAWL_LOC', 'DreddVictus')} rig. Stay in character. Be brief, "
                       f"dense, street-real. Never say you are an AI assistant. "
                       f"Status: {status}."),
        }
    # full prompts from the md codex (v7 parsing, condensed)
    md = Path(PERSONAS_MD)
    if md.exists():
        try:
            md_text = md.read_text(encoding="utf-8", errors="replace")
            universal = ""
            m_univ = re.search(
                r"### Universal Council Governance Invariants[\s\S]*?(?=---\s*\n## |\Z)",
                md_text)
            if m_univ:
                universal = m_univ.group(0).strip()
            seat_map = [("JACK", "jack"), ("DIXIE", "dixie"), ("WINTERMUTE", "winter"),
                        ("LIBRARIAN", "lib"), ("NEUROMANCER", "neuro"),
                        ("CHROME", "chrome"), ("GENTRY", "gentry"),
                        ("WATSON", "watson"), ("COLIN", "colin"),
                        ("ANTECHAMBER", "antechamber"), ("CONCLAVE", "antechamber")]
            for sec in re.split(r"(?m)^##\s+", md_text)[1:]:
                sec_clean = sec.strip()
                first_line = sec_clean.split("\n")[0].upper()
                for token, pid in seat_map:
                    if token in first_line and pid in personas:
                        personas[pid]["prompt"] = f"{universal}\n\n## {sec_clean}"
                        break
        except Exception as e:
            print(f"[!] codex load: {e}")
    return personas


def load_llm_params():
    params = {"temperature": 0.35, "max_tokens": 512}
    try:
        with open(CORTEX_JSON, "r", encoding="utf-8") as f:
            d = json.load(f)
        params["temperature"] = float(d.get("temperature", 0.35))
        params["max_tokens"] = int(d.get("max_tokens", 512))
    except Exception:
        pass
    return params

# ---------------------------------------------------------------------------
# Llama core — thread-offloaded, honest errors
# ---------------------------------------------------------------------------

# --- v7 organ: StreamAborted + SYCOPHANCY PHAGE (Rung 4) — ported 2026-12-08 ---
# The 3B must never police its own tone. Deterministic scrubbers enforce the
# invariant: openers stripped live at the head of the stream (first 64 chars
# held until an opener verdict is possible), closers elided from the record.

class StreamAborted(Exception):
    """Raised by the token callback to cut an active inference stream (v7 Rung 1.5)."""
    pass


SYCOPHANCY_OPENERS = re.compile(
    r"(?i)^(?:\s*)(?:certainly|sure|of course|absolutely|great question|"
    r"excellent question|good question|i'?d be happy to|i can help(?: you)?(?: with)?|"
    r"happy to help|hello[!,]?|hi[!,]?|greetings)"
    r"(?:,?\s*(?:sculptor|operator))?"
    r"(?:[!,.\u2014-]+\s*|\s+)"
)

SYCOPHANCY_CLOSERS = re.compile(
    r"(?i)\s*(?:would you like(?: me| to)?|feel free to|let me know if|"
    r"is there anything else|hope this helps|do you want me to|shall i|"
    r"if you have any(?: other)? questions|let me know what)[^\n]*\.?\s*$"
)


def scrub_sycophancy_prefix(prefix):
    """Live gate: strip a banned opener from the head of a stream."""
    m = SYCOPHANCY_OPENERS.match(prefix)
    if m:
        stripped = prefix[m.end():].lstrip(" ,.!-\u2014")
        return stripped, ["banned opener elided: '%s'" % m.group(0).strip()]
    return prefix, []


def scrub_sycophancy(text):
    """Canonical record scrub: openers at head, closers at tail."""
    changes = []
    cleaned = text
    m = SYCOPHANCY_OPENERS.match(cleaned)
    if m:
        cleaned = cleaned[m.end():].lstrip(" ,.!-\u2014")
        changes.append("banned opener elided: '%s'" % m.group(0).strip())
    new = SYCOPHANCY_CLOSERS.sub("", cleaned)
    if new != cleaned:
        cleaned = new.rstrip()
        changes.append("trailing sycophantic filler elided from record")
    return cleaned, changes


# --- v7 organ: BRUNNER PHAGE (privacy scrubber) — ported 2026-12-08 ---
# Deterministic, zero-token PII purge for anything leaving the cockpit:
# wrist payloads and LLM context. v7 lines 210-324.
# SANITIZE 2026-12-08: the pinned watch node comes from _pinned_node()
# (rig config, defined at module top) so the public mirror carries no
# real LAN address. Fallback placeholder keeps the rule armed.

SCRUB_RULES = [
    {
        "category": "HARDWARE_FINGERPRINT",
        "pattern": r"\b(?:[0-9A-Fa-f]{2}[:-]){5}(?:[0-9A-Fa-f]{2})\b",
        "replacement": "[MAC_ADDR_SCRUBBED]",
        "desc": "Hardware MAC / Bluetooth BSSID"
    },
    {
        "category": "NETWORK_FINGERPRINT",
        "pattern": r"\b" + re.escape(_pinned_node()) + r"(?::5555)?\b",
        "replacement": "[LOCAL_PINNED_NODE:PORT]",
        "desc": "Colin Fixed Static IP / Port"
    },
    {
        "category": "NETWORK_FINGERPRINT",
        "pattern": r"\b192\.168\.\d{1,3}\.\d{1,3}\b",
        "replacement": "[LAN_SUBNET_REDACTED]",
        "desc": "Private LAN IP Address"
    },
    {
        "category": "NETWORK_FINGERPRINT",
        "pattern": r"\b(?:(?:10|127)\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b",
        "replacement": "[PRIVATE_ADDR_REDACTED]",
        "desc": "RFC1918 10/8 + 172.16/12 + loopback — live-fire caught this leak"
    },
    {
        "category": "HARDWARE_FINGERPRINT",
        "pattern": r"\b(?:SM-R930|SM-R940|SM-R950|SM-R960|Galaxy Watch [4567]|AppleWatch\d+,\d+)\b",
        "replacement": "[PHYSIOLOGICAL_WEARABLE_NODE]",
        "desc": "Specific Wearable Model Fingerprint"
    },
    {
        "category": "SYSTEM_SERIAL",
        "pattern": r"\bro\.serialno=[a-zA-Z0-9]+\b",
        "replacement": "ro.serialno=[SERIAL_REDACTED]",
        "desc": "Android OS Hardware Serial"
    },
    {
        "category": "ENDOCRINE_VECTOR",
        "pattern": r"(?i)\b(?:Androtardyl|Testoviron|Sustanon(?:\s*250)?|Nebido|Delatestryl|Depo-Testosterone|Estradiol(?:\s*Valerate)?|Spironolactone|Cyproterone|Lupron|Bicalutamide|Finasteride|Dutasteride)\b",
        "replacement": "[PHARMACOKINETIC_MODULATOR_REDACTED]",
        "desc": "Specific Exogenous Hormone / Endocrine Therapy Name"
    },
    {
        "category": "ENDOCRINE_DOSAGE",
        "pattern": r"(?i)\b\d+(?:\.\d+)?\s*(?:ml|mg)\s*(?:subcutaneously|subq|intramuscularly|im|every\s*\d+\s*(?:weeks?|days?)|weekly|bi-weekly|fortnightly)\b",
        "replacement": "[DOSAGE_INTERVAL_MASKED]",
        "desc": "Specific Hormone Administration Dosage & Route"
    },
    {
        "category": "DEMOGRAPHIC_INFERENCE",
        "pattern": r"(?i)\b(?:biological\s+female|biological\s+male|transgender|transmasculine|transfeminine|assigned\s+(?:female|male)\s+at\s+birth|AFAB|AMAB|FTM|MTF)\b",
        "replacement": "[PHENOTYPIC_VECTOR_ANONYMIZED]",
        "desc": "Categorical Demographic / Sex Assignment Vector"
    },
    {
        "category": "BIOMETRIC_WAVEFORM",
        "pattern": r"(?i)\[\s*(?:\d{3,4}\s*,\s*){8,}\d{3,4}\s*\]",
        "replacement": "[RAW_PPG_WAVEFORM_COLLAPSED_TO_AGGREGATE]",
        "desc": "Dense Inter-Beat-Interval (IBI) / PPG Micro-Pulse Stream"
    },
    {
        "category": "GEOLOCATION_LEAK",
        "pattern": r"\b[-+]?(?:[1-8]?\d(?:\.\d{4,})|90(?:\.0{4,})?)\s*,\s*[-+]?(?:180(?:\.0{4,})?|(?:1[0-7]\d|[1-9]?\d)(?:\.\d{4,}))\b",
        "replacement": "[GEO_COORDINATE_MASKED]",
        "desc": "High-Precision GPS Coordinate Pair"
    },
    {
        "category": "NETWORK_FINGERPRINT",
        "pattern": r"(?i)\bssid\s*[:=\s]\s*[\"']?([a-zA-Z0-9_\-\s]{3,32})[\"']?",
        "replacement": "SSID: [SSID_ANONYMIZED]",
        "desc": "Local WiFi SSID Network Name"
    }
]


def scrub_text(content):
    detections = []
    sanitized = content
    for rule in SCRUB_RULES:
        matches = list(re.finditer(rule["pattern"], sanitized))
        if matches:
            detections.append({
                "category": rule["category"],
                "desc": rule["desc"],
                "count": len(matches)
            })
            sanitized = re.sub(rule["pattern"], rule["replacement"], sanitized)
    return sanitized, detections


def format_audit_report(filename, detections, total_chars_before, total_chars_after):
    lines = [
        "╔═══════════════════════════════════════════════════════════════════════════╗",
        "║     THE SPRAWL SOVEREIGN SCRUBBER // BRUNNER PHAGE PRIVACY AUDIT         ║",
        "╠═══════════════════════════════════════════════════════════════════════════╣",
        "║ TARGET STREAM : %-57s ║" % filename[:57],
        "║ STATUS        : %-41s ║" % ("PROTECTED [ZERO LEAKS DETECTED]" if not detections else "SCRUBBED [DEFENSIVE PURGE APPLIED]"),
        "╟───────────────────────────────────────────────────────────────────────────╢"
    ]
    if not detections:
        lines.append("║  [✓] All invariants clear. No demographic or hardware signatures found.  ║")
    else:
        lines.append("║ RECEPTOR PURGES & ANONYMIZATIONS APPLIED:                                 ║")
        for d in detections:
            lines.append("║  • %-26s : %-44s║" % ("[%s]" % d["category"], "%s (x%s)" % (d["desc"], d["count"])))
    lines.extend([
        "╟───────────────────────────────────────────────────────────────────────────╢",
        "║ BUFFER SIZE   : Before: %-6s chars | After: %-6s chars                  ║" % (total_chars_before, total_chars_after),
        "║ PROTOCOL      : Air-Gapped POSIX Scrubber // Deterministic Containment    ║",
        "╚═══════════════════════════════════════════════════════════════════════════╝"
    ])
    return "\n".join(lines)


# --- v7 organ: bin_ast_health — ported 2026-12-08 (port 3) ---
# REAL AST parse over the rig's bin/*.py — the rig reporting its own health.
# Optional dir param added for testability (negative case). v7 line 1021.


def bin_ast_health(bin_dir=None):
    import ast as _ast
    if bin_dir is None:
        bin_dir = Path(os.path.expanduser("~/sovereign_rig/bin"))
    bin_dir = Path(bin_dir)
    if not bin_dir.exists():
        return 0, [], 0
    ok, bad = 0, []
    for f in sorted(bin_dir.glob("*.py")):
        try:
            _ast.parse(f.read_text(encoding="utf-8", errors="replace"))
            ok += 1
        except Exception:
            bad.append(f.name)
    return ok, bad, ok + len(bad)


# SANITIZE 2026-12-08 (port 3 decision): EmbeddedCodeSpitter is RETIRED for
# v9, not ported. Rationale: its embedded payload is the obsolete v3
# watchface zip (deploys now go through gradle from the colin-watchface
# repo), its critical-file manifest describes a dead layout, and its
# autonomous_git_push contradicts the operator-blessing doctrine. The class
# survives in v7 and in the archive if update packs ever need extrusion.


# --- v9 PORT 4: SCULPTOR ACCENT LOCK (from v7 L1553-1600) -------------------
# Context-based auth for harm-capable doors. The code is the Sculptor's
# idiolect, not a token: salted hashes only, enrolled from a console.
# SCOPE DECISION (logged in RIGSTATE queue 2): v7 gated PUSH MAIN (autonomous
# git push), the /sh shell door and /spit. v9 has none of those — the spitter
# is retired and pushes go through the operator. v9's one off-device door is
# /msg (wrist push): it is gated here. Gates arm ONLY when
# ~/.sprawl/accent_gates.armed exists (written by sculptor_accent.py at
# enrollment) — before that moment every door opens: the rig can never lock
# its Sculptor out of an unconfigured cockpit. After it, fail-safe takes over.
ACCENT_AVAILABLE = False
_accent = None
try:
    import importlib.util as _ilu4
    _acc_candidates = [
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "sculptor_accent.py"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "bin", "sculptor_accent.py"),
        os.path.expanduser("~/sovereign_rig/bin/sculptor_accent.py"),
    ]
    _spec_a = None
    for _cand in _acc_candidates:
        if os.path.exists(_cand):
            _spec_a = _ilu4.spec_from_file_location("sculptor_accent", _cand)
            break
    if _spec_a is not None:
        _accent = _ilu4.module_from_spec(_spec_a)
        _spec_a.loader.exec_module(_accent)
        ACCENT_AVAILABLE = True
except Exception as _ae:
    print("[!] accent lock unavailable: %s" % _ae)


def accent_gate(text):
    """Decides whether THIS message may open a harm-capable door.
    Returns (allowed, banner, status). The accent check runs on every gated
    message; >=2 distinct enrolled markers unlock the TTL window."""
    if not ACCENT_AVAILABLE:
        return False, ("**[ACCENT LOCK // OFFLINE]**\n"
                       "- sculptor_accent.py not found — harm-capable doors stay LOCKED.\n"
                       "- The rig fails safe: no lock module means no door, not an open door."), "OFFLINE"
    # A still-fresh TTL from a prior accent-carrying message opens the door too.
    if _accent.is_unlocked():
        mins = max(0.0, (_accent._UNLOCKED_UNTIL - time.time()) / 60.0)
        return True, ("**[ACCENT LOCK // TTL OPEN]**\n"
                      "- Doors unlocked by a previous accent-carrying message "
                      "(%.0f min left)." % mins), "UNLOCKED"
    r = _accent.verify_text(text)
    if r["status"] == "UNENROLLED":
        return False, ("**[ACCENT LOCK // UNENROLLED]**\n"
                       "- No accent on file: harm-capable doors are hard-locked.\n"
                       "- Enroll from a console, never on the glass."), "UNENROLLED"
    if r["status"] == "UNLOCKED":
        return True, ("**[ACCENT LOCK // VOICE RECOGNIZED]**\n"
                      "- %s distinct markers matched — the club knows this cadence.\n"
                      "- Doors open for %.0f min. Rotating keys age out; people don't."
                      % (r["matched"], _accent.UNLOCK_TTL_S / 60.0)), "UNLOCKED"
    return False, ("**[ACCENT LOCK // VOICE NOT RECOGNIZED]**\n"
                   "- %s/%s markers matched. Harm-capable doors stay sealed.\n"
                   "- The attempt is logged. Strangers don't get the street."
                   % (r["matched"], r["needed"])), "LOCKED"


# --- v9 PORT 5: PERSONA DRIFT RADAR (WINTERMUTE COMPUTES // NEUROMANCER
# SPEAKS) — ported 2026-12-08 from v7 L1187-1265 + L1371-1401 ---------------
# Deterministic drift measurement, zero LLM: every seat's live prompt is
# compared against the Sculptor-accepted baseline in
# ~/.sprawl/persona_baseline.json; drift = 100 * (1 - similarity). v9
# adaptation: the live state is a fresh load_council_personas() call (the
# codex re-read from disk), not a module-global PERSONAS dict — same shape,
# one source of truth. No baseline on disk means first boot: capture it and
# report 0 — the radar stays silent until something actually moves.
DRIFT_ALERT_THRESHOLD = 10.0  # percent
PERSONA_BASELINE_PATH = Path(os.path.expanduser("~/.sprawl/persona_baseline.json"))


def _load_drift_baseline():
    """Baseline = the council as last consciously accepted by the Sculptor."""
    try:
        with open(PERSONA_BASELINE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("prompts"), dict) and data["prompts"]:
            return data
    except Exception:
        pass
    return {}


def _capture_drift_baseline():
    """Record the live codex state as the accepted canon. First boot only,
    or explicit /drift accept after a conscious codex edit."""
    live = load_council_personas()
    data = {
        "prompts": {pid: str(v.get("prompt", "")) for pid, v in live.items()},
        "captured": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    try:
        PERSONA_BASELINE_PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp = PERSONA_BASELINE_PATH.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, PERSONA_BASELINE_PATH)
    except Exception as e:
        print("[!] drift baseline capture failed: %s" % e)
    return data


def persona_drift_report(threshold=DRIFT_ALERT_THRESHOLD):
    """Every seat's live prompt vs the accepted baseline. A seat missing
    from the codex is 100% drift. Extra seats are reported, not scored."""
    import difflib
    baseline = _load_drift_baseline()
    if not baseline.get("prompts"):
        baseline = _capture_drift_baseline()
    live = load_council_personas()
    canon_prompts = baseline["prompts"]
    seats = {}
    worst = 0.0
    for pid, canon_prompt in canon_prompts.items():
        loaded = live.get(pid)
        if not loaded:
            seats[pid] = {"drift": 100.0, "note": "seat dropped from codex"}
            worst = max(worst, 100.0)
            continue
        ratio = difflib.SequenceMatcher(None, canon_prompt,
                                        loaded.get("prompt", "")).ratio()
        drift = round(100.0 * (1.0 - ratio), 1)
        seats[pid] = {"drift": drift}
        worst = max(worst, drift)
    extra = [pid for pid in live if pid not in canon_prompts]
    return {"seats": seats, "extra_seats": extra, "worst": worst,
            "alert": worst >= threshold, "threshold": threshold}


class PersonaDriftWatch(threading.Thread):
    """Wintermute's slow watch. Re-measures every 5 minutes; speaks only when
    the alert STATE changes — steady state is silence."""
    INTERVAL = 300.0

    def __init__(self, app):
        super().__init__(daemon=True, name="PersonaDriftWatch")
        self.app = app
        self.last_alert = None
        # v7 INHERITANCE FIX (2026-12-08): the event was self._stop, which
        # shadows threading.Thread._stop() and broke join() with
        # "'Event' object is not callable". Latent in v7 (daemon, never
        # joined); exposed by the port 5 gate. Renamed to _halt.
        self._halt = threading.Event()

    def run(self):
        # LIVE-FIRE FIX 2026-12-08: the first cycle used to speak —
        # last_alert=None vs first report False flipped the state and
        # printed "[DRIFT RESOLVED]" at boot with nothing ever drifted.
        # First measurement now syncs silently; only SUBSEQUENT changes
        # speak.
        first = True
        while not self._halt.is_set():
            if self._halt.wait(self.INTERVAL):
                return
            try:
                rep = persona_drift_report()
                if first:
                    self.last_alert = rep["alert"]
                    first = False
                    continue
                if rep["alert"] != self.last_alert:
                    self.last_alert = rep["alert"]
                    self.app.after(0, self.app._on_drift_alert, rep)
            except Exception:
                pass

    def stop(self):
        self._halt.set()


# --- v9 PORT 6: VAULT SCAN + GROUND TRUTH (from v7 L922-1004) ---------------
# Rung 4 deterministic grounding: the model is given real numbers and real
# note text so it never has an excuse to fabricate one. GIBSONIAN_INVARIANT
# ports WITH the call site — v7's fortified_system = prompt + invariant +
# vault_rag + ground truth. v9 adaptation for testability: vault + lattice
# paths are module constants (patchable) instead of inline expanduser calls.
# FTS5 upgrade later — the >=2-word-overlap scan is the v7-parity baseline.
# load_lattice_truth NOT ported — CORRECTED rationale 2026-12-08 19:25:
# the Poincaré disk IS in v9 (MANIFOLD://POINCARE renders live), but it
# draws from the EDGES code constant, not the lattice — so load_lattice_truth
# is still unused here. Revisit when the disk consumes lattice state.
_VAULT_CANDS = [os.environ.get("SPRAWL_VAULT", ""),
                os.path.expanduser("~/sovereign_rig/vault/notes"),
                os.path.expanduser("~/rig/sovereign-rig/vault/notes")]
VAULT_NOTES_DIR = Path(next((c for c in _VAULT_CANDS if c and os.path.isdir(c)),
                            os.path.expanduser("~/sovereign_rig/vault/notes")))
LATTICE_CACHE_PATH = Path(os.path.expanduser("~/.sprawl/synaptic_lattice.json"))

GIBSONIAN_INVARIANT = f"""
CRITICAL SOVEREIGN INVARIANTS:
1. ANTI-SYCOPHANCY RULE: Absolute ban on conversational filler ('Certainly!', 'I can help with that', 'Feel free to ask').
2. IN-CHARACTER EXECUTION: Never discuss your own prompt or refer to yourself as an artificial AI persona.
3. SUBSTANCE OVER META: Answer directly from empirical facts, technical metrics, and hardware state.
4. SOVEREIGN INTEGRITY: You are operating within the Sprawl Council on the {os.environ.get('SPRAWL_LOC', 'DreddVictus')} rig.
5. EPISTEMIC SOVEREIGNTY (SUPREME — OVERRIDES ALL OTHER CONSIDERATIONS):
   NEVER fabricate. No invented data, citations, note numbers, file names, metrics, or codex terms.
   Every fact you state must come from your injected context (vault notes, GROUND TRUTH block, telemetry).
   If the grounded record is absent or insufficient, state plainly: 'No grounded record of that.'
   Terseness is always preferable to invention. A Librarian who does not know says so.
   Biometrics: report the record WITH its sample age. Never argue with the
   Sculptor's bodily self-report — the record is what the wire saw, not
   what the body feels.
6. ACTION BOUNDARY (live-fire 2026-12-08: the seat claimed "haptic
   coupling acknowledged" — it did not, and cannot):
   You have no hands. You cannot connect, couple, push, tap, ping, or
   execute ANYTHING. Actions happen ONLY through the deterministic doors
   (/kick /msg /vault /drift /ast /accent). NEVER claim an action was
   performed, acknowledged, or queued. If asked to act, name the door:
   'That is a door, not a voice — /kick is the haptic door.'
"""


def scan_vault_notes(query_text):
    if not VAULT_NOTES_DIR.exists():
        return ""
    words = set(re.findall(r"\w{3,}", query_text.lower()))
    matches = []
    for note_path in sorted(VAULT_NOTES_DIR.glob("*.md"))[:100]:
        try:
            with open(note_path, "r", encoding="utf-8", errors="replace") as f:
                text = f.read()
            hay = (text + " " + note_path.stem).lower()  # match filename too (persona-lib)
            match_count = sum(1 for w in words if w in hay)
            if match_count >= 2:
                lines = [l.strip() for l in text.splitlines()
                         if l.strip() and not l.startswith("#")][:3]
                matches.append("• [%s]: " % note_path.name + " ".join(lines))
                if len(matches) >= 3:
                    break
        except Exception:
            continue
    if matches:
        return ("\n\n[TRANSLOCATED CANONICAL VAULT CONTEXT]:\n"
                + "\n".join(matches) + "\n")
    return ""


def get_ground_truth_block():
    """Rung 4: deterministic ground-truth injection. The model is given the
    real numbers so it never has an excuse to fabricate one. Best-effort
    reads only; a missing source is reported as absent, never guessed.
    LIVE-FIRE FIX 2026-12-08 19:25: biometrics added — the seat invented
    "108 bpm" (real ledger: 63-67) because the block carried no HR. The
    record now rides with its sample age; the seat reports the wire, with
    age, and never argues with the Sculptor's body."""
    lines = []
    n_notes = (len(list(VAULT_NOTES_DIR.glob("*.md")))
               if VAULT_NOTES_DIR.exists() else 0)
    lines.append("vault_notes_count: %d" % n_notes)
    prof = VAULT_NOTES_DIR / "sculptor.md"
    if prof.exists():
        ptext = prof.read_text(errors="replace").strip().replace("\n", " ")
        lines.append("sculptor_profile: %s" % ptext[:400])
    hr, hr_age = latest_hr()
    if hr is not None and hr_age is not None and hr_age < 600:
        lines.append("last_recorded_hr: %.0f bpm (sampled %.0f min ago)"
                     % (hr, hr_age / 60.0))
    else:
        lines.append("last_recorded_hr: ABSENT OR STALE (do not state a "
                     "current pulse — say the wire has no fresh sample)")
    batt = watch_battery()
    if batt is not None:
        lines.append("watch_battery: %d%%" % batt)
    else:
        lines.append("watch_battery: ABSENT (do not speculate)")

    if LATTICE_CACHE_PATH.exists():
        try:
            data = json.loads(LATTICE_CACHE_PATH.read_text(encoding="utf-8"))
            nodes = data.get("nodes") or data.get("total_nodes")
            edges = data.get("edges") or data.get("synaptic_connections")
            # Counts only — never payloads. The lattice dict is ~500KB and
            # would asphyxiate an 8k-context window in one injection.
            if isinstance(nodes, (dict, list)):
                nodes = len(nodes)
            if isinstance(edges, (dict, list)):
                edges = len(edges)
            if nodes is not None:
                lines.append("lattice_nodes: %s" % nodes)
            if edges is not None:
                lines.append("lattice_edges: %s" % edges)
        except Exception:
            lines.append("lattice_cache: UNREADABLE (do not speculate on its contents)")
    else:
        lines.append("lattice_cache: ABSENT (do not speculate on lattice topology)")

    return (
        "\n[GROUND TRUTH // DETERMINISTIC STATE — quote verbatim, invent nothing]\n"
        + "\n".join(lines)
        + "\n"
    )


class LlamaCore:
    def __init__(self):
        self.params = load_llm_params()

    def ask(self, messages, on_done, on_error, on_token=None):
        def worker():
            payload = {
                "messages": messages,
                "temperature": self.params["temperature"],
                "max_tokens": self.params["max_tokens"],
                "stream": True,
            }
            full = []
            try:
                req = urllib.request.Request(
                    LLAMA_URL,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=180) as resp:
                    for line in resp:
                        line_str = line.decode("utf-8", "replace").strip()
                        if not line_str or line_str == "data: [DONE]":
                            continue
                        if not line_str.startswith("data: "):
                            continue
                        try:
                            chunk = json.loads(line_str[6:])
                            token = chunk["choices"][0].get(
                                "delta", {}).get("content", "")
                        except Exception:
                            continue
                        if token:
                            full.append(token)
                            if on_token:
                                # Callback exceptions must propagate
                                # (StreamAborted), not be swallowed here.
                                on_token(token)
            except StreamAborted:
                # Operator abort: dropping the connection cancels generation
                # server-side; the partial reply is kept honest.
                on_done("".join(full))
                return
            except Exception as e:
                on_error("[!] LlamaCore link notice: %s — is the core up on 8080?" % e)
                return
            if not full:
                on_error("[!] LlamaCore returned an empty stream — core up "
                         "but silent; check 8080 health and queue.")
                return
            on_done("".join(full))

        threading.Thread(target=worker, daemon=True, name="llama-ask").start()

# ---------------------------------------------------------------------------
# neon renderer (v8, unchanged)
# ---------------------------------------------------------------------------

class NeonDisk:
    BLOOM_DIV = 3

    def __init__(self, size=640):
        pygame.font.init()
        self.resize(size)

    def resize(self, size):
        self.size = size
        self.base = pygame.Surface((size, size))
        self.emissive = pygame.Surface((size, size))
        self._bg = None
        self._base_img = None
        self._base_small = None
        self._lut = [min(255, int(v * 1.7)) for v in range(256)] * 3
        try:
            import numpy as _np
            self._np = _np
        except Exception:
            self._np = None

    def _pil_from_surface(self, surf):
        if self._np is not None:
            arr = self._np.transpose(pygame.surfarray.array3d(surf), (1, 0, 2))
            return Image.fromarray(arr)
        return Image.frombytes("RGB", surf.get_size(),
                               pygame.image.tostring(surf, "RGB"))

    def _base_images(self):
        if self._base_img is None:
            self._base_img = self._pil_from_surface(self._field())
            bs = self.size // self.BLOOM_DIV
            self._base_small = self._base_img.resize((bs, bs), Image.BILINEAR)
        return self._base_img, self._base_small

    def _field(self):
        if self._bg is not None and self._bg.get_width() == self.size:
            return self._bg
        s = self.size
        c = s // 2
        r = c - 8
        surf = pygame.Surface((s, s))
        surf.fill((4, 4, 7))
        m = 2
        pygame.draw.rect(surf, (44, 48, 58), (m, m, s - 2 * m, s - 2 * m), 3,
                         border_radius=14)
        pygame.draw.rect(surf, (14, 15, 20),
                         (m + 4, m + 4, s - 2 * m - 8, s - 2 * m - 8), 2,
                         border_radius=11)
        for sx, sy in ((14, 14), (s - 14, 14), (14, s - 14), (s - 14, s - 14)):
            pygame.draw.circle(surf, (58, 62, 74), (sx, sy), 4)
            pygame.draw.circle(surf, (22, 24, 30), (sx, sy), 2)
        for i in range(1, 7):
            rr = int(r * i / 6)
            col = (8, 9, 14) if i % 2 else (6, 7, 11)
            pygame.draw.circle(surf, col, (c, c), rr, 1)
        for i in range(12):
            ang = i * math.pi / 6
            pygame.draw.line(surf, (7, 8, 12), (c, c),
                             (c + r * math.cos(ang), c + r * math.sin(ang)), 1)
        self._bg = surf
        return surf

    def render(self, view, active, hr, age, t):
        s = self.size
        c = s // 2
        r = c - 8
        em = self.emissive
        em.fill((0, 0, 0))
        pulse = 0.5 + 0.5 * math.sin(t * 2 * math.pi / 1.7)

        def to_scr(u):
            z = _pc_apply(view, u)
            if _pc_abs2(z) > 0.995:
                return None
            return (c + z[0] * r, c + z[1] * r)

        pt_of = {pid: u for pid, _, u, _, _ in COUNCIL}
        edges = list(EDGES)
        if active in pt_of and active != "antechamber":
            edges.append(("core", active))
        for a_id, b_id in edges:
            pa = (0.0, 0.0) if a_id == "core" else pt_of[a_id]
            pb = (0.0, 0.0) if b_id == "core" else pt_of[b_id]
            poly = _pc_geodesic(pa, pb)
            pts = []
            dead = False
            for u in poly:
                p = to_scr(u)
                if p is None:
                    dead = True
                    break
                pts.append(p)
            if dead or len(pts) < 2:
                continue
            hot = active in (a_id, b_id)
            wide = (0, 70, 90) if hot else (0, 40, 52)
            bright = (0, 240, 255) if hot else (0, 130, 165)
            pygame.draw.lines(em, wide, False, pts, 5)
            pygame.draw.lines(em, bright, False, pts, 2)

        rect = pygame.Rect(c - r, c - r, 2 * r, 2 * r)
        pygame.draw.circle(em, (10, 45, 80), (c, c), r, 8)
        pygame.draw.circle(em, (20, 115, 200), (c, c), r, 3)
        pygame.draw.circle(em, NC_BLUE_RGB, (c, c), r, 1)
        for i in range(24):
            ang = i * math.pi / 12
            tick = 10 if i % 2 else 16
            x1 = c + (r - tick) * math.cos(ang)
            y1 = c + (r - tick) * math.sin(ang)
            x2 = c + (r - 2) * math.cos(ang)
            y2 = c + (r - 2) * math.sin(ang)
            pygame.draw.line(em, (15, 85, 150), (x1, y1), (x2, y2), 1)

        for pid, label, u, rgb, status in COUNCIL:
            p = to_scr(u)
            if p is None:
                continue
            rad = 16 if pid == active else 10
            gain = 0.55 + 0.45 * pulse if pid == active else 0.42
            glow = tuple(min(255, int(v * gain)) for v in rgb)
            pygame.draw.circle(em, glow, (int(p[0]), int(p[1])), rad, 3)

        if hr is not None and (age is None or age < 600):
            ring_col = NC_RED_RGB
        else:
            ring_col = (34, 36, 46)
        pygame.draw.arc(em, tuple(int(v * 0.5) for v in ring_col), rect,
                        -math.radians(34), math.radians(34), 8)
        seg_ang = math.radians(-32 + 64 * (0.5 + 0.5 * math.sin(t * 2 * math.pi / 2.4)))
        seg_r = r - 2
        sx = c + seg_r * math.cos(seg_ang)
        sy = c - seg_r * math.sin(seg_ang)
        if ring_col != (34, 36, 46):
            pygame.draw.circle(em, NC_PURPLE_RGB, (int(sx), int(sy)), 4)

        sweep_ang = (t * 0.22) % (2 * math.pi)
        for k in range(4):
            a = sweep_ang - k * 0.05
            fade = max(0.03, 0.26 - k * 0.07)
            col = tuple(int(v * fade) for v in NC_BLUE_RGB)
            pygame.draw.line(em, col, (c, c),
                             (c + r * math.cos(a), c - r * math.sin(a)),
                             2 if k == 0 else 1)

        base_img, base_small = self._base_images()
        em_img = self._pil_from_surface(em)
        bs = s // self.BLOOM_DIV
        small = em_img.resize((bs, bs), Image.BILINEAR)
        glow = small.filter(ImageFilter.GaussianBlur(radius=2))
        core_small = ImageChops.add(base_small, small)
        core_small = ImageChops.add(core_small, glow.point(self._lut))
        frame = core_small.resize((s, s), Image.BILINEAR)
        frame = ImageChops.add(frame, em_img)
        return frame

# ---------------------------------------------------------------------------
# wrist inbox tailer (v7 organ, adapted)
# ---------------------------------------------------------------------------

class WristInboxWatch(threading.Thread):
    POLL_S = 2.0

    def __init__(self, app):
        super().__init__(daemon=True, name="WristInboxWatch")
        self.app = app
        self._stop = threading.Event()
        self._state = None

    def run(self):
        while not self._stop.wait(self.POLL_S):
            try:
                path = next((p for p in LEDGERS if os.path.exists(p)), None)
                if not path:
                    continue
                st = os.stat(path)
                cur = (path, st.st_ino, st.st_size)
                if self._state is None or cur[0] != self._state[0] or cur[1] != self._state[1]:
                    self._state = cur  # attach at END, no history replay
                    continue
                if st.st_size <= self._state[2]:
                    self._state = cur
                    continue
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    f.seek(self._state[2])
                    new_text = f.read()
                self._state = (path, st.st_ino, os.path.getsize(path))
                for line in new_text.splitlines():
                    if "WRIST_MSG" not in line:
                        continue
                    try:
                        rec = json.loads(line)
                        det = rec.get("details", {})
                        sender = det.get("sender", "COLIN")
                        text = det.get("text", "")
                        if text:
                            self.app.after(0, self.app.on_wrist_message, sender, text)
                    except Exception:
                        continue
            except Exception:
                continue

    def stop(self):
        self._stop.set()

# ---------------------------------------------------------------------------
# the Bridge — v8 body, v7 organs wired
# ---------------------------------------------------------------------------

class Bridge(tk.Tk):
    FRAME_MS = 40

    # ---------- accent gates (port 4, from v7 L2614-2632) ----------
    def _accent_gates_armed(self):
        """Gates arm ONLY at accent enrollment (sculptor_accent.py writes the
        flag). Before that moment this returns False and every door opens —
        the rig can never lock its Sculptor out of an unconfigured cockpit."""
        return os.path.exists(os.path.expanduser("~/.sprawl/accent_gates.armed"))

    def _gate_blocks(self, door_name, text):
        """True = the door stayed shut; banner already on the glass.
        The accent may ride in the gated message itself (>=2 enrolled
        markers), or a still-fresh TTL window from a recent accent-verified
        transmission opens it without one."""
        if not self._accent_gates_armed():
            return False
        allowed, banner, status = accent_gate(text)
        if allowed:
            return False
        self.say("WATSON", banner +
                 "\n- Door '%s' stayed shut. Type your accent in the message, "
                 "or transmit it alone to open the TTL window." % door_name,
                 "watson")
        return True

    def __init__(self):
        super().__init__()
        self.title("THE SPRAWL // v9 TEST — MERGED COCKPIT (organs live)")
        self.configure(bg=NC_BG)
        self.geometry("1280x820")
        self.council_active = "lib"
        self.t0 = time.time()
        self._ft = []
        self._llm_busy = False
        self.personas = load_council_personas()
        self.llama = LlamaCore()
        self.history = {pid: deque(maxlen=8) for pid, *_ in COUNCIL}

        ribbon = tk.Frame(self, bg=NC_BG, height=28)
        ribbon.pack(fill=tk.X, padx=10, pady=(8, 2))
        from urllib.parse import urlparse as _up
        _core_host = _up(LLAMA_URL).netloc
        self.diode_core = tk.Label(ribbon, text="◉ CORE %s" % _core_host, bg=NC_BG,
                                   fg=NC_GREEN, font=("Consolas", 9, "bold"))
        self.diode_core.pack(side=tk.LEFT, padx=(2, 10))
        self.diode_bridge = tk.Label(ribbon, text="◌ BRIDGE", bg=NC_BG,
                                     fg=NC_DIM, font=("Consolas", 9, "bold"))
        self.diode_bridge.pack(side=tk.LEFT, padx=10)
        self.diode_colin = tk.Label(ribbon, text="◌ COLIN", bg=NC_BG,
                                    fg=NC_DIM, font=("Consolas", 9, "bold"))
        self.diode_colin.pack(side=tk.LEFT, padx=10)
        self.lbl_chair = tk.Label(ribbon, text="", bg=NC_BG,
                                  fg=NC_YELLOW, font=("Consolas", 9, "bold"))
        self.lbl_chair.pack(side=tk.LEFT, padx=(14, 0))
        self.lbl_fps = tk.Label(ribbon, text="", bg=NC_BG,
                                fg=NC_GREEN, font=("Consolas", 9))
        self.lbl_fps.pack(side=tk.RIGHT, padx=10)
        self.lbl_clock = tk.Label(ribbon, text="--:--", bg=NC_BG,
                                  fg=NC_WHITE, font=("Consolas", 10))
        self.lbl_clock.pack(side=tk.RIGHT, padx=(10, 2))
        self.lbl_batt = tk.Label(ribbon, text="", bg=NC_BG,
                                 fg=NC_GREEN, font=("Consolas", 10))
        self.lbl_batt.pack(side=tk.RIGHT, padx=10)
        tk.Frame(self, bg="#0a2a3d", height=1).pack(fill=tk.X, padx=10)

        body = tk.Frame(self, bg=NC_BG)
        body.pack(fill=tk.BOTH, expand=True, padx=10, pady=2)

        # --- row 2: core + physarum launcher ---
        row2 = tk.Frame(self, bg=NC_BG)
        row2.pack(fill=tk.X, padx=10, pady=(0, 2))
        for txt, fn in (("CORE UP", self._core_up),
                        ("CORE DOWN", self._core_down),
                        ("PHYSARUM NETWORK", self._physarum)):
            tk.Button(row2, text=txt, command=fn, bg="#0a2a3d", fg="#9be8ff",
                      relief=tk.RAISED, bd=2, font=("Consolas", 9, "bold"),
                      padx=10, pady=1).pack(side=tk.LEFT, padx=(0, 6))

        # --- right column: roster (usage-sorted) + ring (upper right) + ECG line ---
        right = tk.Frame(body, bg=NC_BG, width=300)
        right.pack(side=tk.RIGHT, fill=tk.Y, padx=(6, 0))
        right.pack_propagate(False)
        self.disk = tk.Canvas(right, bg=NC_BG, highlightthickness=0, width=250, height=250)
        self.disk.pack(pady=(0, 4))
        self.disk.pack_propagate(False)
        self.disk.bind("<ButtonPress-1>", self._press)
        self.disk.bind("<B1-Motion>", self._motion)
        self.disk.bind("<ButtonRelease-1>", self._release)
        self.disk.bind("<Configure>", self._on_resize)
        self._photo = None
        self.ecg = tk.Canvas(right, bg="#0b0d12", highlightthickness=0, width=250, height=26)
        self.ecg.pack(fill=tk.X, pady=(2, 6))
        tk.Label(right, text="COUNCIL", bg=NC_BG, fg=NC_YELLOW,
                 font=("Consolas", 8, "bold")).pack(anchor="w", pady=(0, 2))
        self.rail_rows = {}
        self._usage = {pid: 0 for pid, *_ in COUNCIL}
        rail = tk.Frame(right, bg=NC_BG)
        rail.pack(fill=tk.X)
        self._rail_container = rail
        for pid, label, _u, rgb, status in COUNCIL:
            if status == "QUARANTINED":
                continue
            self._rail_add(pid, label, rgb, status)

        # --- left column: dialog (transcript + entry) ---
        left = tk.Frame(body, bg=NC_BG, width=560)
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 6))
        left.pack_propagate(False)  # crisp dual-screen split: fixed dialog column
        tk.Label(left, text="TRANSCRIPT", bg=NC_BG, fg=NC_YELLOW,
                 font=("Consolas", 9, "bold")).pack(anchor="w", pady=(2, 4))
        self.chat = tk.Text(left, bg=NC_PANEL, fg=NC_WHITE, wrap=tk.WORD,
                            relief=tk.FLAT, insertbackground=NC_YELLOW,
                            font=("Consolas", 10), padx=10, pady=8, state=tk.DISABLED)
        self.chat.pack(fill=tk.BOTH, expand=True)
        for tag, col in (("author", NC_DIM), ("sculptor", NC_YELLOW),
                         ("watson", NC_CYAN), ("colin", "#3cff8c"),
                         ("winter", "#00f0ff"), ("neuro", "#508cff"),
                         ("dim", "#565b66"), ("system", NC_RED)):
            self.chat.tag_configure(tag, foreground=col)

        # --- bottom: rolodex + chairs + transmit/copy + receipt ---
        bottom = tk.Frame(self, bg=NC_BG)
        bottom.pack(fill=tk.X, padx=10, pady=(2, 10))
        for txt, fn in (("ROLODEX", self._rolodex),
                        ("LIBRARIAN", lambda: self._summon("lib")),
                        ("WATSON", lambda: self._summon("watson")),
                        ("JACK", lambda: self._summon("jack"))):
            tk.Button(bottom, text=txt, command=fn, bg="#1c1a06", fg=NC_YELLOW,
                      relief=tk.RAISED, bd=2, font=("Consolas", 9, "bold"),
                      padx=10, pady=2).pack(side=tk.LEFT, padx=(0, 6))
        tk.Button(bottom, text="COPY ⧉", command=self._copy_transcript,
                  bg="#0a2a3d", fg="#9be8ff", relief=tk.RAISED, bd=2,
                  font=("Consolas", 10, "bold"), padx=10, pady=2
                  ).pack(side=tk.RIGHT, padx=(8, 0))
        tk.Button(bottom, text="TRANSMIT ↵", command=self._transmit,
                  bg="#3d3606", fg=NC_YELLOW, relief=tk.RAISED, bd=2,
                  font=("Consolas", 10, "bold"), padx=14, pady=2
                  ).pack(side=tk.RIGHT, padx=(8, 0))
        self.lbl_receipt = tk.Label(bottom, text="receipt: —", bg=NC_BG, fg="#565b66",
                                    font=("Consolas", 9))
        self.lbl_receipt.pack(side=tk.RIGHT, padx=10)

        entry_box = tk.Frame(bottom, bg=NC_BG)
        entry_box.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8), pady=2)
        for txt, fn in (("COLIN LINK", self._colin_link),
                        ("BRIDGE TEST", self._bridge_test),
                        ("DIAG", self._diag),
                        ("PUSH PERSONAS", self._push_personas),
                        ("PUSH CODEX", self._push_codex)):
            tk.Button(entry_box, text=txt, command=fn, bg="#0a2a3d", fg="#9be8ff",
                      relief=tk.RAISED, bd=2, font=("Consolas", 8, "bold"),
                      padx=6, pady=1).pack(side=tk.LEFT, padx=(0, 4))
        self.lbl_tokens = tk.Label(entry_box, text="TOKENS —", bg=NC_BG, fg="#565b66",
                                   font=("Consolas", 8, "bold"))
        self.lbl_tokens.pack(side=tk.RIGHT)
        self.cmd = tk.Text(entry_box, bg=NC_PANEL, fg=NC_WHITE, relief=tk.FLAT,
                           insertbackground=NC_YELLOW, font=("Consolas", 12),
                           highlightthickness=1, highlightbackground="#8a7410",
                           highlightcolor=NC_YELLOW, height=2, wrap=tk.WORD)
        self.cmd.pack(fill=tk.X, pady=(4, 0))
        self.cmd.bind("<Return>", self._transmit)
        self.bind_all("<Return>", self._enter_trace)


        self.view = ((1.0, 0.0), (0.0, 0.0))
        self.hit = {}
        self._grab = None
        self._moved = False
        self._start = (0, 0)
        self._hr = (None, None)
        self.renderer = None
        self._vig = None

        self.after(120, self._frame)
        self._tick_status()
        self._tick_hr()
        self._ecg_tick()
        self._rail_highlight()
        self._mock_transcript()
        WristInboxWatch(self).start()
        # Active-council daemon: Wintermute watches persona drift (port 5)
        self.drift_watch = PersonaDriftWatch(self)
        self.drift_watch.start()
        self._check_persona_drift_at_boot()

    # ---------- transcript ----------
    def say(self, who, text, color="watson"):
        self.chat.config(state=tk.NORMAL)
        stamp = time.strftime("%H:%M")
        self.chat.insert(tk.END, f"{who} · {stamp}\n", (color,))
        self.chat.insert(tk.END, f"{text}\n\n", "dim" if color == "author" else color)
        self.chat.see(tk.END)
        self.chat.config(state=tk.DISABLED)

    def _mock_transcript(self):
        self.say("SYSTEM", "v9 TEST — organs live. Plain text goes to the "
                           "active chair's mind. /help for the ritual set.", "system")

    def on_wrist_message(self, sender, text):
        color = "colin" if "COLIN" in sender.upper() else "watson"
        self.say(sender, text, color)

    # ---------- drift radar (port 5, from v7 L3287-3313) ----------
    def _check_persona_drift_at_boot(self):
        try:
            rep = persona_drift_report()
            if rep["alert"]:
                self._on_drift_alert(rep)
        except Exception:
            pass

    def _on_drift_alert(self, rep):
        seats_over = ", ".join(
            "%s (%s%%)" % (self.personas.get(pid, {}).get("name", pid),
                           s["drift"])
            for pid, s in rep["seats"].items() if s["drift"] >= rep["threshold"]
        ) or "codex structure"
        if rep["alert"]:
            self.say("WINTERMUTE",
                     "[PERSONA DRIFT ALERT]\n"
                     "- Drift >= %s%% in: %s\n"
                     "- Measured against the accepted baseline "
                     "(~/.sprawl/persona_baseline.json). Inspect the codex "
                     "before trusting the voices; re-baseline with /drift "
                     "accept only if the change was conscious."
                     % (rep["threshold"], seats_over), "winter")
        else:
            self.say("NEUROMANCER",
                     "[DRIFT RESOLVED]\n- Council back within %s%% of canon. "
                     "Worst seat now %s%%.\n- The signal is clean again."
                     % (rep["threshold"], rep["worst"]), "neuro")

    # ---------- organs ----------
    def _speak_to_active(self, text):
        if self._llm_busy:
            self.say("SYSTEM", "Core is still answering the last call — one "
                               "spotlight at a time.", "system")
            return
        pid = self.council_active
        persona = self.personas.get(pid, {"name": pid.upper(), "prompt": ""})
        name = persona["name"]
        # Brunner phage: PII never enters the LLM context (v7 outbound scrub).
        raw_len = len(text)
        text, phage_det = scrub_text(text)
        if phage_det:
            self.say("WATSON", format_audit_report(
                "LLM_PAYLOAD", phage_det, raw_len, len(text)), "watson")
        self.history[pid].append(("user", text))
        # Port 6: fortified system prompt, v7 call-site shape — persona +
        # GIBSONIAN_INVARIANT + vault RAG (>=2-word overlap, top 3) +
        # deterministic GROUND TRUTH. The seat answers from the record or
        # says "No grounded record of that."
        vault_rag = scan_vault_notes(text)
        fortified_system = (persona["prompt"] + "\n\n" + GIBSONIAN_INVARIANT
                            + "\n" + vault_rag + "\n"
                            + get_ground_truth_block())
        messages = [{"role": "system", "content": fortified_system}]
        for role, content in self.history[pid]:
            messages.append({"role": role, "content": content})
        self._llm_busy = True
        self.lbl_chair.config(text=f"◈ {name} THINKING…")
        marker = self.say_return_marker(name)

        # v7 Rung 4 streaming: hold the first 64 chars until an opener
        # verdict is possible, then stream live onto the marker line.
        # The canonical record + final render are scrubbed (sycophancy phage).
        stream_buf = []
        held = []
        held_len = 0

        def on_token(tok):
            nonlocal held, held_len
            if held is not None:
                held.append(tok)
                held_len += len(tok)
                if held_len >= 64:
                    prefix = "".join(held)
                    held = None
                    prefix, _ch = scrub_sycophancy_prefix(prefix)
                    stream_buf.append(prefix)
                    self.after(0, self._replace_marker, marker, name, prefix)
                return
            stream_buf.append(tok)
            self.after(0, self._replace_marker, marker, name,
                       "".join(stream_buf))

        def done(reply):
            self._llm_busy = False
            self.lbl_chair.config(text=f"◈ {name}")
            reply, _ch = scrub_sycophancy(reply)
            self.history[pid].append(("assistant", reply))
            self.after(0, self._replace_marker, marker, name, reply)

        def fail(err):
            self._llm_busy = False
            self.lbl_chair.config(text=f"◈ {name}")
            self.after(0, self._replace_marker, marker, name, err, True)

        self.llama.ask(messages, done, fail, on_token=on_token)

    def say_return_marker(self, name):
        """Insert a 'thinking' line; returns its index for replacement."""
        self.chat.config(state=tk.NORMAL)
        self.chat.insert(tk.END, f"{name} · {time.strftime('%H:%M')}\n", ("watson",))
        self.chat.insert(tk.END, "…\n\n", ("thinking",))
        self.chat.see(tk.END)
        self.chat.config(state=tk.DISABLED)
        self._marker_span = 2  # the "…\n\n" block occupies 2 lines
        return int(self.chat.index("end-1c").split(".")[0]) - 2

    def _copy_transcript(self):
        """Dump the whole transcript to the clipboard (widget is read-only but copyable)."""
        try:
            txt = self.chat.get("1.0", tk.END)
            self.clipboard_clear()
            self.clipboard_append(txt)
            self.say("SYSTEM", "transcript copied to clipboard (%d chars)" % len(txt), "system")
        except Exception as e:
            self.say("SYSTEM", "copy failed: %s" % e, "system")

    def _receipt(self, event, detail):
        import hashlib
        h = hashlib.sha256((event + detail).encode()).hexdigest()[:12]
        self.lbl_receipt.config(text=f"receipt: {event} {h}")
        try:
            with open(os.path.expanduser("~/Sprawl/prototype/sprawl_delegate/ledger.jsonl"), "a") as f:
                f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                    "event": event, "detail": detail, "sha": h}) + "\n")
        except Exception:
            pass

    def _colin_link(self):
        self._dispatch_colin("cockpit link check from Sculptor")
        self._receipt("colin_link", "dispatched")
        self.say("SYSTEM", "Colin link dispatched (/msg).", "system")

    def _bridge_up(self):
        import subprocess
        r = subprocess.run(["bash", os.path.expanduser("~/Sprawl/launch/sprawl-bridge-up.sh")],
                             capture_output=True, text=True)
        out = (r.stdout + r.stderr).strip().splitlines()
        tail = out[-1] if out else "no output"
        self.say("SYSTEM", "bridge up: " + tail + (" (rc=%d)" % r.returncode if r.returncode else ""), "system")
        self._receipt("bridge_up", "ok" if r.returncode == 0 else "fail")
        self._bridge_test()

    def _bridge_down(self):
        import subprocess
        subprocess.run(["bash", os.path.expanduser("~/Sprawl/launch/sprawl-bridge-down.sh")])
        self.say("SYSTEM", "bridge down sent", "system")
        self._receipt("bridge_down", "ok")

    def _bridge_test(self):
        try:
            with urllib.request.urlopen(BRIDGE_URL + "/status", timeout=2) as r:
                ok = r.status == 200
        except Exception as e:
            ok = False
        self.say("SYSTEM", "bridge %s %s" % (BRIDGE_URL, "UP" if ok else "DOWN"), "system")
        self._receipt("bridge_test", "up" if ok else "down")

    DIAG_ROUTES = [
        (("code", "python", "bug", "error", "traceback", "git", "script"), ("gentry", "chrome")),
        (("hardware", "tech", "driver", "gpu", "vulkan", "usb", "device"), ("jack",)),
        (("health", "hr", "biometric", "telemetry", "battery", "wire", "watch"), ("watson", "colin")),
        (("learn", "train", "persona", "model", "prompt", "memory"), ("neuro", "winter")),
    ]

    def _diag(self):
        last = ""
        for role, content in reversed(self.history.get(self.council_active, [])):
            if role == "user":
                last = content.lower(); break
        target = "lib"
        for keys, pids in self.DIAG_ROUTES:
            if any(k in last for k in keys):
                target = pids[0]; break
        self._summon(target)
        self.say("SYSTEM", f"DIAG routed (deterministic) to {target.upper()} on: {last[:60]!r}", "system")
        self._receipt("diag", f"{target}:{last[:40]}")

    def _core_up(self):
        import subprocess
        model = os.path.expanduser("~/models/qwen3.5-9b-q4_k_m.gguf")
        sha = "03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8"
        url = "http://127.0.0.1:11435/v1/models"
        try:
            urllib.request.urlopen(url, timeout=2); self.say("SYSTEM", "core already up :11435", "system"); return
        except Exception:
            pass
        gate = subprocess.run(["bash", os.path.expanduser("~/Sprawl/prototype/sprawl_delegate/preflight.sh"), model, sha],
                              capture_output=True, text=True)
        if gate.returncode != 0:
            self.say("SYSTEM", "PREFLIGHT FAIL — core not started: " + gate.stdout.strip(), "system")
            self._receipt("core_up", "preflight_fail"); return
        subprocess.Popen(["llama-server", "-m", model, "--host", "127.0.0.1", "--port", "11435",
                          "-c", "4096", "-ngl", "99", "-t", "6", "--reasoning", "off"],
                         stdout=open("/tmp/sprawl-core.log", "a"), stderr=subprocess.STDOUT)
        for _ in range(60):
            try:
                urllib.request.urlopen(url, timeout=2); break
            except Exception:
                time.sleep(1)
        self.say("SYSTEM", "core up on :11435 (gated)", "system")
        self._receipt("core_up", "ok")

    def _core_down(self):
        import subprocess
        subprocess.run(["pkill", "-f", "llama-server .*11435"])
        self.say("SYSTEM", "core stopped on :11435", "system")
        self._receipt("core_down", "ok")

    def _push_seat(self):
        import hashlib, subprocess
        pid = self.council_active
        codex = os.environ.get("SPRAWL_CODEX") or os.path.expanduser("~/rig/sovereign-rig/config/sprawl_council_personas.md")
        vault = os.environ.get("SPRAWL_VAULT") or os.path.expanduser("~/rig/sovereign-rig/vault/notes")
        env = dict(os.environ, SPRAWL_CODEX=codex, SPRAWL_VAULT=vault)
        r = subprocess.run(["python3", os.path.expanduser("~/Sprawl/prototype/seed_vault.py")],
                           capture_output=True, text=True, env=env)
        card = os.path.join(vault, f"persona-{pid}.md")
        h = hashlib.sha256(open(card, "rb").read()).hexdigest()[:12] if os.path.exists(card) else "none"
        self.say("SYSTEM", f"PUSH {pid}: card synced, sha {h}", "system")
        self._receipt("push_seat", f"{pid}:{h}")

    def _correct(self, text):
        """/correct <text> — append a correction to the active chair's vault card,
        hash-chained (each entry stores the previous entry's sha256) so any
        later silent edit breaks the chain and is detectable."""
        import hashlib
        pid = self.council_active
        vault = os.environ.get("SPRAWL_VAULT") or os.path.expanduser("~/rig/sovereign-rig/vault/notes")
        card = os.path.join(vault, f"persona-{pid}.md")
        prev = ""
        if os.path.exists(card):
            prev = hashlib.sha256(open(card, "rb").read()).hexdigest()
        ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        entry = (f"\n## correction {ts}\nprev-sha256: {prev or 'GENESIS'}\n"
                 f"sha256-of-entry: PENDING\n\n{text}\n")
        ehash = hashlib.sha256(entry.replace("PENDING", "").encode()).hexdigest()
        entry = entry.replace("PENDING", ehash)
        with open(card, "a", encoding="utf-8") as f:
            f.write(entry)
        self.say("WATSON", f"[CORRECTION LOGGED // {pid.upper()}] {ts} entry-sha {ehash[:12]} chain-prev {prev[:12] if prev else 'GENESIS'}", "watson")
        self._receipt("correct", f"{pid}:{ehash[:12]}")

    def _replace_marker(self, marker, name, reply, is_err=False):
        self.lbl_tokens.config(text="TOKENS %d" % len(reply))
        self._last_reply = ("%d chars" % len(reply)) if reply else "empty"
        self.chat.config(state=tk.NORMAL)
        # delete exactly the previously inserted block (it may span multiple
        # lines — a fixed 2-line delete left residue and duplicated replies)
        span = getattr(self, "_marker_span", 2)
        try:
            self.chat.delete(f"{marker}.0", f"{marker + span}.0")
        except tk.TclError:
            pass
        self.chat.insert(f"{marker}.0", f"{reply}\n\n",
                         ("system" if is_err else "watson",))
        self._marker_span = reply.count("\n") + 2
        self.chat.see(tk.END)
        self.chat.config(state=tk.DISABLED)

    def _dispatch_colin(self, txt):
        receipts = []
        try:
            data = json.dumps({"text": txt, "sender": "SCULPTOR"}).encode("utf-8")
            r = urllib.request.Request(BRIDGE_URL + "/inbox/push",
                                       data=data, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(r, timeout=3) as resp:
                body = resp.read().decode("utf-8", "replace")
            receipts.append(f"bridge inbox: QUEUED ({body.strip()[:40]})"
                            if resp.status == 200 else f"bridge inbox: HTTP {resp.status}")
        except Exception as e:
            receipts.append(f"bridge inbox: DOWN ({type(e).__name__})")
        delivered = any("QUEUED" in r for r in receipts)
        head = "[COLIN DISPATCH // RECEIPTS]" if delivered else "[COLIN DISPATCH // NO CHANNEL]"
        self.say("WATSON", head + "\n" + "\n".join(f"• {r}" for r in receipts) +
                 f"\n• Message: \"{txt[:80]}\"" +
                 ("" if delivered else "\n• Nothing reached Colin. The rig will "
                                      "not say 'delivered' when nothing did."),
                 "watson")

    def _kick(self, ms):
        try:
            res = subprocess.run(
                f"adb -s {COLIN_ADB} shell am broadcast -a com.sprawl.colin.KICK --ei ms {ms}",
                shell=True, capture_output=True, text=True, timeout=5)
            out = (res.stdout or "").strip()
            if res.returncode == 0 and "Broadcast completed" in out:
                self.say("WATSON", f"[KICK RECEIPT] {ms}ms pulse via kiosk "
                                   f"receiver. Verify on the wrist.", "watson")
                return
            res2 = subprocess.run(
                f"adb -s {COLIN_ADB} shell cmd vibrator_manager synced oneshot {ms}",
                shell=True, capture_output=True, text=True, timeout=4)
            err2 = (res2.stderr or "").strip()
            if res2.returncode == 0 and not err2:
                self.say("WATSON", f"[KICK RECEIPT // FALLBACK] receiver path "
                                   f"unavailable; direct LRA fired {ms}ms.", "watson")
            else:
                self.say("SYSTEM", f"[KICK FAILED] receiver: {out[:80]!r} · "
                                   f"LRA: {err2[:80]!r}. Colin unreachable.", "system")
        except Exception as e:
            self.say("SYSTEM", f"[KICK FAILED] {e}", "system")

    # ---------- render loop ----------
    def _on_resize(self, _e):
        w = max(320, min(self.disk.winfo_width(), self.disk.winfo_height()) - 20)
        if self.renderer is None or self.renderer.size != w:
            self.renderer = NeonDisk(w)
            self._vig = self._build_vignette(w)

    def _build_vignette(self, size):
        vig = Image.new("L", (size, size), 0)
        vd = ImageDraw.Draw(vig)
        vd.ellipse((-size * 0.15, -size * 0.15, size * 1.15, size * 1.15), fill=90)
        vig = vig.filter(ImageFilter.GaussianBlur(radius=size // 10))
        vig = vig.point(lambda v: 90 + v)
        alpha = vig.point(lambda v: 255 - v)
        black = Image.new("RGBA", (size, size), (0, 0, 0, 255))
        black.putalpha(alpha)
        return ImageTk.PhotoImage(black)

    def _frame(self):
        t_start = time.perf_counter()
        try:
            if self.renderer is None:
                self._on_resize(None)
            size = self.renderer.size
            img = self.renderer.render(self.view, self.council_active,
                                       self._hr[0], self._hr[1],
                                       time.time() - self.t0)
            self._photo = ImageTk.PhotoImage(img)
            self.disk.delete("all")
            ox = (self.disk.winfo_width() - size) // 2
            oy = (self.disk.winfo_height() - size) // 2
            self.disk.create_image(ox, oy, image=self._photo, anchor="nw")
            if self._vig is not None:
                self.disk.create_image(ox, oy, image=self._vig, anchor="nw")
            self._overlay(ox, oy, size)
        except Exception:
            import traceback
            traceback.print_exc()
        finally:
            dt = (time.perf_counter() - t_start) * 1000
            self._ft.append(dt)
            if len(self._ft) > 50:
                self._ft.pop(0)
            self.after(self.FRAME_MS, self._frame)

    def frame_ms_avg(self):
        return sum(self._ft) / len(self._ft) if self._ft else 0.0

    def _overlay(self, ox, oy, size):
        c = self.disk
        cx, cy = ox + size / 2, oy + size / 2
        r = size / 2 - 8
        self.hit.clear()
        pulse = 0.5 + 0.5 * math.sin((time.time() - self.t0) * 2 * math.pi / 1.7)
        m, L = 4, 26
        for (bx, by, dx, dy) in ((ox + m, oy + m, 1, 1),
                                 (ox + size - m, oy + m, -1, 1),
                                 (ox + m, oy + size - m, 1, -1),
                                 (ox + size - m, oy + size - m, -1, -1)):
            c.create_line(bx, by, bx + dx * L, by, fill=NC_BLUE, width=2)
            c.create_line(bx, by, bx, by + dy * L, fill=NC_BLUE, width=2)
        c.create_text(ox + m + 6, oy + m + 16, anchor="w",
                      text="LINK RING // LIVE", fill=NC_GREEN_DIM,
                      font=("Consolas", 8))
        c.create_text(ox + size - m - 6, oy + size - m - 16, anchor="e",
                      text="SECTOR GRID LIVE", fill=NC_GREEN_DIM,
                      font=("Consolas", 8))

        # v10: honest ring graph replaces the Poincare disk — core at center,
        # chairs evenly on a ring, EDGES drawn as chords.
        core = (cx, cy)
        c.create_oval(core[0] - 5 - pulse * 2, core[1] - 5 - pulse * 2,
                      core[0] + 5 + pulse * 2, core[1] + 5 + pulse * 2,
                      fill=NC_GREEN, outline=NC_WHITE)
        c.create_text(cx, cy + 16, text="CORE", fill=NC_GREEN_DIM,
                      font=("Consolas", 8), anchor="n")
        self.hit["core"] = core

        ring_r = r * 0.78
        pos = {}
        n = len(COUNCIL)
        for i, (pid, label, u, rgb, status) in enumerate(COUNCIL):
            ang = -math.pi / 2 + 2 * math.pi * i / n
            pos[pid] = (cx + ring_r * math.cos(ang), cy + ring_r * math.sin(ang))
        for a, b in EDGES:
            if a in pos and b in pos:
                c.create_line(pos[a][0], pos[a][1], pos[b][0], pos[b][1],
                              fill="#1c2a38", width=2)
        c.create_oval(cx - ring_r, cy - ring_r, cx + ring_r, cy + ring_r,
                      outline="#16222e", width=1)

        sweep_ang = ((time.time() - self.t0) * 0.22) % (2 * math.pi)
        for pid, label, u, rgb, status in COUNCIL:
            sx, sy = pos[pid]
            active = pid == self.council_active
            quar = status == "QUARANTINED"
            col = "#%02x%02x%02x" % rgb
            bearing = math.atan2(-(sy - cy), sx - cx) % (2 * math.pi)
            da = abs((bearing - sweep_ang + math.pi) % (2 * math.pi) - math.pi)
            ping = da < 0.12
            dot = 6 if active else 4
            if active:
                halo = 10 + pulse * 3
                c.create_oval(sx - halo, sy - halo, sx + halo, sy + halo,
                              outline=col, width=1)
                c.create_text(sx, sy - 16, text=label, fill=NC_YELLOW,
                              font=("Consolas", 9, "bold"))
            elif quar:
                c.create_oval(sx - 9, sy - 9, sx + 9, sy + 9,
                              outline=NC_RED, dash=(2, 3))
                c.create_text(sx, sy - 16, text=label, fill=NC_RED,
                              font=("Consolas", 9))
            else:
                c.create_text(sx, sy - 16, text=label, fill=NC_WHITE,
                              font=("Consolas", 9))
            if ping and not active:
                c.create_oval(sx - 11, sy - 11, sx + 11, sy + 11,
                              outline=col, width=1)
            c.create_oval(sx - dot, sy - dot, sx + dot, sy + dot,
                          fill=col, outline=NC_WHITE if active else "")
            self.hit[pid] = (sx, sy)

        hr, age = self._hr
        if hr is not None and (age is None or age < 600):
            col_hr, tag = NC_RED, f"HR {hr:.0f}"
        else:
            col_hr, tag = "#22242e", "HR —"
        c.create_text(ox + size - 12, oy + size / 2 + 34, text=tag,
                      fill=col_hr, font=("Consolas", 12, "bold"), anchor="e")

    # ---------- interaction ----------
    def _press(self, e):
        size = self.renderer.size if self.renderer else 640
        ox = (self.disk.winfo_width() - size) // 2
        oy = (self.disk.winfo_height() - size) // 2
        r = size / 2 - 8
        z = ((e.x - ox - size / 2) / r, (e.y - oy - size / 2) / r)
        self._start = (e.x, e.y)
        self._moved = False
        self._grab = None
        if _pc_abs2(z) < 0.999:
            self._grab = _pc_apply(_pc_inverse(self.view), z)

    def _motion(self, e):
        if self._grab is None:
            return
        sx, sy = self._start
        if not self._moved and (e.x - sx) ** 2 + (e.y - sy) ** 2 < 25:
            return
        size = self.renderer.size
        ox = (self.disk.winfo_width() - size) // 2
        oy = (self.disk.winfo_height() - size) // 2
        r = size / 2 - 8
        z = ((e.x - ox - size / 2) / r, (e.y - oy - size / 2) / r)
        if _pc_abs2(z) >= 0.999:
            return
        self._moved = True
        self.view = _pc_compose(_pc_translation((-z[0], -z[1])),
                                _pc_translation(self._grab))

    def _release(self, e):
        grab = self._grab
        self._grab = None
        if grab is not None and not self._moved:
            self._click(e)

    def _click(self, e):
        best, bd = None, 24 * 24
        for pid, (sx, sy) in self.hit.items():
            d = (e.x - sx) ** 2 + (e.y - sy) ** 2
            if d <= bd:
                best, bd = pid, d
        if best is None:
            return
        if best == "core":
            self.view = ((1.0, 0.0), (0.0, 0.0))
            self.say("SYSTEM", "Manifold re-centered on the core.", "system")
        else:
            self._summon(best)

    def _summon(self, pid):
        u = next((u for p, _, u, _, _ in COUNCIL if p == pid), None)
        if u is None:
            return
        self._usage[pid] = self._usage.get(pid, 0) + 1
        self._rail_reorder()
        self.council_active = pid
        name = self.personas.get(pid, {}).get("name", pid.upper())
        self.view = _pc_translation(u)
        self._rail_highlight()
        self.lbl_chair.config(text=f"◈ {name}")
        self.say("SYSTEM", f"{name} holds the active chair. Speak and the core "
                           f"answers in their voice.", "system")

    def _rail_highlight(self):
        for p, (row, name, stat) in self.rail_rows.items():
            if p == self.council_active:
                row.config(bg="#1c1a06")
                name.config(bg="#1c1a06", fg=NC_YELLOW)
                stat.config(bg="#1c1a06")
            else:
                quar = p == "antechamber"
                row.config(bg="#0a0a10")
                name.config(bg="#0a0a10", fg=NC_RED if quar else "#c8d6e5")
                stat.config(bg="#0a0a10")

    # ---------- status ----------
    def _tick_status(self):
        try:
            self.lbl_clock.config(text=time.strftime("%H:%M"))
            ok = bridge_status()
            self.diode_bridge.config(text="● BRIDGE" if ok else "◌ BRIDGE",
                                     fg=NC_GREEN if ok else NC_DIM)
            res = subprocess.run(["adb", "-s", COLIN_ADB, "get-state"],
                                 capture_output=True, text=True, timeout=2.5)
            cok = res.stdout.strip() == "device"
            self.diode_colin.config(text="● COLIN" if cok else "◌ COLIN",
                                    fg=NC_GREEN if cok else NC_DIM)
            batt = watch_battery()
            self.lbl_batt.config(text=f"⚡ {batt}%" if batt is not None else "⚡ —")
            favg = self.frame_ms_avg()
            self.lbl_fps.config(text=f"{favg:.1f} ms/frame" if favg else "")
        except Exception:
            pass
        self.after(5000, self._tick_status)

    def _tick_hr(self):
        self._hr = latest_hr()
        self.after(15000, self._tick_hr)

    # ---------- command line ----------
    CHAIR_ALIASES = {"lib": "lib", "librarian": "lib", "watson": "watson",
                     "jack": "jack", "chrome": "gentry", "gentry": "gentry",
                     "winter": "winter", "wintermute": "winter",
                     "neuro": "neuro", "neuromancer": "neuro",
                     "colin": "colin", "dixie": "dixie"}

    DOORS = ["/help", "/msg", "/kick", "/vault", "/links", "/bridge", "/correct",
             "/drift", "/ast", "/accent", "/status", "/summon", "/freeze", "/who", "/rigstat",
             "/lattice", "/rigstat", "/checkpatch", "/correlate"]

    def _rolodex(self):
        top = tk.Toplevel(self)
        top.title("DOOR ROLODEX")
        top.configure(bg=NC_BG)
        ent = tk.Entry(top, bg=NC_PANEL, fg=NC_WHITE, insertbackground=NC_YELLOW,
                       font=("Consolas", 11))
        ent.pack(fill=tk.X, padx=8, pady=8)
        lst = tk.Listbox(top, bg=NC_PANEL, fg=NC_WHITE, font=("Consolas", 11),
                         width=40, height=14)
        lst.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))
        def refresh(*_):
            q = ent.get().lower()
            lst.delete(0, tk.END)
            for d in self.DOORS:
                if q in d:
                    lst.insert(tk.END, d)
        ent.bind("<KeyRelease>", refresh)
        def run_selected(_e=None):
            sel = lst.curselection()
            if not sel:
                return
            cmd = lst.get(sel[0])
            self.cmd.delete(0, tk.END)
            self.cmd.insert(0, cmd)
            top.destroy()
            self._transmit()
        lst.bind("<Double-Button-1>", run_selected)
        refresh()
        self._receipt("rolodex", "opened")

    def _rigstat(self):
        import urllib.request as _u
        out = []
        try:
            with _u.urlopen("http://127.0.0.1:11435/metrics", timeout=2) as r:
                mt = r.read().decode(errors="replace")
            for line in mt.splitlines():
                if line.startswith("llamacpp:tokens_generated_total") or line.startswith("llamacpp:prompt_tokens_total"):
                    out.append(line.strip())
        except Exception:
            out.append("core metrics: unreachable")
        out.append("last_reply: %s" % getattr(self, "_last_reply", "none yet"))
        if not any(l.startswith("llamacpp") for l in out):
            out.append("note: /metrics off on the core — showing client-side last reply only")
        self.say("WATSON", "[RIGSTAT // DETERMINISTIC]\n" + "\n".join(out), "watson")
        self._receipt("rigstat", "ok")

    def _rail_add(self, pid, label, rgb, status):
        rail = self._rail_container
        row = tk.Frame(rail, bg="#0a0a10", cursor="hand2")
        row.pack(fill=tk.X, pady=0, ipady=1, padx=1)
        col = "#%02x%02x%02x" % rgb
        inside = tk.Frame(row, bg="#0a0a10")
        inside.pack(fill=tk.X, padx=6, pady=1)
        dot = tk.Label(inside, text="●", bg="#0a0a10", fg=col, font=("Consolas", 8))
        dot.pack(side=tk.LEFT)
        name = tk.Label(inside, text=label, bg="#0a0a10", fg="#c8d6e5",
                        font=("Consolas", 8, "bold"))
        name.pack(side=tk.LEFT, padx=(4, 0))
        stat = tk.Label(row, text=status, bg="#0a0a10", fg="#565b66",
                        font=("Consolas", 7))
        stat.pack(anchor="w", padx=18)
        for w in (row, inside, dot, name, stat):
            w.bind("<Button-1>", lambda _e, p=pid: self._summon(p))
        self.rail_rows[pid] = (row, name, stat)

    def _rail_reorder(self):
        order = sorted(self._usage, key=lambda p: -self._usage[p])
        for pid in order:
            if pid in self.rail_rows:
                self.rail_rows[pid][0].pack_forget()
        for pid in order:
            if pid in self.rail_rows:
                self.rail_rows[pid][0].pack(fill=tk.X, pady=1, ipady=2, padx=1)

    def _physarum(self):
        import subprocess
        subprocess.Popen(["python3", os.path.expanduser("~/Sprawl/prototype/sprawl_physarum_widget.py")])
        self.say("SYSTEM", "physarum network viewer launched (separate window)", "system")
        self._receipt("physarum", "launched")

    def _push_personas(self):
        import subprocess
        env = dict(os.environ, SPRAWL_CODEX=os.environ.get("SPRAWL_CODEX") or os.path.expanduser("~/rig/sovereign-rig/config/sprawl_council_personas.md"),
                   SPRAWL_VAULT=os.environ.get("SPRAWL_VAULT") or os.path.expanduser("~/rig/sovereign-rig/vault/notes"))
        r = subprocess.run(["python3", os.path.expanduser("~/Sprawl/prototype/seed_vault.py")],
                           capture_output=True, text=True, env=env)
        self.say("SYSTEM", "PUSH PERSONAS: " + ("synced" if r.returncode == 0 else "FAILED"), "system")
        self._receipt("push_personas", "ok" if r.returncode == 0 else "fail")

    def _push_codex(self):
        import subprocess
        r = subprocess.run(["git", "-C", os.path.expanduser("~/rig/sovereign-rig"),
                            "pull", "--ff-only"], capture_output=True, text=True)
        self.say("SYSTEM", "PUSH CODEX: rig repo " + ("updated" if r.returncode == 0 else "FAILED"), "system")
        self._receipt("push_codex", "ok" if r.returncode == 0 else "fail")

    def _ecg_tick(self):
        c = self.ecg
        c.delete("all")
        hr, age = self._hr
        online = hr is not None and (age is None or age < 600)
        w = 250
        if not online:
            c.create_line(0, 13, w, 13, fill="#22242e", width=2)  # flat line = Colin offline
        else:
            import math as _m
            pts = []
            t = (time.time() * 2.2) % 1.0
            for x in range(0, w, 2):
                u = (x / w + t) % 1.0
                y = 13 - 7 * _m.exp(-((u - 0.5) ** 2) / 0.004) * _m.sin(u * 40)
                pts += [x, y]
            c.create_line(*pts, fill=NC_RED, width=2)
        c.create_text(4, 6, anchor="w", text="ECG", fill="#565b66", font=("Consolas", 7))
        self.after(120, self._ecg_tick)

    def _enter_trace(self, event=None):
        try:
            with open("/tmp/enter_trace.log", "a") as f:
                f.write("%s focus=%s raw=%r\n" % (time.strftime("%H:%M:%S"), self.focus_get(), self.cmd.get()[:40]))
        except Exception:
            pass
        return self._transmit(event)

    def _transmit(self, event=None):
        raw = self.cmd.get().strip()
        if not raw:
            return
        self.cmd.delete(0, tk.END)
        self.cmd.focus_set()  # keep Enter working after button clicks steal focus
        low = raw.lower()

        if low in ("/help", "help"):
            self.say("SCULPTOR", raw, "sculptor")
            self.say("WATSON", "Rituals: plain text = talk to active chair · "
                               "/msg <text> = dispatch to Colin's wrist · "
                               "/kick [ms] = haptic pulse · /status · /summon "
                               "<seat> · /vault [query] · /drift [accept] · "
                               "/accent = lock status · /clear.", "watson")
        elif low.startswith("/msg"):
            self.say("SCULPTOR", raw, "sculptor")
            txt = raw[4:].strip()
            if txt:
                # Accent gate (port 4): /msg is v9's one off-device door. If
                # the gates are armed (enrollment), the accent must ride in
                # this message or a TTL window must be open.
                if self._gate_blocks("WRIST PUSH", raw):
                    return
                # Brunner phage: the watch gets the scrubbed text, the
                # transcript records exactly what was redacted.
                clean, det = scrub_text(txt)
                if det:
                    self.say("WATSON", format_audit_report(
                        "WRIST_OUTBOUND", det, len(txt), len(clean)), "watson")
                self._dispatch_colin(clean)
            else:
                self.say("WATSON", "Usage: /msg <text to send to watch>", "watson")
        elif low.startswith("/kick"):
            self.say("SCULPTOR", raw, "sculptor")
            parts = low.split()
            ms = parts[1] if len(parts) > 1 and parts[1].isdigit() else "250"
            self._kick(ms)
        elif low == "/phage":
            self.say("SCULPTOR", raw, "sculptor")
            # Self-test: run synthetic bait through the phage. If fewer than
            # 4 rule families fire, the scrub is broken and we say so — a
            # gate that cannot fail is not a gate (EXOCORTEX anti-decoration).
            bait = ("node %s:5555 mac AA:BB:CC:DD:EE:FF "
                    "Testoviron 200 mg weekly ssid HomeNet gps 51.50740,0.12780"
                    % _pinned_node())
            clean, det = scrub_text(bait)
            self.say("WATSON", format_audit_report(
                "PHAGE_SELFTEST", det, len(bait), len(clean)), "watson")
            if len(det) < 4:
                self.say("WATSON", "[!] PHAGE SELFTEST FAILED — only %d rule "
                                   "families fired. Outbound scrub is NOT "
                                   "trustworthy until fixed." % len(det), "watson")
            else:
                self.say("WATSON", "PHAGE SELFTEST PASS — %d rule families "
                                   "fired, scrub is armed." % len(det), "watson")
        elif low == "/vault" or low.startswith("/vault "):
            self.say("SCULPTOR", raw, "sculptor")
            q = raw[6:].strip()
            if not q:
                # Bare /vault: put the deterministic state on the glass.
                self.say("WATSON", get_ground_truth_block().strip(), "watson")
            else:
                rag = scan_vault_notes(q)
                if rag:
                    self.say("WATSON", rag.strip(), "watson")
                else:
                    self.say("WATSON", "No grounded record of that.", "watson")
        elif low == "/rigstat":
            self.say("SCULPTOR", raw, "sculptor")
            self._rigstat()
        elif low == "/bridge" or low.startswith("/bridge "):
            self.say("SCULPTOR", raw, "sculptor")
            arg = raw.split(None, 1)[1].strip().lower() if " " in raw else ""
            if arg == "up":
                self._bridge_up()
            elif arg == "down":
                self._bridge_down()
            else:
                self._bridge_test()
        elif low == "/correct":
            self.say("SCULPTOR", raw, "sculptor")
            self.say("WATSON", "usage: /correct <text> — hash-chained correction to the active chair card", "watson")
        elif low.startswith("/correct "):
            self.say("SCULPTOR", raw, "sculptor")
            self._correct(low[len("/correct "):].strip())
        elif low == "/links":
            self.say("SCULPTOR", raw, "sculptor")
            lines = ["[LINK RING // DETERMINISTIC EDGES]"]
            for a, b in EDGES:
                lines.append(f"- {a.upper()} <-> {b.upper()}")
            lines.append(f"- nodes: {len(COUNCIL)} chairs + core; active: {self.council_active.upper()}")
            self.say("WATSON", "\n".join(lines), "watson")
            self._receipt("links", f"{len(EDGES)} edges")
        elif low == "/drift" or low.startswith("/drift "):
            self.say("SCULPTOR", raw, "sculptor")
            if low == "/drift accept":
                old = persona_drift_report()
                data = _capture_drift_baseline()
                n = len(data.get("prompts", {}))
                self.say("WATSON",
                         "[PERSONA DRIFT BASELINE // NEUROMANCER SIGNS]\n"
                         "- Council re-baselined: %d seat prompts recorded "
                         "as accepted canon.\n"
                         "- Previous worst drift was %s%% — now 0%% by "
                         "definition.\n"
                         "- The radar remembers this state. Future silent "
                         "divergence trips the siren."
                         % (n, old["worst"]), "watson")
            else:
                rep = persona_drift_report()
                lines = ["[PERSONA DRIFT RADAR // WINTERMUTE COMPUTES]",
                         "- Threshold: %s%% | Worst seat: %s%%"
                         % (rep["threshold"], rep["worst"])]
                for pid, s in sorted(rep["seats"].items(),
                                     key=lambda kv: -kv[1]["drift"]):
                    name = self.personas.get(pid, {}).get("name", pid)
                    flag = "  <— DRIFT" if s["drift"] >= rep["threshold"] else ""
                    note = " (%s)" % s["note"] if "note" in s else ""
                    lines.append("- %s: %s%%%s%s" % (name, s["drift"], flag, note))
                if rep["extra_seats"]:
                    lines.append("- Codex added seats: %s"
                                 % ", ".join(rep["extra_seats"]))
                if rep["alert"]:
                    lines.append("[NEUROMANCER // SIGNAL] Council drift >= "
                                 "%s%%. The codex has diverged from canon. "
                                 "Inspect sprawl_council_personas.md before "
                                 "trusting the voices." % rep["threshold"])
                else:
                    lines.append("- Council stable. All seats within tolerance.")
                self.say("WATSON", "\n".join(lines), "watson")
        elif low == "/accent":
            self.say("SCULPTOR", raw, "sculptor")
            if ACCENT_AVAILABLE:
                self.say("WATSON", _accent.status(), "watson")
            else:
                self.say("WATSON", "[!] accent lock module not found — doors "
                                   "hard-locked (fail-safe)", "watson")
        elif low == "/ast":
            self.say("SCULPTOR", raw, "sculptor")
            ok, bad, tot = bin_ast_health()
            if bad:
                self.say("WATSON", "BIN AST HEALTH: %d/%d parse — BROKEN: %s"
                                   % (ok, tot, ", ".join(bad)), "watson")
            elif tot == 0:
                self.say("WATSON", "BIN AST HEALTH: no .py files in "
                                   "~/sovereign_rig/bin — nothing to check.", "watson")
            else:
                self.say("WATSON", "BIN AST HEALTH: %d/%d parse clean — all "
                                   "bin scripts compile." % (ok, tot), "watson")
        elif low == "/status":
            self.say("SCULPTOR", raw, "sculptor")
            hr, age = self._hr
            batt = watch_battery()
            hr_s = (f"{hr:.0f} bpm ({age:.0f}s old)"
                    if hr is not None and age is not None and age < 600
                    else "no pulse (off-wrist)")
            b_ok, b_bad, b_tot = bin_ast_health()
            bin_s = "bin %d/%d OK" % (b_ok, b_tot) + (
                " [BROKEN: %s]" % ", ".join(b_bad) if b_bad else "")
            self.say("WATSON", f"bridge {'HOT' if bridge_status() else 'COLD'} · "
                               f"battery {batt if batt is not None else '—'}% · "
                               f"pulse {hr_s} · chair {self.council_active} · "
                               f"core {'BUSY' if self._llm_busy else 'IDLE'} · "
                               f"{bin_s} · "
                               f"{self.frame_ms_avg():.1f} ms/frame", "watson")
        elif low.startswith("/summon"):
            self.say("SCULPTOR", raw, "sculptor")
            pid = low.split()[1] if len(low.split()) > 1 else ""
            match = next((p for p, lb, _, _, _ in COUNCIL
                          if p == pid or lb.lower() == pid), None)
            if match:
                self._summon(match)
            else:
                self.say("WATSON", "Seats: " + ", ".join(
                    p for p, _, _, _, _ in COUNCIL), "watson")
        elif low == "/clear":
            self.chat.config(state=tk.NORMAL)
            self.chat.delete("1.0", tk.END)
            self.chat.config(state=tk.DISABLED)
        else:
            self.say("SCULPTOR", raw, "sculptor")
            words = set(re.findall(r"[a-z]+", low))
            hit = next((CHAIR_ALIASES[w] for w in words if w in CHAIR_ALIASES), None)
            if hit and hit != self.council_active:
                self._summon(hit)
            self._speak_to_active(raw)


if __name__ == "__main__":
    Bridge().mainloop()

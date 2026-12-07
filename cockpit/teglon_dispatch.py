#!/usr/bin/env python3
"""
THE SPRAWL RIG // TEGLON DISPATCH (teglon_dispatch.py)
=============================================================================
Edge-based deterministic persona router. The Librarian is the resident seat;
specialists are summoned for one turn when the query's NORTH edge locks to
exactly one specialist. No swarm, no bleed, no wasted tokens.

- NORTH: domain keyword contract (the routing edge, weight-evolutive)
- EAST:  somatic contract via Colin (wrist ledger; honest NO SIGNAL)
- SOUTH: memory contract (specialist prompt token cap)
- WEST:  POSIX fence (LF, 0755, static ports)

State: ~/.sprawl/teglon_state.json — weights EMA-evolve on outcomes:
kept answer strengthens the seat's edge, abort decays it. Zero LLM tokens.
=============================================================================
"""

import json
import math
import os
import re
import time
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

STATE_PATH = os.path.expanduser("~/.sprawl/teglon_state.json")
LEDGER_CANDIDATES = [
    os.path.expanduser("~/sovereign_rig/wrist_link_ledger.jsonl"),
    os.path.expanduser("~/wrist_link_ledger.jsonl"),
    os.path.expanduser("~/sovereign_rig/bin/wrist_link_ledger.jsonl"),
]
WRIST_BRIDGE = "http://127.0.0.1:8765"
DISPATCH_THRESHOLD = 2.0   # min NORTH score to summon a specialist
AMBIGUITY_MARGIN = 1.0     # best must beat runner-up by this much
TELEMETRY_STALE_S = 600.0  # EAST reads NO SIGNAL past this age

# NORTH edge: domain keyword contract per dispatchable specialist.
DEFAULT_EDGES: Dict[str, Dict[str, Any]] = {
    "jack":    {"label": "HARDWARE & SOLDER", "kw": [
        "hardware", "solder", "pinout", "uart", "gpio", "usb", "battery", "exynos",
        "wire", "voltage", "pcb", "epotek", "cure", "lra", "haptic", "multimeter",
        "header", "jst", "crimp", "watch 6", "wear os", "adb"]},
    "dixie":   {"label": "SPEED & MEMORY", "kw": [
        "speed", "memory", "ram", "cache", "latency", "throughput", "tok/s",
        "optimization", "benchmark", "faster", "bottleneck", "swap", "oom"]},
    "winter":  {"label": "SYSTEMS ARCHITECTURE", "kw": [
        "architecture", "protocol", "invariant", "topology", "lattice",
        "design", "orchestration", "daemon", "pipeline", "module", "boundary"]},
    "neuro":   {"label": "SECURITY & INTRUSION", "kw": [
        "security", "intrusion", "firewall", "opsec", "exploit", "ssh", "keys",
        "harden", "encrypt", "threat", "attack", "secret", "credential"]},
    "chrome":  {"label": "CODE DEFENSE & DIFFS", "kw": [
        "diff", "audit", "patch", "review", "syntax", "refactor", "lint",
        "bug", "regression", "unit test", "static", "linter"]},
    "gentry":  {"label": "RIEMANNIAN TOPOLOGY", "kw": [
        "riemann", "hyperbolic", "poincare", "curvature", "tensor", "manifold",
        "geometry", "geodesic", "mobius", "cleanroom", "thermal", "formula", "physics"]},
    "watson":  {"label": "EMPIRICAL SANITY", "kw": [
        "empirical", "statistics", "sanity", "evidence", "placebo", "clinical",
        "measure", "baseline", "control", "verify", "falsif"]},
}
RESIDENT = "lib"
ORGANS = ("colin",)  # deterministic seats, never dispatched to the LLM


def load_state() -> Dict[str, Any]:
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("seats"), dict):
            return data
    except Exception:
        pass
    return {"seats": {sid: {"weight": 0.75, "dispatched": 0, "kept": 0, "aborted": 0}
                      for sid in DEFAULT_EDGES}}


def save_state(state: Dict[str, Any]) -> None:
    try:
        os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
        tmp = STATE_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=1)
        os.replace(tmp, STATE_PATH)
    except Exception as e:
        print(f"[!] teglon state save failed: {e}")


def latest_somatic() -> Dict[str, Any]:
    """EAST edge read: most recent wrist telemetry from the bridge ledger.
    Honest: returns NO SIGNAL when there is no ledger or nothing fresh."""
    path = next((p for p in LEDGER_CANDIDATES if os.path.exists(p)), None)
    if not path:
        return {"signal": "NO_LEDGER", "hr": None, "rmssd": None, "age_s": None}
    hr = rmssd = None
    ts = None
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                if '"BIOMETRIC_TELEMETRY"' not in line:
                    continue
                try:
                    entry = json.loads(line)
                    d = entry.get("details", {})
                    if d.get("hr") is not None:
                        hr, rmssd, ts = d.get("hr"), d.get("rmssd"), entry.get("timestamp")
                except Exception:
                    continue
    except Exception:
        return {"signal": "NO_LEDGER", "hr": None, "rmssd": None, "age_s": None}
    if ts is None:
        return {"signal": "NO_SIGNAL", "hr": None, "rmssd": None, "age_s": None}
    age = time.time() - float(ts)
    if age > TELEMETRY_STALE_S:
        return {"signal": "STALE", "hr": hr, "rmssd": rmssd, "age_s": round(age)}
    return {"signal": "LIVE", "hr": hr, "rmssd": rmssd, "age_s": round(age)}


def somatic_gate(hr: Optional[int], rmssd: Optional[int]) -> Tuple[bool, str]:
    """The algedonic breaker. True = safe to assemble analytical tiles."""
    if hr is None or rmssd is None:
        return True, "somatic: no actionable telemetry"
    if hr >= 95 and rmssd <= 35:
        return False, f"AUTONOMIC OVERHEAT: HR={hr}bpm RMSSD={rmssd}ms — stand down"
    return True, f"somatic: HR={hr}bpm RMSSD={rmssd}ms — within envelope"


def push_haptic(text: str) -> bool:
    """Rig -> Colin: queue a haptic nudge on the wrist bridge inbox. Honest
    failure: returns False when the bridge is down; never pretends."""
    try:
        req = urllib.request.Request(
            f"{WRIST_BRIDGE}/inbox/push",
            data=json.dumps({"text": text}).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=2.0) as r:
            return r.status == 200
    except Exception:
        return False


def score_query(text: str, state: Dict[str, Any]) -> List[Dict[str, Any]]:
    low = text.lower()
    out = []
    for sid, edge in DEFAULT_EDGES.items():
        hits = []
        for kw in edge["kw"]:
            n = len(re.findall(r"(?<![a-z0-9])" + re.escape(kw) + r"(?![a-z0-9])", low))
            if n:
                hits.append((kw, min(n, 2)))
        raw = sum(c for _, c in hits)
        w = state["seats"].get(sid, {}).get("weight", 0.75)
        out.append({"seat": sid, "label": edge["label"], "raw": raw,
                    "score": round(raw * w, 2), "hits": [k for k, _ in hits]})
    out.sort(key=lambda d: -d["score"])
    return out


def select_seat(text: str) -> Dict[str, Any]:
    """Full dispatch decision: somatic veto -> scoring -> ambiguity check.
    Deterministic, zero tokens. Returns a decision dict for the glass."""
    som = latest_somatic()
    ok, msg = somatic_gate(som["hr"], som["rmssd"])
    if not ok:
        return {"status": "VETO_SOMATIC", "reason": msg, "somatic": som, "seat": None}
    state = load_state()
    ranked = [d for d in score_query(text, state) if d["raw"] > 0]
    if not ranked or ranked[0]["score"] < DISPATCH_THRESHOLD:
        return {"status": "LIBRARIAN", "reason": "no NORTH edge locked — resident holds the deck",
                "somatic": som, "seat": None, "scores": ranked[:3]}
    if len(ranked) > 1 and ranked[0]["score"] - ranked[1]["score"] < AMBIGUITY_MARGIN:
        return {"status": "AMBIGUOUS",
                "reason": f"edges conflict: {ranked[0]['seat']} vs {ranked[1]['seat']} — Librarian arbitrates",
                "somatic": som, "seat": None, "scores": ranked[:3]}
    best = ranked[0]
    st = state["seats"].setdefault(best["seat"], {"weight": 0.75, "dispatched": 0, "kept": 0, "aborted": 0})
    st["dispatched"] += 1
    save_state(state)
    return {"status": "DISPATCH", "seat": best["seat"], "label": best["label"],
            "reason": f"NORTH lock: {', '.join(best['hits'][:4])}", "somatic": som,
            "scores": ranked[:3]}


def record_outcome(seat: str, kept: bool) -> None:
    """Evolutive adaptation: kept answers strengthen the edge, aborts decay it.
    Weight clamps to [0.30, 1.50]."""
    if seat not in DEFAULT_EDGES:
        return
    state = load_state()
    st = state["seats"].setdefault(seat, {"weight": 0.75, "dispatched": 0, "kept": 0, "aborted": 0})
    if kept:
        st["kept"] += 1
        st["weight"] = min(1.50, st["weight"] * 1.10)
    else:
        st["aborted"] += 1
        st["weight"] = max(0.30, st["weight"] * 0.85)
    save_state(state)


# ---------------------------------------------------------------------------
# GLASS RENDERING — the card the operator sees IS the payload the model eats.
# ---------------------------------------------------------------------------

def _bar(w: float, width: int = 10) -> str:
    filled = max(0, min(width, int(round(w / 1.5 * width))))
    return "▓" * filled + "░" * (width - filled)


def render_card(sid: str, state: Optional[Dict[str, Any]] = None) -> str:
    if sid not in DEFAULT_EDGES:
        return f"[!] no edge card for seat '{sid}'"
    state = state or load_state()
    edge = DEFAULT_EDGES[sid]
    st = state["seats"].get(sid, {"weight": 0.75, "dispatched": 0, "kept": 0, "aborted": 0})
    kws = "·".join(edge["kw"][:10])
    lines = [
        f"┌─ SEAT {sid.upper()} · {edge['label']} " + "─" * max(0, 46 - len(sid) - len(edge["label"])),
        f"│ NORTH  {kws} (+{max(0, len(edge['kw']) - 10)} more)",
        f"│ EAST   somatic gate: HR<95 or RMSSD>35 required",
        f"│ SOUTH  specialist prompt ≤ 1.4k tok, one turn only",
        f"│ WEST   POSIX LF · 0755 · static ports",
        f"│ WEIGHT {_bar(st['weight'])} {st['weight']:.2f}   dispatched {st['dispatched']} · kept {st['kept']} · aborted {st['aborted']}",
        "└" + "─" * 58,
    ]
    return "\n".join(lines)


def render_cards() -> str:
    state = load_state()
    blocks = ["**[TEGLON EDGE CARDS // WHAT YOU SEE IS WHAT THE MODEL EATS]**", ""]
    blocks.append(
        "┌─ SEAT 00 · THE LIBRARIAN — RESIDENT ─────────────────\n"
        "│ NORTH  provenance · retrieval · council dispatch\n"
        "│ EAST   somatic gate: HR<95 or RMSSD>35 required\n"
        "│ SOUTH  resident prompt always in context\n"
        "│ WEST   POSIX LF · 0755 · static ports\n"
        "│ STATUS ▓▓▓▓▓▓▓▓▓▓ seated — every query passes Gate 00\n"
        "└" + "─" * 58
    )
    blocks.append("")
    for sid in DEFAULT_EDGES:
        blocks.append(render_card(sid, state))
        blocks.append("")
    som = latest_somatic()
    ok, msg = somatic_gate(som["hr"], som["rmssd"])
    blocks.append(f"• EAST bus: {som['signal']} | {msg}")
    return "\n".join(blocks)


def render_disk() -> str:
    """One-glance map: distance from center = edge strength. Librarian holds
    the origin; organs sit on the inner ring; specialists by weight."""
    state = load_state()
    som = latest_somatic()
    lines = [
        "**[TEGLON DISK // POINCARÉ PROJECTION — CLOSE-IN = STRONG EDGE]**",
        "```",
        "                    COLD HORIZON (archive)",
        "         .  ───────────────────────────────────  .",
        "      " + _ring_layout(state),
        "",
        "        RESIDENT CORE: LIBRARIAN (always seated)",
        "        ORGANS: colin (somatic) · watson-gates (deterministic)",
        f"        EAST bus: {som['signal']}",
        "```",
        "• Weights evolve: kept answers pull a seat inward, aborts push it to the rim.",
    ]
    return "\n".join(lines)


def _ring_layout(state: Dict[str, Any]) -> str:
    seats = [(sid, state["seats"].get(sid, {}).get("weight", 0.75)) for sid in DEFAULT_EDGES]
    seats.sort(key=lambda kv: -kv[1])
    inner = [s for s, w in seats if w >= 1.0]
    mid = [s for s, w in seats if 0.6 <= w < 1.0]
    outer = [s for s, w in seats if w < 0.6]
    rows = []
    if inner:
        rows.append("        INNER RING: " + " · ".join(inner))
    if mid:
        rows.append("        MID RING:   " + " · ".join(mid))
    if outer:
        rows.append("        OUTER RIM:  " + " · ".join(outer))
    return "\n".join(rows) if rows else "        (no seated specialists)"


if __name__ == "__main__":
    print(render_cards())
    print()
    print(render_disk())
    print()
    d = select_seat("My UART pinout reads 3.3V but the solder joint on the USB header looks cold")
    print("dispatch decision:", json.dumps(d, indent=1, default=str))

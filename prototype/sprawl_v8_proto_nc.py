#!/usr/bin/env python3
"""
THE SPRAWL // V8 PROTOTYPE v3 — "NIGHT CITY CUT"
=============================================================================
Manifold-first cockpit, NC skin. Same Poincaré bones (that's machinery,
not decoration); the look moves to Night City: near-black fields,
yellow #fcee0a / cyan #00f0ff / red #ff003c, hard corner brackets,
occasional glitch tears. Green phosphor is gone.

PERF v3 (lags killed):
  * bloom computed AND composited at 1/3 resolution, one upscale — the only
    full-res passes are the crisp-emissive add and the final blit
  * dark field cached as PIL image (full + 1/3) — built once per resize
  * numpy surfarray conversion when numpy is present (near zero-copy)
  * vignette = static Tk overlay, built once per resize (zero per frame)
  * scanlines retired with the CRT look they belonged to

Live data: HR from the wrist ledger (dash = no wrist, never invented),
bridge/adb diodes + battery in the ribbon, honest frame-time gauge.
=============================================================================
"""

import json
import math
import os
import subprocess
import threading
import time
import tkinter as tk
import urllib.request

import pygame
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageTk

# ---------------------------------------------------------------------------
# NC palette
# ---------------------------------------------------------------------------
NC_BG      = "#060608"
NC_YELLOW  = "#fcee0a"
NC_BLUE      = "#3fb6ff"    # cyberpunk blue — the frame (rim, ticks, brackets, sweep)
NC_RED       = "#ff2a6d"    # heart rate base color
NC_PURPLE    = "#b026ff"    # electric purple — the beat
NC_GREEN     = "#00ff9c"    # live-state green — diodes, gauges, the core
NC_GREEN_DIM = "#0f7a52"    # quiet green for corner tags
NC_CYAN      = "#00f0ff"
NC_WHITE     = "#e8f6ff"
NC_DIM       = "#3a3f4a"
NC_PANEL     = "#0a0a10"

NC_BLUE_RGB   = (63, 182, 255)
NC_RED_RGB    = (255, 42, 109)
NC_PURPLE_RGB = (176, 38, 255)
NC_GREEN_RGB  = (0, 255, 156)

# ---------------------------------------------------------------------------
# hyperbolic engine (verified in v7)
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

COUNCIL = [
    ("lib",         "LIB",      (0.28, 0.20),  (255, 210, 60),  "MAIN"),
    ("winter",      "WINTER",   (-0.22, 0.24), (0, 240, 255),   "CANONICAL"),
    ("jack",        "JACK",     (-0.42, -0.26), (255, 140, 30), "CANONICAL"),
    ("chrome",      "CHROME",   (0.44, -0.30), (120, 220, 255), "CANONICAL"),
    ("watson",      "WATSON",   (0.14, -0.56), (252, 238, 10),  "CANONICAL"),
    ("colin",       "COLIN",    (-0.64, 0.16), (60, 255, 140),  "HARDWARE"),
    ("neuro",       "NEURO",    (-0.54, 0.56), (80, 140, 255),  "CANONICAL"),
    ("dixie",       "DIXIE",    (0.68, 0.42),  (0, 255, 190),   "CANONICAL"),
    ("gentry",      "GENTRY",   (0.18, 0.84),  (200, 80, 255),  "CANONICAL"),
    ("antechamber", "CONCLAVE", (-0.24, -0.85), (255, 42, 109), "QUARANTINED"),
]
EDGES = [("core", "lib"), ("core", "chrome"), ("core", "colin"), ("winter", "neuro")]

COLIN_ADB = "192.168.1.185:5555"
LEDGERS = [
    os.path.expanduser("~/sovereign_rig/wrist_link_ledger.jsonl"),
    os.path.expanduser("~/wrist_link_ledger.jsonl"),
    os.path.expanduser("~/sovereign_rig/bin/wrist_link_ledger.jsonl"),
]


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
        with urllib.request.urlopen("http://127.0.0.1:8765/status", timeout=1.0) as r:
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
# neon renderer — NC skin, cheap bloom
# ---------------------------------------------------------------------------

class NeonDisk:
    """Emissive pipeline, Night City cut.
    base      : near-black field + depth grid (cached pygame surface)
    emissive  : boundary, ticks, geodesics, seat glows, HR ring (pygame)
    bloom     : emissive downscaled to 1/3, composited with the cached field
                there, blurred, LUT gain, ONE upscale, crisp emissive added
                full-res (PIL)
    vignette  : static Tk overlay (zero per-frame cost)
    sweep     : radar scan line pings seats as it passes (emissive)"""

    BLOOM_DIV = 3

    def __init__(self, size=640):
        pygame.font.init()
        self.resize(size)

    def resize(self, size):
        self.size = size
        self.base = pygame.Surface((size, size))
        self.emissive = pygame.Surface((size, size))
        self._bg = None
        self._base_img = None       # cached PIL dark field (static)
        self._base_small = None     # cached 1/3-res dark field
        self._lut = [min(255, int(v * 1.7)) for v in range(256)] * 3  # RGB: 768 entries
        try:
            import numpy as _np
            self._np = _np
        except Exception:
            self._np = None

    def _pil_from_surface(self, surf):
        """Surface -> PIL. numpy surfarray path is near zero-cost."""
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

    # -- static near-black field: chassis bezel + depth grid (cached) --
    def _field(self):
        if self._bg is not None and self._bg.get_width() == self.size:
            return self._bg
        s = self.size
        c = s // 2
        r = c - 8
        surf = pygame.Surface((s, s))
        surf.fill((4, 4, 7))
        # chassis bezel: inset screen frame + corner screws (deck look)
        m = 2
        pygame.draw.rect(surf, (44, 48, 58), (m, m, s - 2 * m, s - 2 * m), 3,
                         border_radius=14)
        pygame.draw.rect(surf, (14, 15, 20),
                         (m + 4, m + 4, s - 2 * m - 8, s - 2 * m - 8), 2,
                         border_radius=11)
        for sx, sy in ((14, 14), (s - 14, 14), (14, s - 14), (s - 14, s - 14)):
            pygame.draw.circle(surf, (58, 62, 74), (sx, sy), 4)
            pygame.draw.circle(surf, (22, 24, 30), (sx, sy), 2)
        # depth grid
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

    # (vignette + scanlines are gone from the per-frame pipeline:
    #  scanlines were CRT retro — dead by design; the vignette is a static
    #  Tk overlay built once per resize, costing zero per frame)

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

        # geodesics: cyan, hot when they touch the active chair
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

        # boundary: cyberpunk blue rim + tick marks (the edge of the known world)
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

        # seat glows (dots stay crisp in the Tk overlay)
        for pid, label, u, rgb, status in COUNCIL:
            p = to_scr(u)
            if p is None:
                continue
            rad = 16 if pid == active else 10
            gain = 0.55 + 0.45 * pulse if pid == active else 0.42
            glow = tuple(min(255, int(v * gain)) for v in rgb)
            pygame.draw.circle(em, glow, (int(p[0]), int(p[1])), rad, 3)

        # EAST HR ring: red pulse, electric purple beat traveling the arc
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

        # --- bloom pipeline (cheap): composite at 1/3 res, one upscale ---
        base_img, base_small = self._base_images()
        em_img = self._pil_from_surface(em)
        bs = s // self.BLOOM_DIV
        small = em_img.resize((bs, bs), Image.BILINEAR)
        glow = small.filter(ImageFilter.GaussianBlur(radius=2))
        core_small = ImageChops.add(base_small, small)     # field + crisp em
        core_small = ImageChops.add(core_small, glow.point(self._lut))
        frame = core_small.resize((s, s), Image.BILINEAR)
        frame = ImageChops.add(frame, em_img)              # crisp emissive on top

        # radar sweep: slow scan line with a fading trail; seats ping via
        # the Tk overlay when the beam crosses them
        sweep_ang = (t * 0.5) % (2 * math.pi)
        for k in range(10):
            a = sweep_ang - k * 0.055
            fade = max(0.04, 0.5 - k * 0.05)
            col = tuple(int(v * fade) for v in NC_BLUE_RGB)
            x2 = c + r * math.cos(a)
            y2 = c - r * math.sin(a)
            pygame.draw.line(em, col, (c, c), (x2, y2), 2 if k == 0 else 1)

        return frame


class Bridge(tk.Tk):
    FRAME_MS = 40  # ~25 fps target

    def __init__(self):
        super().__init__()
        self.title("THE SPRAWL // NIGHT CITY CUT — v8/nc")
        self.configure(bg=NC_BG)
        self.geometry("1280x820")
        self.council_active = "lib"
        self.t0 = time.time()
        self._ft = []          # frame-time ring for the honest gauge

        ribbon = tk.Frame(self, bg=NC_BG, height=28)
        ribbon.pack(fill=tk.X, padx=10, pady=(8, 2))
        self.diode_core = tk.Label(ribbon, text="◉ CORE 8080", bg=NC_BG,
                                   fg=NC_GREEN, font=("Consolas", 9, "bold"))
        self.diode_core.pack(side=tk.LEFT, padx=(2, 10))
        self.diode_bridge = tk.Label(ribbon, text="◌ BRIDGE", bg=NC_BG,
                                     fg=NC_DIM, font=("Consolas", 9, "bold"))
        self.diode_bridge.pack(side=tk.LEFT, padx=10)
        self.diode_colin = tk.Label(ribbon, text="◌ COLIN", bg=NC_BG,
                                    fg=NC_DIM, font=("Consolas", 9, "bold"))
        self.diode_colin.pack(side=tk.LEFT, padx=10)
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

        # council triage rail — status rows, click = summon (image 4)
        rail = tk.Frame(body, bg=NC_BG, width=148)
        rail.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 6))
        rail.pack_propagate(False)
        tk.Label(rail, text="COUNCIL", bg=NC_BG, fg=NC_YELLOW,
                 font=("Consolas", 9, "bold")).pack(anchor="w", pady=(0, 4))
        self.rail_rows = {}
        for pid, label, _u, rgb, status in COUNCIL:
            row = tk.Frame(rail, bg="#0a0a10", cursor="hand2")
            row.pack(fill=tk.X, pady=1, ipady=2, padx=1)
            col = "#%02x%02x%02x" % rgb
            inside = tk.Frame(row, bg="#0a0a10")
            inside.pack(fill=tk.X, padx=6, pady=1)
            dot = tk.Label(inside, text="●", bg="#0a0a10", fg=col,
                           font=("Consolas", 8))
            dot.pack(side=tk.LEFT)
            name = tk.Label(inside, text=label, bg="#0a0a10", fg="#c8d6e5",
                            font=("Consolas", 9, "bold"))
            name.pack(side=tk.LEFT, padx=(4, 0))
            stat = tk.Label(row, text=status, bg="#0a0a10",
                            fg="#565b66" if status != "QUARANTINED" else NC_RED,
                            font=("Consolas", 7))
            stat.pack(anchor="w", padx=18)
            for w in (row, inside, dot, name, stat):
                w.bind("<Button-1>", lambda _e, p=pid: self._summon(p))
            self.rail_rows[pid] = (row, name, stat)

        self.disk = tk.Canvas(body, bg=NC_BG, highlightthickness=0, width=680, height=680)
        self.disk.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.disk.bind("<ButtonPress-1>", self._press)
        self.disk.bind("<B1-Motion>", self._motion)
        self.disk.bind("<ButtonRelease-1>", self._release)
        self.disk.bind("<Configure>", self._on_resize)
        self._photo = None

        right = tk.Frame(body, bg=NC_BG, width=430)
        right.pack(side=tk.RIGHT, fill=tk.Y, padx=(8, 0))
        right.pack_propagate(False)
        tk.Frame(right, bg="#0a2a3d", height=1).pack(fill=tk.X, pady=(0, 6))
        tk.Label(right, text="TRANSCRIPT", bg=NC_BG, fg=NC_YELLOW,
                 font=("Consolas", 9, "bold")).pack(anchor="w", pady=(2, 4))
        self.chat = tk.Text(right, bg=NC_PANEL, fg=NC_WHITE, wrap=tk.WORD,
                            relief=tk.FLAT, insertbackground=NC_YELLOW,
                            font=("Consolas", 10), padx=10, pady=8, state=tk.DISABLED)
        self.chat.pack(fill=tk.BOTH, expand=True)
        for tag, col in (("author", NC_DIM), ("sculptor", NC_YELLOW),
                         ("watson", NC_CYAN), ("colin", "#3cff8c"),
                         ("dim", "#565b66"), ("system", NC_RED)):
            self.chat.tag_configure(tag, foreground=col)

        bottom = tk.Frame(self, bg=NC_BG)
        bottom.pack(fill=tk.X, padx=10, pady=(2, 10))
        prompt = tk.Label(bottom, text=">_", bg=NC_BG, fg=NC_YELLOW,
                          font=("Consolas", 13, "bold"))
        prompt.pack(side=tk.LEFT, padx=(0, 6))
        self.cmd = tk.Entry(bottom, bg=NC_PANEL, fg=NC_WHITE, relief=tk.FLAT,
                            insertbackground=NC_YELLOW, font=("Consolas", 12),
                            highlightthickness=1, highlightbackground="#8a7410",
                            highlightcolor=NC_YELLOW)
        self.cmd.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=7)
        self.cmd.bind("<Return>", self._transmit)
        tk.Button(bottom, text="TRANSMIT ↵", command=self._transmit,
                  bg="#3d3606", fg=NC_YELLOW, relief=tk.RAISED,
                  bd=2, activebackground="#6b5e0a", activeforeground="#fff766",
                  font=("Consolas", 11, "bold"), padx=16, pady=2
                  ).pack(side=tk.RIGHT, padx=(8, 0))

        self.view = ((1.0, 0.0), (0.0, 0.0))
        self.hit = {}
        self._grab = None
        self._moved = False
        self._start = (0, 0)
        self._hr = (None, None)
        self._mock_transcript()
        self._rail_highlight()

        self.renderer = None
        self.after(120, self._frame)
        self._tick_status()
        self._tick_hr()

    # ---------- transcript ----------
    def say(self, who, text, color="watson"):
        self.chat.config(state=tk.NORMAL)
        stamp = time.strftime("%H:%M")
        self.chat.insert(tk.END, f"{who} · {stamp}\n", (color,))
        self.chat.insert(tk.END, f"{text}\n\n", "dim" if color == "author" else color)
        self.chat.see(tk.END)
        self.chat.config(state=tk.DISABLED)

    def _mock_transcript(self):
        self.say("SCULPTOR", "colin, report", "sculptor")
        self.say("COLIN", "On the puck. No pulse off-wrist — you get a dash, "
                          "not a number I don't have.", "colin")
        self.say("WATSON", "NC cut online. Bloom at 1/3 res, cached finish mask. "
                           "Frame gauge is honest — watch the ribbon.", "watson")
        self.say("SYSTEM", "Click a seat to summon. Drag the manifold. /help.", "system")

    # ---------- render loop ----------
    def _on_resize(self, _e):
        w = max(320, min(self.disk.winfo_width(), self.disk.winfo_height()) - 20)
        if self.renderer is None or self.renderer.size != w:
            self.renderer = NeonDisk(w)
            self._vig = self._build_vignette(w)

    def _build_vignette(self, size):
        """Static dark-edge overlay, built once per resize. Zero per-frame cost."""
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
            if getattr(self, "_vig", None) is not None:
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
        """Crisp Tk layer over the bloom: brackets, seats, labels, HR."""
        c = self.disk
        cx, cy = ox + size / 2, oy + size / 2
        r = size / 2 - 8
        self.hit.clear()
        pulse = 0.5 + 0.5 * math.sin((time.time() - self.t0) * 2 * math.pi / 1.7)

        # NC corner brackets around the manifold (frame = cyberpunk blue)
        m, L = 4, 26
        for (bx, by, dx, dy) in ((ox + m, oy + m, 1, 1),
                                 (ox + size - m, oy + m, -1, 1),
                                 (ox + m, oy + size - m, 1, -1),
                                 (ox + size - m, oy + size - m, -1, -1)):
            c.create_line(bx, by, bx + dx * L, by, fill=NC_BLUE, width=2)
            c.create_line(bx, by, bx, by + dy * L, fill=NC_BLUE, width=2)
        c.create_text(ox + m + 6, oy + m + 16, anchor="w",
                      text="MANIFOLD://POINCARE", fill=NC_GREEN_DIM,
                      font=("Consolas", 8))
        c.create_text(ox + size - m - 6, oy + size - m - 16, anchor="e",
                      text="SECTOR GRID LIVE", fill=NC_GREEN_DIM,
                      font=("Consolas", 8))

        core = _pc_apply(self.view, (0.0, 0.0))
        core = (cx + core[0] * r, cy + core[1] * r)
        c.create_oval(core[0] - 5 - pulse * 2, core[1] - 5 - pulse * 2,
                      core[0] + 5 + pulse * 2, core[1] + 5 + pulse * 2,
                      fill=NC_GREEN, outline=NC_WHITE)
        self.hit["core"] = core

        # radar sweep angle — must match the emissive-line sweep
        sweep_ang = ((time.time() - self.t0) * 0.5) % (2 * math.pi)

        for pid, label, u, rgb, status in COUNCIL:
            z = _pc_apply(self.view, u)
            if _pc_abs2(z) > 0.995:
                continue
            sx, sy = cx + z[0] * r, cy + z[1] * r
            active = pid == self.council_active
            quar = status == "QUARANTINED"
            col = "#%02x%02x%02x" % rgb
            # ping: halo flash when the beam crosses the seat's bearing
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
        self.council_active = pid
        name = next(lb for p, lb, _, _, _ in COUNCIL if p == pid)
        self.view = _pc_translation(u)
        self._rail_highlight()
        self.say("SYSTEM", f"{name} holds the active chair.", "system")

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
    def _transmit(self, event=None):
        raw = self.cmd.get().strip()
        if not raw:
            return
        self.cmd.delete(0, tk.END)
        self.say("SCULPTOR", raw, "sculptor")
        low = raw.lower()
        if low in ("/help", "help"):
            self.say("WATSON", "Working: /status · /summon <seat> · /clear. "
                               "/kick and /msg live in the running v7 cockpit.", "watson")
        elif low == "/status":
            hr, age = self._hr
            batt = watch_battery()
            hr_s = f"{hr:.0f} bpm ({age:.0f}s old)" if hr is not None and age is not None and age < 600 \
                else "no pulse (off-wrist)"
            self.say("WATSON", f"bridge {'HOT' if bridge_status() else 'COLD'} · "
                               f"battery {batt if batt is not None else '—'}% · "
                               f"pulse {hr_s} · chair {self.council_active} · "
                               f"{self.frame_ms_avg():.1f} ms/frame", "watson")
        elif low.startswith("/summon"):
            pid = low.split()[1] if len(low.split()) > 1 else ""
            match = next((p for p, lb, _, _, _ in COUNCIL if p == pid or lb.lower() == pid), None)
            if match:
                self._summon(match)
            else:
                self.say("WATSON", "Seats: " + ", ".join(p for p, _, _, _, _ in COUNCIL), "watson")
        elif low == "/clear":
            self.chat.config(state=tk.NORMAL)
            self.chat.delete("1.0", tk.END)
            self.chat.config(state=tk.DISABLED)
        else:
            self.say("WATSON", "(prototype — organs still in v7. /help.)", "dim")


if __name__ == "__main__":
    Bridge().mainloop()

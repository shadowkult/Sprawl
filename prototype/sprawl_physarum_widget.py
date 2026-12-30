#!/usr/bin/env python3
"""sprawl_physarum_widget.py — standalone lightweight monitor: draws the Sprawl
link graph with Physarum-style tubes (width = receipt traffic from the
delegate ledger). Not part of the cockpit; run it separately.

Usage: python3 prototype/sprawl_physarum_widget.py
Reads:  prototype/sprawl_delegate/ledger.jsonl (events + counts)
Draws:  ring of nodes, tube width proportional to event weight, decay over time.
"""
import json, math, os, pathlib, time, tkinter as tk

LEDGER = pathlib.Path(__file__).resolve().parent / "sprawl_delegate" / "ledger.jsonl"
NODES = ["core", "lib", "watson", "jack", "winter", "chrome", "colin", "neuro", "dixie", "gentry", "conclave"]
EDGES = [("core", "lib"), ("core", "chrome"), ("core", "colin"), ("winter", "neuro"),
         ("lib", "watson"), ("lib", "jack")]

def load_weights():
    w = {n: 0.0 for n in NODES}
    e = {}
    if not LEDGER.exists():
        return w, e
    for line in LEDGER.read_text(errors="replace").splitlines():
        try:
            d = json.loads(line)
        except Exception:
            continue
        ev = d.get("event", "?")
        w["core"] += 1
        det = str(d.get("detail", ""))
        for n in NODES:
            if n in det:
                w[n] += 1
        key = tuple(sorted(["core", ev.split(":")[0] if ":" in ev else ev]))
        e[key] = e.get(key, 0) + 1
    return w, e

class Widget(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("SPRAWL // physarum monitor")
        self.geometry("520x520")
        self.configure(bg="#0b0d12")
        self.cv = tk.Canvas(self, bg="#0b0d12", highlightthickness=0)
        self.lbl_foot = tk.Label(self, bg="#0b0d12", fg="#565b66", font=("Consolas", 9),
                                 text="receipts seen: 0")
        self.lbl_foot.pack(side=tk.BOTTOM, fill=tk.X)
        self.cv.pack(fill=tk.BOTH, expand=True)
        self.after(1000, self.tick)

    def tick(self):
        w, e = load_weights()
        self.cv.delete("all")
        cx, cy, r = 260, 260, 190
        pos = {}
        for i, n in enumerate(NODES):
            a = -math.pi / 2 + 2 * math.pi * i / len(NODES)
            pos[n] = (cx + r * math.cos(a), cy + r * math.sin(a))
        # Physarum-lite: tube width = 1 + 4 * normalized weight, decaying toward 1
        for a, b in EDGES:
            if a in pos and b in pos:
                wt = 1 + min(6, (w.get(a, 0) + w.get(b, 0)) / 5)
                self.cv.create_line(*pos[a], *pos[b], fill="#1d3a2a", width=wt,
                                   capstyle=tk.ROUND)
        for n, (x, y) in pos.items():
            rad = 4 + min(10, w.get(n, 0) / 2)
            col = "#ffd93c" if n == "core" else ("#ff2d6f" if n == "conclave" else "#37e0a0")
            self.cv.create_oval(x - rad, y - rad, x + rad, y + rad, fill=col, outline="#0b0d12")
            self.cv.create_text(x, y - rad - 10, text=n.upper(), fill="#9aa3b2",
                                font=("Consolas", 8))
        total = sum(w.values())
        self.lbl_foot.config(text=f"receipts seen: {int(total)}  ·  tubes thicken with traffic, thin when quiet")
        self.after(1000, self.tick)

if __name__ == "__main__":
    Widget().mainloop()

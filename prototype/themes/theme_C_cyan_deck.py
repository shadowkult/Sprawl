#!/usr/bin/env python3
"""Theme example 'C — cyan deck, beveled' — run and screenshot to compare cockpit looks."""
import tkinter as tk
BG, PANEL, FG, ACC, DIM = ("#04080c", "#0a141c", "#59d6ff", "#59d6ff", "#1d3a4a")

class Mock(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("theme 'C")
        self.geometry("760x480")
        self.configure(bg=BG)
        top = tk.Frame(self, bg=BG); top.pack(fill=tk.X, padx=8, pady=6)
        for t in ("CORE 127.0.0.1:11435", "BRIDGE", "COLIN", "15:58"):
            tk.Label(top, text=t, bg=BG, fg=ACC, font=("Consolas", 9, "bold")).pack(side=tk.LEFT, padx=8)
        body = tk.Frame(self, bg=BG); body.pack(fill=tk.BOTH, expand=True, padx=8)
        left = tk.Frame(body, bg=PANEL, width=420); left.pack(side=tk.LEFT, fill=tk.BOTH)
        left.pack_propagate(False)
        tk.Label(left, text="TRANSCRIPT", bg=PANEL, fg=ACC, font=("Consolas", 9, "bold")).pack(anchor="w", padx=8, pady=4)
        tk.Text(left, bg=PANEL, fg=FG, font=("Consolas", 10), height=14).pack(fill=tk.BOTH, expand=True, padx=8)
        ent = tk.Text(left, bg=PANEL, fg=FG, height=2, font=("Consolas", 11)); ent.pack(fill=tk.X, padx=8, pady=6)
        right = tk.Frame(body, bg=BG, width=280); right.pack(side=tk.RIGHT, fill=tk.Y)
        right.pack_propagate(False)
        cv = tk.Canvas(right, bg=BG, width=240, height=240); cv.pack(pady=4)
        cv.create_oval(20, 20, 220, 220, outline=ACC)
        import math
        for i in range(9):
            a = -math.pi/2 + 2*math.pi*i/9
            cv.create_oval(120+90*math.cos(a)-4, 120+90*math.sin(a)-4, 120+90*math.cos(a)+4, 120+90*math.sin(a)+4, fill=ACC)
        tk.Canvas(right, bg=PANEL, height=24).pack(fill=tk.X, pady=4)
        tk.Label(right, text="COUNCIL", bg=BG, fg=ACC, font=("Consolas", 8, "bold")).pack(anchor="w")
        for n in ("LIBRARIAN", "WINTERMUTE", "JACK", "WATSON", "COLIN"):
            tk.Label(right, text="● " + n, bg=BG, fg=FG, font=("Consolas", 8)).pack(anchor="w", padx=8)
        bot = tk.Frame(self, bg=BG); bot.pack(fill=tk.X, padx=8, pady=6)
        for t in ("ROLODEX", "LIBRARIAN", "WATSON", "JACK", "TRANSMIT", "COPY"):
            tk.Button(bot, text=t, bg=PANEL, fg=ACC, relief=tk.RAISED, bd=2, font=("Consolas", 9, "bold"), padx=10).pack(side=tk.LEFT, padx=4)
                for w in bot.winfo_children(): w.config(relief=tk.RIDGE, bd=3)

Mock().mainloop()

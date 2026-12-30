#!/usr/bin/env python3
"""Theme example 'D — neon-green HUD panel grid' — run and screenshot."""
import tkinter as tk, math
BG, PANEL, FG, ACC = ("#000000", "#031007", "#39ff6a", "#39ff6a")

class Mock(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("theme 'D")
        self.geometry("820x500")
        self.configure(bg=BG)
        top = tk.Frame(self, bg=BG); top.pack(fill=tk.X, padx=8, pady=6)
        for t in ("CORE 127.0.0.1:11435", "BRIDGE", "COLIN", "16:02"):
            tk.Label(top, text=t, bg=BG, fg=ACC, font=("Consolas", 9, "bold")).pack(side=tk.LEFT, padx=8)
                grid = tk.Frame(self, bg=BG); grid.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)
        for r in range(2):
            for c in range(3):
                p = tk.Frame(grid, bg=PANEL, bd=1, relief=tk.SOLID)
                p.grid(row=r, column=c, sticky="nsew", padx=3, pady=3)
                tk.Label(p, text=["LOG","RETICLE","MAP","WAVE","SCHEMATIC","STATUS"][r*3+c],
                         bg=PANEL, fg=ACC, font=("Consolas", 8, "bold")).pack(anchor="nw")
                if r*3+c == 1:
                    cv = tk.Canvas(p, bg=PANEL, width=120, height=80, highlightthickness=0)
                    cv.pack(); cv.create_oval(30,10,90,70,outline=ACC); cv.create_line(60,0,60,80,fill=ACC); cv.create_line(0,40,120,40,fill=ACC)
                elif r*3+c == 2:
                    cv = tk.Canvas(p, bg=PANEL, width=120, height=80, highlightthickness=0)
                    cv.pack(); cv.create_oval(10,30,110,50,outline=ACC)
                elif r*3+c == 3:
                    cv = tk.Canvas(p, bg=PANEL, width=120, height=80, highlightthickness=0)
                    cv.pack()
                    import math as m
                    cv.create_line(*[x for i in range(0,120,4) for x in (i, 40+20*m.sin(i/8))], fill=ACC)
                else:
                    for i in range(4):
                        tk.Label(p, text="line %d .......... ok" % i, bg=PANEL, fg=FG, font=("Consolas", 8)).pack(anchor="w")
        grid.grid_rowconfigure(0, weight=1); grid.grid_rowconfigure(1, weight=1)
        for c in range(3): grid.grid_columnconfigure(c, weight=1)
        bot = tk.Frame(self, bg=BG); bot.pack(fill=tk.X, padx=8, pady=6)
        for t in ("ROLODEX","LIBRARIAN","WATSON","JACK","TRANSMIT","COPY"):
            tk.Button(bot, text=t, bg=PANEL, fg=ACC, relief=tk.RAISED, bd=2, font=("Consolas",9,"bold"), padx=10).pack(side=tk.LEFT, padx=4)

Mock().mainloop()

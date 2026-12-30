#!/usr/bin/env python3
"""Theme example 'E — pink glow deck' — run and screenshot."""
import tkinter as tk, math
BG, PANEL, FG, ACC = ("#0c0408", "#1c0a14", "#ffd7e0", "#ff2d6f")

class Mock(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("theme 'E")
        self.geometry("820x500")
        self.configure(bg=BG)
        top = tk.Frame(self, bg=BG); top.pack(fill=tk.X, padx=8, pady=6)
        for t in ("CORE 127.0.0.1:11435", "BRIDGE", "COLIN", "16:02"):
            tk.Label(top, text=t, bg=BG, fg=ACC, font=("Consolas", 9, "bold")).pack(side=tk.LEFT, padx=8)
                body = tk.Frame(self, bg=BG); body.pack(fill=tk.BOTH, expand=True, padx=8)
        left = tk.Frame(body, bg=PANEL, width=460); left.pack(side=tk.LEFT, fill=tk.BOTH); left.pack_propagate(False)
        tk.Label(left, text="TRANSCRIPT", bg=PANEL, fg=ACC, font=("Consolas",9,"bold")).pack(anchor="w", padx=8, pady=4)
        tk.Text(left, bg=PANEL, fg=FG, font=("Consolas",10), height=14).pack(fill=tk.BOTH, expand=True, padx=8)
        tk.Text(left, bg=PANEL, fg=FG, height=2, font=("Consolas",11)).pack(fill=tk.X, padx=8, pady=6)
        right = tk.Frame(body, bg=BG, width=300); right.pack(side=tk.RIGHT, fill=tk.Y); right.pack_propagate(False)
        cv = tk.Canvas(right, bg=BG, width=260, height=260, highlightthickness=0); cv.pack(pady=4)
        cv.create_oval(20,20,240,240, outline=ACC, width=2)
        for i in range(9):
            a = -math.pi/2 + 2*math.pi*i/9
            cv.create_oval(130+95*math.cos(a)-4, 130+95*math.sin(a)-4, 130+95*math.cos(a)+4, 130+95*math.sin(a)+4, fill=ACC)
        cv.create_text(130, 130, text="CORE", fill=ACC, font=("Consolas",9,"bold"))
        for n in ("LIBRARIAN","WINTERMUTE","JACK","WATSON","COLIN"):
            tk.Label(right, text="● "+n, bg=BG, fg=FG, font=("Consolas",8)).pack(anchor="w", padx=8)
        bot = tk.Frame(self, bg=BG); bot.pack(fill=tk.X, padx=8, pady=6)
        for t in ("ROLODEX","LIBRARIAN","WATSON","JACK","TRANSMIT","COPY"):
            tk.Button(bot, text=t, bg=PANEL, fg=ACC, relief=tk.RIDGE, bd=3, font=("Consolas",9,"bold"), padx=10).pack(side=tk.LEFT, padx=4)

Mock().mainloop()

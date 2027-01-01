#!/usr/bin/env python3
"""sprawl_twin_chat.py — headless text-only twin seat.

Usage: python3 sprawl_twin_chat.py --name ben [--core http://127.0.0.1:11435/v1/chat/completions] [--card persona-ben.md]

Plain stdin/stdout: type a line, get the chair's reply. Every exchange is
receipted to ~/.sprawl/twin-ledger.jsonl (sha-chained). No GUI, so the
cockpit stays free and the same widget runs on Victus and Omen.
"""
import argparse, json, hashlib, os, time, urllib.request

CARDS = {
    "ben": "You are BEN, the direct twin seat. Terse, technical, answers first, asks second. The operator is the Sculptor — never address them by your own name.",
    "freddie": "You are FREDDIE, the reflective twin seat. Thoughtful, questions assumptions, proposes alternatives. The operator is the Sculptor — never address them by your own name.",
}

def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()

def receipt(ledger, prev, event, detail):
    r = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "event": event,
         "detail": detail, "prev": prev, "sha": ""}
    r["sha"] = sha(json.dumps(r, sort_keys=True))
    with open(ledger, "a") as f:
        f.write(json.dumps(r) + "\n")
    return r["sha"]

def ask(core, name, card, history):
    body = {"model": "local", "messages": [{"role": "system", "content": card}] + history,
            "temperature": 0.7, "max_tokens": 512}
    req = urllib.request.Request(core, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["choices"][0]["message"]["content"]

HEDGES = ("maybe", "perhaps", "might", "i think", "sort of", "kind of", "arguably")

def drift_report(ledger):
    import re
    per = {}
    with open(ledger) as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            if r["event"] != "exchange":
                continue
            d = per.setdefault(r["detail"]["name"], {"n": 0, "chars": 0, "questions": 0, "hedges": 0})
            out = r["detail"]["out"]
            d["n"] += 1
            d["chars"] += len(out)
            d["questions"] += out.count("?")
            d["hedges"] += sum(out.lower().count(h) for h in HEDGES)
    print("== twin drift report ==")
    for name, d in per.items():
        if not d["n"]:
            continue
        avg = d["chars"] / d["n"]
        q = d["questions"] / d["n"]
        h = d["hedges"] / d["n"]
        score = round(100 * (h + 0.5 * q) / (avg / 100 + 1), 1)
        print(f"{name:8s} n={d['n']:3d} avg_chars={avg:6.0f} q/exch={q:.2f} hedge/exch={h:.2f} drift_score={score}")

def gui_main(a, card, ledger, prev):
    import tkinter as tk
    root = tk.Tk()
    root.title(f"twin:{a.name}")
    root.geometry("480x520")
    root.configure(bg="#0b0d12")
    txt = tk.Text(root, bg="#14161c", fg="#d8dee9", wrap=tk.WORD, font=("Consolas", 10))
    txt.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
    txt.config(state=tk.DISABLED)
    row = tk.Frame(root, bg="#0b0d12")
    row.pack(fill=tk.X, padx=6, pady=(0, 6))
    ent = tk.Entry(row, bg="#14161c", fg="#d8dee9", insertbackground="#ffd24a",
                   font=("Consolas", 11))
    ent.pack(side=tk.LEFT, fill=tk.X, expand=True)
    tk.Button(row, text="SEND", command=lambda: send(None), bg="#3d3606", fg="#ffd24a",
              font=("Consolas", 10, "bold")).pack(side=tk.RIGHT, padx=(6, 0))
    root.after(100, ent.focus_force)
    history = []

    def send(_e=None):
        nonlocal prev
        line = ent.get().strip()
        if not line:
            return
        ent.delete(0, tk.END)
        history.append({"role": "user", "content": line})
        txt.config(state=tk.NORMAL)
        txt.insert(tk.END, f"{a.name}> {line}\n", "dim")
        txt.config(state=tk.DISABLED)
        try:
            reply = ask(a.core, a.name, card, history)
        except Exception as e:
            reply = f"[core error: {e}]"
        history.append({"role": "assistant", "content": reply})
        txt.config(state=tk.NORMAL)
        txt.insert(tk.END, reply + "\n\n")
        txt.see(tk.END)
        txt.config(state=tk.DISABLED)
        prev = receipt(ledger, prev, "exchange", {"name": a.name, "in": line[:200], "out": reply[:200]})
        ent.focus_force()  # keep Enter working; focus never leaves the entry

    ent.bind("<Return>", send)
    root.mainloop()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="ben", choices=sorted(CARDS))
    ap.add_argument("--core", default=os.environ.get("SPRAWL_CORE_URL", "http://127.0.0.1:11435/v1/chat/completions"))
    ap.add_argument("--card", default=None)
    ap.add_argument("--report", action="store_true", help="print drift report from the ledger and exit")
    ap.add_argument("--gui", action="store_true", help="small text dialogue window instead of stdin")
    a = ap.parse_args()
    ledger = os.path.expanduser("~/.sprawl/twin-ledger.jsonl")
    if a.report:
        drift_report(ledger)
        return
    card = open(a.card).read() if a.card else CARDS[a.name]
    ledger = os.path.expanduser("~/.sprawl/twin-ledger.jsonl")
    os.makedirs(os.path.dirname(ledger), exist_ok=True)
    prev = ""
    if os.path.exists(ledger):
        with open(ledger) as f:
            lines = [l for l in f if l.strip()]
        if lines:
            prev = json.loads(lines[-1])["sha"]
    prev = receipt(ledger, prev, "session_open", {"name": a.name, "core": a.core, "gui": a.gui})
    if a.gui:
        gui_main(a, card, ledger, prev)
        return
    print(f"[twin:{a.name}] core={a.core} ledger={ledger} — Ctrl-D to quit")
    history = []
    while True:
        try:
            line = input(f"{a.name}> ")
        except EOFError:
            break
        if not line.strip():
            continue
        history.append({"role": "user", "content": line})
        try:
            reply = ask(a.core, a.name, card, history)
        except Exception as e:
            reply = f"[core error: {e}]"
        history.append({"role": "assistant", "content": reply})
        print(reply)
        prev = receipt(ledger, prev, "exchange", {"name": a.name, "in": line[:200], "out": reply[:200]})
    receipt(ledger, prev, "session_close", {"name": a.name})

if __name__ == "__main__":
    main()

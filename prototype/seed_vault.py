#!/usr/bin/env python3
"""seed_vault.py — write one vault note per council chair from the personas codex.
Read-only on the codex; writes only into the vault notes dir. Idempotent (overwrites
its own persona-*.md files). Prints a receipt line per card."""
import os, re, sys, time, pathlib, json

def _find_codex():
    cands = [os.environ.get("SPRAWL_CODEX", ""),
             os.path.expanduser("~/sovereign_rig/config/sprawl_council_personas.md"),
             os.path.expanduser("~/sovereign-rig/config/sprawl_council_personas.md"),
             os.path.expanduser("~/rig/config/sprawl_council_personas.md"),
             os.path.expanduser("~/Projects/sovereign-rig/config/sprawl_council_personas.md")]
    for c in cands:
        if c and os.path.exists(c):
            return c
    return None

PERSONAS_MD = _find_codex() or os.path.expanduser("~/sovereign_rig/config/sprawl_council_personas.md")
def _find_vault():
    cands = [os.environ.get("SPRAWL_VAULT", ""),
             os.path.expanduser("~/sovereign_rig/vault/notes"),
             os.path.expanduser("~/rig/sovereign-rig/vault/notes")]
    for c in cands:
        if c and os.path.isdir(c):
            return c
    return None

VAULT = pathlib.Path(_find_vault() or os.path.expanduser("~/sovereign_rig/vault/notes"))
LEDGER = pathlib.Path(__file__).resolve().parent / "sprawl_delegate" / "ledger.jsonl"

SEAT_TOKENS = [("JACK","jack"),("DIXIE","dixie"),("WINTERMUTE","winter"),("LIBRARIAN","lib"),
               ("NEUROMANCER","neuro"),("CHROME","chrome"),("GENTRY","gentry"),("WATSON","watson"),
               ("COLIN","colin"),("ANTECHAMBER","antechamber"),("CONCLAVE","antechamber")]

def main():
    md = pathlib.Path(PERSONAS_MD)
    if not md.exists():
        print("FAIL: codex not found; searched SPRAWL_CODEX + candidate paths;")
        print("locate it with: find /home/shadowkult -name sprawl_council_personas.md 2>/dev/null")
        print("then run with: SPRAWL_CODEX=/path/to/sprawl_council_personas.md python3 prototype/seed_vault.py")
        return 1
    text = md.read_text(encoding="utf-8", errors="replace")
    if not VAULT.is_dir():
        print("FAIL: vault dir not found; set SPRAWL_VAULT=/path/to/vault/notes"); return 1
    print("vault dir:", VAULT)
    written = []
    for sec in re.split(r"(?m)^##\s+", text)[1:]:
        sec_clean = sec.strip()
        first = sec_clean.split("\n")[0].upper()
        for token, pid in SEAT_TOKENS:
            if token in first:
                card = (f"# persona card: {pid}\n# seeded from codex {PERSONAS_MD} at {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}\n\n"
                        + sec_clean + "\n")
                p = VAULT / f"persona-{pid}.md"
                p.write_text(card, encoding="utf-8")
                written.append((pid, p.name, len(card)))
                break
    for pid, name, n in written:
        print("PASS: vault note %s (%d bytes) for chair %s" % (name, n, pid))
    try:
        with LEDGER.open("a") as f:
            f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                 "event": "seed_vault", "cards": len(written)}) + "\n")
    except Exception:
        pass
    if not written:
        print("no persona sections matched in codex"); return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())

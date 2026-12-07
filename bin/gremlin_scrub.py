#!/usr/bin/env python3
"""
THE SPRAWL RIG // GREMLIN SCRUBBER // ROOT-LEVEL CHANNEL-A ARMOR (Note 141)
===========================================================================
Canonical clipboard/text sanitizer for DreddVictus. The cockpit embeds a copy
of these rules; this module is the source of truth for the rest of the rig.

Doors:
  stdin pipe   : echo 'x &y' | gremlin_scrub.py
  --clip       : sanitize the desktop clipboard IN PLACE
  --file PATH  : sanitize a file in place (reports changes)
  --test       : run the self-test against the field gremlin sample
"""

import sys
import re

GREMLIN_TRANSLATION = {
    "\u201c": '"', "\u201d": '"',   # smart double quotes
    "\u2018": "'", "\u2019": "'",   # smart single quotes
    "\u2013": "-",                   # en dash
    "\u2014": "--",                  # em dash
    "\u2026": "...",                 # horizontal ellipsis
    "\u00a0": " ",                   # no-break space
    "\u200b": "",                    # zero-width space
    "\ufeff": "",                    # BOM / zero-width no-break space
    "\u2192": "->",                  # rightwards arrow (code-path killer)
}

def scrub_gremlins(text: str):
    """Deterministic clipboard gremlin purge. Returns (clean_text, changes)."""
    import html as _html
    changes = []
    cleaned = text

    if "&" in cleaned:
        entity_hits = len(re.findall(r"&[a-zA-Z]+;|&#\d+;|&#x[0-9a-fA-F]+;", cleaned))
        if entity_hits > 0:
            unescaped = _html.unescape(cleaned)
            for _ in range(3):
                step = _html.unescape(unescaped)
                if step == unescaped:
                    break
                unescaped = step
            cleaned = unescaped
            changes.append(f"HTML entities decoded ({entity_hits} artifacts)")

    translated = "".join(GREMLIN_TRANSLATION.get(ch, ch) for ch in cleaned)
    if translated != cleaned:
        changes.append("smart punctuation / invisible characters normalized")
        cleaned = translated

    if "\r" in cleaned:
        cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
        changes.append("CRLF line endings normalized to LF")

    return cleaned, changes


def _tk_clipboard():
    """Hidden tkinter root as the WSLg clipboard backend (no extra packages)."""
    import tkinter as tk
    r = tk.Tk()
    r.withdraw()
    return r


def clip_mode():
    try:
        r = _tk_clipboard()
        raw = r.clipboard_get()
    except Exception as e:
        print(f"[!] Clipboard unreadable: {e}", file=sys.stderr)
        return 1
    cleaned, changes = scrub_gremlins(raw)
    if not changes:
        print("[OK] Clipboard already canonical. Zero gremlins.")
        r.destroy()
        return 0
    r.clipboard_clear()
    r.clipboard_append(cleaned)
    r.update()  # force the clipboard manager to take ownership before exit
    r.destroy()
    print("[GREMLIN INTERDICTION]")
    for c in changes:
        print(f"  - {c}")
    print(f"  Clipboard: {len(raw):,} -> {len(cleaned):,} chars. Paste away.")
    return 0


def file_mode(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        raw = f.read()
    cleaned, changes = scrub_gremlins(raw)
    if not changes:
        print(f"[OK] {path}: already canonical.")
        return 0
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(cleaned)
    print(f"[GREMLIN INTERDICTION] {path}")
    for c in changes:
        print(f"  - {c}")
    return 0


def test_mode():
    sample = 'cd /tmp && git init \u201cSOTA\u201d \u2014force\u2026\r\n'
    cleaned, changes = scrub_gremlins(sample)
    expected = 'cd /tmp && git init "SOTA" --force...\n'
    if cleaned == expected and changes:
        print("[OK] Self-test PASS.")
        print(f"     {sample!r} -> {cleaned!r}")
        return 0
    print(f"[!!] Self-test FAIL: {cleaned!r}")
    return 1


def main():
    args = sys.argv[1:]
    if not args:
        sys.stdout.write(scrub_gremlins(sys.stdin.read())[0])
        return 0
    if args[0] == "--clip":
        return clip_mode()
    if args[0] == "--file" and len(args) > 1:
        return file_mode(args[1])
    if args[0] == "--test":
        return test_mode()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())

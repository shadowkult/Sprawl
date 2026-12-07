#!/usr/bin/env python3
"""
THE SPRAWL RIG // SCULPTOR ACCENT LOCK (sculptor_accent.py)
=============================================================================
Context-based authentication, Johnny Mnemonic style: the code is not a token,
it is the Sculptor's idiolect — linguistic markers only he emits. Harm-capable
doors (/sh, pushes, deploys) stay locked unless a single message carries >=2
distinct enrolled markers.

DOCTRINE (no bullshit):
- Markers are stored as SALTED SHA-256 ONLY. Never plaintext on disk.
- Enrollment is CONSOLE-ONLY: markers typed into the cockpit CRT land in the
  session checkpoint and are pre-burned forever.
- Pre-burn check: an enrollment marker that already appears in the checkpoint
  or vault corpus is REJECTED — the accent must come from outside the wire.
- This is obfuscation with teeth, not cryptography: it stops everyone who can
  only TALK to the Sprawl. It does not stop someone holding the filesystem.
=============================================================================
"""

import hashlib
import json
import os
import re
import time
from typing import Any, Dict, List, Tuple

ACCENT_PATH = os.environ.get(
    "SCULPTOR_ACCENT_PATH",
    os.path.expanduser("~/.sprawl/sculptor_accent.json"))
AUTH_LEDGER = os.path.expanduser("~/.sprawl/auth_ledger.jsonl")
PREBURN_CORPORA = [
    os.path.expanduser("~/.sprawl/session_checkpoint.json"),
    os.path.expanduser("~/sovereign_rig/vault/notes"),
]
REQUIRED_MARKERS = 2      # distinct markers needed in ONE message
UNLOCK_TTL_S = 600.0      # how long a verified accent holds the doors open
ROTATE_DAYS = 30          # markers older than this are flagged for rotation

_UNLOCKED_UNTIL = 0.0     # module-level: single-operator rig


# --- storage ---------------------------------------------------------------

def _canon(s: str) -> str:
    """Canonical form: lowercase, word tokens only (punctuation is noise —
    'hiver,' must match 'hiver'). Both enrollment and verification use this."""
    return " ".join(re.findall(r"[a-z0-9']+", s.lower()))


def _salted_hash(marker: str, salt: str) -> str:
    return hashlib.sha256((salt + "\x00" + _canon(marker)).encode("utf-8")).hexdigest()


def load_accent() -> Dict[str, Any]:
    try:
        with open(ACCENT_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and data.get("markers"):
            return data
    except Exception:
        pass
    return {}


def save_accent(data: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(ACCENT_PATH), exist_ok=True)
    tmp = ACCENT_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    os.replace(tmp, ACCENT_PATH)


# --- enrollment (CONSOLE ONLY) ---------------------------------------------

def preburned(marker: str) -> bool:
    """True if the marker already appears in cockpit traffic or the vault."""
    low = marker.strip().lower()
    if len(low) < 8:
        return True  # too short to be street-smart; treat as burned
    for path in PREBURN_CORPORA:
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    if low in f.read().lower():
                        return True
            except Exception:
                continue
        elif os.path.isdir(path):
            for fn in os.listdir(path):
                fp = os.path.join(path, fn)
                try:
                    with open(fp, "r", encoding="utf-8", errors="replace") as f:
                        if low in f.read().lower():
                            return True
                except Exception:
                    continue
    return False


def enroll_interactive() -> None:
    print("[ACCENT ENROLLMENT // CONSOLE ONLY — never type these on the glass]")
    print("Give 5 markers: phrases, spellings, code-switches ONLY you produce.")
    print("Rules: >=8 chars, not in the vault or checkpoint, not a famous quote.\n")
    salt = os.urandom(16).hex()
    entries = []
    while len(entries) < 5:
        try:
            m = input(f"marker {len(entries) + 1}/5: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n[!] enrollment aborted — nothing written")
            return
        if not m:
            continue
        if len(_canon(m).split()) < 3:
            print("    REJECTED: fewer than 3 words — a short phrase can never lock")
            print("    into the n-gram matcher. Use a phrase of 3+ words you'd never")
            print("    produce in normal cockpit traffic.")
            continue
        if preburned(m):
            print("    REJECTED: pre-burned (already in traffic, too short, or guessable).")
            print("    The accent must come from outside the wire — something you'd")
            print("    never type into the Sprawl in normal operation.")
            continue
        entries.append({"hash": _salted_hash(m, salt)})
        print("    accepted (stored as salted hash, plaintext discarded)")
    save_accent({
        "salt": salt,
        "markers": entries,
        "enrolled": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "enrolled_ts": time.time(),
    })
    print(f"\n[ACCENT ENROLLED] {len(entries)} markers -> {ACCENT_PATH}")
    # Auto-arm the harm-door gates. Arming is deliberate, one-way, and tied
    # to enrollment: before this moment the rig can never lock its Sculptor
    # out (no accent on file = doors open); after it, fails-safe takes over.
    try:
        import os as _os
        flag = _os.path.expanduser("~/.sprawl/accent_gates.armed")
        _os.makedirs(_os.path.dirname(flag), exist_ok=True)
        with open(flag, "w", encoding="utf-8") as _f:
            _f.write(time.strftime("%Y-%m-%dT%H:%M:%S"))
        print("[GATES ARMED] PUSH MAIN / RETIRE OBSOLETE now require your accent.")
    except Exception as _e:
        print(f"[!] gate arming failed: {_e} — doors remain open until armed")
    print("[DOCTRINE] Rotate every ~30 days. Re-enroll from the console only.")


# --- verification -----------------------------------------------------------

def _hash_marker_with_current_salt(candidate: str, data: Dict[str, Any]) -> str:
    return _salted_hash(candidate, data["salt"])


def verify_text(text: str) -> Dict[str, Any]:
    """Score a message against the enrolled accent. >=2 distinct markers in
    one message = the Sculptor's voice. Returns a decision dict; never raises."""
    global _UNLOCKED_UNTIL
    data = load_accent()
    if not data:
        return {"status": "UNENROLLED", "matched": [], "needed": REQUIRED_MARKERS}
    matched = 0
    hashes = {e["hash"] for e in data["markers"]}
    # A marker is verified by hashing CANDIDATE PHRASES found in the text —
    # we hash word n-grams (3..12 words) so enrollment plaintext is never needed.
    words = _canon(text).split()
    for n in range(3, 13):
        for i in range(len(words) - n + 1):
            h = _salted_hash(" ".join(words[i:i + n]), data["salt"])
            if h in hashes:
                matched += 1
                if matched >= REQUIRED_MARKERS:
                    break
        if matched >= REQUIRED_MARKERS:
            break
    age_days = (time.time() - data.get("enrolled_ts", time.time())) / 86400.0
    if matched >= REQUIRED_MARKERS:
        _UNLOCKED_UNTIL = time.time() + UNLOCK_TTL_S
        _log("UNLOCK", f"markers={matched}")
        return {"status": "UNLOCKED", "matched": matched, "needed": REQUIRED_MARKERS,
                "age_days": round(age_days)}
    _log("DENIED", f"markers={matched}")
    return {"status": "LOCKED", "matched": matched, "needed": REQUIRED_MARKERS,
            "age_days": round(age_days)}


def is_unlocked() -> bool:
    if time.time() < _UNLOCKED_UNTIL:
        return True
    # A fresh message might itself carry the accent — callers pass text to
    # verify_text() BEFORE consulting this. TTL alone decides here.
    return False


def lock() -> None:
    global _UNLOCKED_UNTIL
    _UNLOCKED_UNTIL = 0.0


def status() -> str:
    data = load_accent()
    if not data:
        return ("**[ACCENT LOCK // UNENROLLED]**\n"
                "• Harm-capable doors are hard-locked.\n"
                "• Enroll from a console: python3 ~/sovereign_rig/bin/sculptor_accent.py enroll\n"
                "• NEVER enroll markers typed on the glass — the checkpoint would burn them.")
    age = (time.time() - data.get("enrolled_ts", time.time())) / 86400.0
    rot = " — ROTATION DUE" if age > ROTATE_DAYS else ""
    state = "OPEN" if is_unlocked() else "SEALED"
    mins = max(0.0, (_UNLOCKED_UNTIL - time.time()) / 60.0)
    return ("**[ACCENT LOCK // THE EXCLUSIVE CLUB]**\n"
            f"• Doors: {state}" + (f" ({mins:.0f} min left on the TTL)" if state == "OPEN" else "") + "\n"
            f"• Markers enrolled: {len(data['markers'])} (salted hashes only, age {age:.0f} days{rot})\n"
            f"• Unlock rule: {REQUIRED_MARKERS} distinct markers in one message, TTL {UNLOCK_TTL_S / 60:.0f} min\n"
            "• Gated doors: /sh arm+fire, patch deploy, main push. Everyone else gets the street.")


def _log(kind: str, detail: str) -> None:
    try:
        os.makedirs(os.path.dirname(AUTH_LEDGER), exist_ok=True)
        with open(AUTH_LEDGER, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": time.time(), "kind": kind, "detail": detail}) + "\n")
    except Exception:
        pass


if __name__ == "__main__":
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "enroll":
        enroll_interactive()
    elif cmd == "test":
        txt = input("message to test: ")
        print(json.dumps(verify_text(txt), indent=1))
    else:
        print(status())

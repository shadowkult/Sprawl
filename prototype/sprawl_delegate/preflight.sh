#!/usr/bin/env bash
# preflight.sh — hard gate before any model serve. Exits non-zero on ANY failure.
# Usage: ./preflight.sh <gguf-path> <expected-sha256>
set -euo pipefail
F="$1"; WANT="${2:-}"
[ -s "$F" ] || { echo "FAIL: $F missing or empty"; exit 1; }
# structural gate: only files fetched+verified by fetch_model.sh carry the .ok stamp
[ -f "$F.ok" ] || { echo "FAIL: $F has no .ok stamp — was not fetched via fetch_model.sh (or hash changed since)"; exit 1; }
SZ=$(stat -c%s "$F")
[ "$SZ" -gt 1000000000 ] || { echo "FAIL: $F is ${SZ}B (<1GB), truncated"; exit 1; }
MAGIC=$(head -c4 "$F")
[ "$MAGIC" = "GGUF" ] || { echo "FAIL: $F magic is '$MAGIC', not GGUF"; exit 1; }
GOT=$(sha256sum "$F" | cut -d' ' -f1)
STAMP=$(cat "$F.ok")
[ "$GOT" = "$STAMP" ] || { echo "FAIL: file changed since fetch (hash $GOT != stamp $STAMP) — re-fetch"; exit 1; }
if [ -n "$WANT" ]; then
  [ "$GOT" = "$WANT" ] || { echo "FAIL: sha256 mismatch: got $GOT want $WANT"; exit 1; }
fi
echo "PASS: $F (${SZ}B, sha256 ${GOT:0:12}...)"

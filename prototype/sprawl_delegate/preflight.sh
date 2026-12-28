#!/usr/bin/env bash
# preflight.sh — hard gate before any model serve. Exits non-zero on ANY failure.
# Usage: ./preflight.sh <gguf-path> <expected-sha256>
set -euo pipefail
F="$1"; WANT="${2:-}"
[ -s "$F" ] || { echo "FAIL: $F missing or empty"; exit 1; }
SZ=$(stat -c%s "$F")
[ "$SZ" -gt 1000000000 ] || { echo "FAIL: $F is ${SZ}B (<1GB), truncated"; exit 1; }
MAGIC=$(head -c4 "$F")
[ "$MAGIC" = "GGUF" ] || { echo "FAIL: $F magic is '$MAGIC', not GGUF"; exit 1; }
GOT=$(sha256sum "$F" | cut -d' ' -f1)
if [ -n "$WANT" ]; then
  [ "$GOT" = "$WANT" ] || { echo "FAIL: sha256 mismatch: got $GOT want $WANT"; exit 1; }
fi
echo "PASS: $F (${SZ}B, sha256 ${GOT:0:12}...)"

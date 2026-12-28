#!/usr/bin/env bash
# fetch_model.sh <url> <final-path> <expected-sha256>
# Downloads to <final-path>.part with resume, verifies GGUF magic + size + sha256,
# and ONLY then renames to the final name and writes <final-path>.ok stamp.
# preflight.sh refuses to serve any file without the .ok stamp.
set -euo pipefail
URL="$1"; OUT="$2"; WANT="$3"
PART="$OUT.part"
curl -L --retry 5 --retry-all-errors -C - -o "$PART" "$URL"
MAGIC=$(head -c4 "$PART")
[ "$MAGIC" = "GGUF" ] || { echo "FAIL: $PART magic '$MAGIC' != GGUF"; exit 1; }
SZ=$(stat -c%s "$PART")
[ "$SZ" -gt 1000000000 ] || { echo "FAIL: $PART ${SZ}B truncated"; exit 1; }
GOT=$(sha256sum "$PART" | cut -d' ' -f1)
[ "$GOT" = "$WANT" ] || { echo "FAIL: sha256 $GOT != $WANT"; exit 1; }
mv "$PART" "$OUT"
echo "$GOT" > "$OUT.ok"
echo "PASS: $OUT (${SZ}B, sha256 $GOT)"

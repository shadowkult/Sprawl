#!/usr/bin/env bash
# sprawl-up.sh — one-button node B bring-up: preflight gate -> start 9B core -> wait for header -> launch cockpit.
# Idempotent: if the core already answers on :11435, skips serving and just launches the cockpit.
set -euo pipefail
SPRAWL=/home/shadowkult/Sprawl
MODEL=/home/shadowkult/models/qwen3.5-9b-q4_k_m.gguf
SHA=03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8
URL=http://127.0.0.1:11435

if curl -s -m 2 "$URL/v1/models" >/dev/null 2>&1; then
  echo "core already up on :11435"
else
  bash "$SPRAWL/prototype/sprawl_delegate/preflight.sh" "$MODEL" "$SHA"   # hard stop on bad artifact
  echo "starting 9B core on :11435 (log: /tmp/sprawl-core.log)"
  nohup llama-server -m "$MODEL" --host 127.0.0.1 --port 11435 -c 4096 -ngl 99 -t 6 --reasoning off >/tmp/sprawl-core.log 2>&1 &
  for i in $(seq 1 60); do curl -s -m 2 "$URL/v1/models" >/dev/null 2>&1 && break; sleep 1; done
  curl -s -m 2 "$URL/v1/models" | jq -r '.data[0].id' || { echo "core failed to come up; see /tmp/sprawl-core.log"; exit 1; }
fi
if pgrep -f "sprawl_v9_test.py" >/dev/null; then echo "cockpit already running — not starting another"; exit 0; fi
echo "launching cockpit"
exec env SPRAWL_CORE_URL=$URL/v1/chat/completions SPRAWL_LOC=Omen SPRAWL_MAIN=lib \
  python3 "$SPRAWL/prototype/sprawl_v9_test.py"

exit 0  # launcher exits cleanly after nohup-ing the cockpit (avoids KDE crashed warning)

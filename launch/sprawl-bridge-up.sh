#!/usr/bin/env bash
set -euo pipefail
BRIDGE_BIN=/home/shadowkult/rig/sovereign-rig/bin/wrist_link.py
if [ ! -f "$BRIDGE_BIN" ]; then echo "FAIL: bridge entrypoint not found at $BRIDGE_BIN"; exit 1; fi
if curl -s -m 2 "${SPRAWL_BRIDGE_URL:-http://127.0.0.1:8765}/status" >/dev/null 2>&1; then echo "bridge already up"; exit 0; fi
nohup python3 "$BRIDGE_BIN" >/tmp/sprawl-bridge.log 2>&1 &
sleep 2
curl -s -m 2 "${SPRAWL_BRIDGE_URL:-http://127.0.0.1:8765}/status" >/dev/null && echo "bridge up" || { echo "bridge failed; see /tmp/sprawl-bridge.log"; exit 1; }

#!/usr/bin/env bash
# sprawl-down.sh — stop the 9B core on :11435 (cockpit keeps running; core tab goes dark).
pkill -f "llama-server .*11435" && echo "core stopped" || echo "no core running on :11435"
pkill -f "sprawl_v9_test.py" && echo "cockpit closed" || echo "no cockpit running"

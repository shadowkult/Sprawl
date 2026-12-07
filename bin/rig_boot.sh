#!/bin/bash
# THE SPRAWL RIG // FULL IGNITION (rig_boot.sh)
# Boots the five organs in dependency order, each with a real health check.
# Idempotent: safe to re-run; running organs are left alone.
set -u
RIG=$HOME/sovereign_rig
ok() { echo "  [HOT] $1"; }
cold() { echo "  [COLD] $1 — see log"; }

echo "=== SPRAWL RIG IGNITION $(date '+%H:%M:%S') ==="

# 1. Llama Core (8080)
if ! curl -s -m 2 http://127.0.0.1:8080/health | grep -q '"ok"'; then
  pkill -f llama-server 2>/dev/null; sleep 1
  nohup "$RIG/bin/llama-server" -m "$RIG/models/qwen2.5-3b-instruct-q4_k_m.gguf" \
    -c 8192 --port 8080 --threads 4 --host 127.0.0.1 > /tmp/llama_core.log 2>&1 &
  for i in $(seq 1 30); do sleep 2; curl -s -m 2 http://127.0.0.1:8080/health | grep -q '"ok"' && break; done
fi
curl -s -m 2 http://127.0.0.1:8080/health | grep -q '"ok"' && ok "Llama Core :8080 (8k ctx)" || cold "Llama Core"

# 2. Wrist Bridge (8765) — the somatic bus Colin polls
if ! ss -tln 2>/dev/null | grep -q ':8765'; then
  pkill -f wrist_link.py 2>/dev/null; sleep 1
  (cd "$RIG/bin" && nohup python3 wrist_link.py --port 8765 > /tmp/wrist_link.log 2>&1 &)
  sleep 3
fi
ss -tln 2>/dev/null | grep -q ':8765' && ok "Wrist Bridge :8765" || cold "Wrist Bridge"

# 3. Colin Somatic Relay — interoception proxy (fuel timer, overheat, flags)
if ! pgrep -f colin_somatic.py > /dev/null; then
  nohup python3 "$RIG/bin/colin_somatic.py" > /tmp/colin_somatic.log 2>&1 &
  sleep 2
fi
pgrep -f colin_somatic.py > /dev/null && ok "Somatic Relay" || cold "Somatic Relay"

# 4. Cockpit (sentinel-watched)
if ! pgrep -f sprawl_v7.py > /dev/null; then
  DISPLAY=${DISPLAY:-:0} nohup python3 "$RIG/sprawl_v7.py" > /tmp/v7_cockpit.log 2>&1 &
  sleep 4
fi
pgrep -f sprawl_v7.py > /dev/null && ok "Cockpit v7" || cold "Cockpit"

# 5. Sentinel — death becomes an interruption, not an erasure
if ! pgrep -f sprawl_sentinel.py > /dev/null; then
  nohup python3 "$RIG/bin/sprawl_sentinel.py" "$RIG/sprawl_v7.py" > /tmp/sentinel.log 2>&1 &
  sleep 2
fi
pgrep -f sprawl_sentinel.py > /dev/null && ok "Sentinel" || cold "Sentinel"

echo "=== ROSTER ==="
pgrep -af "llama-server|wrist_link|colin_somatic|sprawl_v7|sprawl_sentinel" | grep -v grep | grep -v rig_boot || echo "(empty)"

# portproxy drift check (added by inbox cycle): after a rig reboot the WSL
# eth0 IP can change, silently severing the watch -> bridge route.
python3 - "$HOME" <<'PYEOF'
import subprocess, glob, re
target = "192.168.1.71"  # Windows LAN IP the watch dials
wsl_ip = None
out = subprocess.run(["ip", "-4", "addr", "show", "eth0"], capture_output=True, text=True).stdout
mtch = re.search(r"inet (\d+(\.\d+){3})", out)
if mtch:
    wsl_ip = mtch.group(1)
if wsl_ip and wsl_ip != "192.168.250.139":
    print(f"[!] WSL IP MOVED: {wsl_ip} (was 192.168.250.139)")
    print("[!] The Windows portproxy points at the OLD IP — watch -> bridge route is SEVERED.")
    print("[!] Fix on Windows: powershell -File C:\\sprawlstaging\\update_portproxy.ps1")
else:
    print("[ok] portproxy target still valid" if wsl_ip else "[?] could not read WSL IP")
PYEOF

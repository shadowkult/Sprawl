# Sprawl cockpit launcher
Copy `sprawl-cockpit.desktop` to the Omen desktop:
  cp /home/shadowkult/Sprawl/launch/sprawl-cockpit.desktop /home/shadowkult/Desktop/
  chmod +x /home/shadowkult/Desktop/sprawl-cockpit.desktop
Double-click (or right-click > Allow Launching) to start the v9 cockpit.
Manual launch: python3 /home/shadowkult/Sprawl/prototype/sprawl_v9_test.py
Requires: python3 + tkinter + X11/Wayland session on node B.

## UP/DOWN buttons (node B)
  cp /home/shadowkult/Sprawl/launch/sprawl-up.desktop /home/shadowkult/Sprawl/launch/sprawl-down.desktop /home/shadowkult/Desktop/
  chmod +x /home/shadowkult/Desktop/sprawl-*.desktop
- Double-click **Sprawl UP**: preflight-gated 9B serve on :11435 + cockpit launch (idempotent).
- Double-click **Sprawl DOWN**: stops the core only.

## Bridge UP/DOWN buttons (node B)
  cp launch/sprawl-bridge-up.desktop launch/sprawl-bridge-down.desktop to Desktop.
Cockpit uses SPRAWL_BRIDGE_URL (default http://127.0.0.1:8765) for COLIN LINK / BRIDGE TEST / /msg.

# THE SPRAWL RIG // CODE MIRROR

Sovereign native desktop cockpit (zero browser, zero web ports) for
DreddVictus (WSL2 Ubuntu) + Colin (Galaxy Watch 6 somatic node).

**Scope of this mirror: CODE ONLY.** The vault (personal notes), models,
session state, ledgers, and credentials live only on the rig. The cloud
never sees the meat.

## Layout
- `cockpit/sprawl_v7.py` — the cockpit (Tk, no HTML). All 7 rungs + live-fire fixes.
- `cockpit/teglon_dispatch.py` — edge-based persona router (Librarian resident,
  <=1 specialist summoned, evolutive NORTH edges, algedonic somatic gate).
- `cockpit/colin_somatic.py` — interoception proxy daemon (fuel timer, overheat, flags).
- `cockpit/sculptor_accent.py` — context-based auth: idiolect markers, salted
  hashes only, >=2 markers per message unlocks harm-capable doors (10 min TTL).
- `bin/rig_boot.sh` — full ignition, idempotent, health-checked (core, bridge,
  relay, cockpit, sentinel).
- `bin/wrist_link.py` — two-way wrist bridge :8765 (/status /telemetry /msg /inbox).
- `bin/sprawl_sentinel.py` — cockpit watchdog (death is an interruption, not an erasure).
- `bin/verify_*.py` — gate batteries: AST, rungs, phage. ALL PASS or no deploy.

## Doctrine
- The rig does not trust the voice; it trusts the receipts.
- No deliverable counts as shipped without filesystem receipts.
- Privacy scrub (Brunner Phage) on all outbound payloads; CRT shows raw.
- Measurement before refusal; the rig never guesses and never lies.

## Deploy targets
- Rig: `~/sovereign_rig/` via `rig_boot.sh`.
- Watch: github.com/shadowkult/colin-watchface (CI-built APK, sideloaded via ADB :5555).

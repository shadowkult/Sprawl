# BOARD_SYNC — GitHub Projects board mirror of the RIGSTATE queue

Board: https://github.com/users/shadowkult/projects/1
Rule: the RIGSTATE.md queue (§5) is the source of truth; this file mirrors it
as ready-to-run `gh` commands so the board and the rig never drift. Update
BOTH at every milestone (same discipline as RIGSTATE §0).

## One-time setup (user action, ~2 min)

1. I install the `gh` binary into `~/.local/bin` (no sudo needed).
2. You create a fine-grained PAT: github.com → Settings → Developer settings →
   Fine-grained tokens → only "Projects" repository+account permission, write.
   NEVER paste the token into chat. Then run yourself, once:
   `gh auth login` (choose HTTPS, paste token) — or put it in `~/.config/gh/hosts.yml`.
3. Say "sync board" — I run the commands below, mark current statuses, and from
   then on every milestone updates the board in the same commit as RIGSTATE.

## Items (as of 2026-12-08)

### DONE
- [MERGE] FINAL GATES PASSED 19:15 — ast_check v9 (1,721) + rig_map (459),
  stream, phage, ports 3-6, rig map, final smoke (/status path headless).
  Deployed staging==rig (77,841 bytes). MERGE CLOSED — first launch of the
  merged build = the Sculptor's full rig test, then accent enrollment arms
  the gates.
- [MERGE] v9 port 1 — streaming LlamaCore + sycophancy phage (Rung 4).
  Verified: ast_check OK, unit 4/4, live SSE stream vs core passed.
- [MERGE] v9 port 2 — Brunner phage scrub_text + format_audit_report +
  /phage self-test + outbound scrub on /msg and LLM payloads.
  Verified: ast_check OK (1,259 lines), tests 8/8 (6 rule families on bait).
- [MERGE] v9 port 3 — bin_ast_health ported + wired (/ast, /status segment).
  SCOPE DECISION: EmbeddedCodeSpitter RETIRED for v9 (stale v3 payload, dead
  manifest, autonomous push vs operator-blessing doctrine).
  Verified: ast_check OK (1,328 lines), test_port3 4/4 (rig bin 80/80 clean),
  stream + phage regressions pass, staging==rig.
- [MERGE] v9 port 4 — SCULPTOR ACCENT LOCK (accent_gate, import wiring,
  /accent command). SCOPE DECISION: /msg (wrist push) is v9's one off-device
  door and is what the gate guards when armed; gates arm only at enrollment
  (unarmed = doors open, fail-safe).
  Verified: ast_check OK (1,428 lines), test_port4 (5 statuses, armed/
  unarmed doctrine, live module load), all regressions pass, staging==rig.
- [MERGE] v9 port 5 — PERSONA DRIFT RADAR (baseline + persona_drift_report
  + PersonaDriftWatch + /drift + /drift accept + WINTERMUTE/NEUROMANCER
  voices). v9 adaptation: live state = fresh codex read. v7 INHERITANCE FIX:
  watch event _stop → _halt (shadowed Thread._stop, broke join; caught by
  gate). Rig baseline captured: 10 seats, 0%.
  Verified: ast_check OK (1,606 lines), test_port5 (full math + watch
  doctrine), all regressions pass, staging==rig.
- [MERGE] v9 port 6 — VAULT SCAN + GROUND TRUTH (scan_vault_notes +
  get_ground_truth_block + GIBSONIAN_INVARIANT; fortified system prompt in
  _speak_to_active; /vault [query] on the glass). load_lattice_truth
  skipped (orphan — Poincaré disk not in v9). FTS5 later.
  Verified: ast_check OK (1,716 lines), test_port6 (scan math, counts-
  never-payloads, absence reporting, AST wiring check), all regressions
  pass, staging==rig. Merge organs complete.

### TODO — merge track (order matters)
- [RIG] Enrollment DEFERRED by Sculptor (19:40): "soul trap" waits until
  personas fixed + eval battery passes. ROOT CAUSE of live-fire failures:
  codex-scripted (Colin's section contains the literal 108-bpm example and
  the haptic-acknowledgment script; codex self-contradicts 3 ways). The
  [CANON] distillate is the fix; battery proves it; THEN enroll.
- [RIG] OPEN DECISION — operator-correction channel: when the Sculptor's
  self-report contradicts the record (live fire: body said 71, seat said
  fabricated 108), seats cannot accept the correction (vault-locked).
  Candidate: /correct <text> → appends vault/notes/sculptor_corrections.md
  → enters RAG through the existing door. Awaiting Sculptor's call.
- [RIG] LIVE-FIRE FIXES DEPLOYED 19:28 — biometrics in GROUND TRUTH (HR
  with sample age + battery), invariant clause 6 ACTION BOUNDARY (no
  hands; doors only), drift-watch first cycle syncs silently (boot
  artifact dead), disk rationale corrected. Relaunch picks them up.
- [MERGE] DECIDED — Teglon dispatch documented v7-only (router class =
  v7's dual-router bleed history; eval battery judges before it enters
  the merged build). Logged in v9 header docstring + RIGSTATE queue 2.
- [RIG] rig_map.py SHIPPED (bin/) — self-census: AST census of bin, live
  arborescence, dual-mode ask (offline facts / online core synthesis),
  vault scan, ledger tail. stdlib-only, works when everything else is dead.

### TODO — think track (post-merge)
- [CANON] CODEX DISTILLATE (Sculptor, 2026-12-08): regenerate the council
  personas as a distillate of actual exchanges (Vibe sessions, other
  agents, iterations) — "canonical truth, allowed to change as we
  exchange." ZERO CODE NEEDED: the codex is data; v9 reads
  config/sprawl_council_personas.md at load. Process: gather sources
  (RIGSTATE changelog, EXOCORTEX.md, this session; other agents'
  transcripts must be provided by Sculptor) → distill with per-trait
  provenance (unverifiable traits marked LEGEND, not canon — the other
  model's sessions contain hallucinations; no laundering) → Sculptor
  blesses the draft (I draft, Sculptor signs) → dated backup of old codex
  → install → relaunch → drift spike → /drift accept re-baselines the
  radar on the NEW canon. Loop: amendments after notable sessions;
  eval-battery golden prompts update at each re-baseline. Parser contract
  to preserve: seat-map headers + Universal Governance Invariants block.
  DISTILLATE DESIGN RULES (root cause 19:40): (1) NO literal example
  utterances with concrete numbers — templates with placeholders or
  described behavior only (a 3B imitates the example verbatim; Colin's
  "108 bpm" was codex-scripted); (2) ONE canon — collapse codex
  invariants + GIBSONIAN clauses into a single non-self-contradicting
  rulebook (Colin rule 3 vs invariant 9; invariant 6 vs 4 are live
  contradictions); (3) doors must match the RUNNING cockpit — drop
  v28-era Web-Deck features (deploy buttons, patch: blocks); (4) audit
  ALL 10 sections for script-injection, not just Colin's.
- [THINK] Sculptor THOUGHT-MAP (offered 2026-12-08, pre-first-launch): map
  how the Sculptor jumps between threads, to gauge state and find more
  efficient thinking patterns. Source material = recorded surfaces ONLY
  (cockpit transcript inputs + timestamps, command rhythms, seat switches,
  /msg topics, session logs). HONEST LIMIT: it maps the recorded surface,
  not the mind — silence is unrecorded thinking, and the map biases toward
  what the rig sees. Candidate renderer: the Teglon-like visual (loose
  math is fine — a thought-weave is not geometry). Post-v9, after the
  eval battery.
  BODILY DIMENSION (Sculptor, 2026-12-08): gaps can be external
  interruption / drink / pondering / ADHD brainfart — the rig sees the gap
  + somatic state (HR, ledger freshness) but ONLY the Sculptor can label
  the cause. Pattern = rig proposes correlation from surface, Sculptor
  tags cause in one word, library builds from Sculptor labels, never
  guessed. Goal: recognize patterns visually AND bodily, and learn.
- [THINK] eval battery: golden prompts per seat; banned-phrase asserts from
  negative_constraints; latency SLO; this is the judge for all later changes
- [THINK] Teglon-like VISUAL (Sculptor, 2026-12-08): a working council-map
  visual that does NOT strictly adhere to the usual mathematical exactitude
  (SU(1,1)/geodesic rigor) — "close enough is good enough" for this
  purpose. Post-v9, not in the merged build. Trial-run note: Sculptor is
  calibrating agent syntax-reading; forks get asked, flow gets kept.
- [THINK] /ask → FTS5 on wrist bridge (watch query → BM25 → formatted reply)
- [THINK] cognitive-consistency logging: routing outcomes, drift reports,
  HR-stddev proxy (public Wear API gives HR samples, not IBIs — no real RMSSD)

### TODO — rig track
- [RIG] bridge auth: localhost bind + token, or Tailscale; kill 0.0.0.0 portproxy
- [RIG] supervisor: systemd user units / watchdog for llama + bridge + cockpit
- [RIG] accent enrollment (user runs: `python3 ~/sovereign_rig/bin/sculptor_accent.py enroll`)
- [RIG] [EXIT] macro to top of MACROS list (one-line, on request)
- [RIG] battery: adaptive polling if cortex drain matters

### TODO — docs/topic track
- [DOC] regenerate synthesis audit from live tree (v9-truthful) before external eyes
- [TOPIC] obfuscation-with-teeth (deferred twice — after merge)

## Sync commands (once gh is authed; project number 1, owner shadowkult)

gh project item-add 1 --owner shadowkult --title "[MERGE] port 2: phage scrub + /phage" --body "scrub_text + format_audit_report + /phage from v7 lines 285-339; wire OUTBOUND_PAYLOAD scrub in send path"
gh project item-add 1 --owner shadowkult --title "[MERGE] port 3: EmbeddedCodeSpitter + bin_ast_health" --body "v7 lines 346-450 + 1021-1037"
gh project item-add 1 --owner shadowkult --title "[MERGE] port 4: accent gates" --body "v7 lines 1553-1600; fail-safe: no lock module = LOCKED"
gh project item-add 1 --owner shadowkult --title "[MERGE] port 5: drift radar" --body "v7 lines 1194-1265 + 1371-1401"
gh project item-add 1 --owner shadowkult --title "[MERGE] port 6: vault scan" --body "v7 lines 935-1020; FTS5 upgrade tracked separately"
gh project item-add 1 --owner shadowkult --title "[MERGE] final gates + bless + push" --body "ast_check + test_stream_port + /status smoke; user blessing; commit to Sprawl mirror"
gh project item-add 1 --owner shadowkult --title "[THINK] eval battery" --body "golden prompts per seat; negative_constraints as machine-readable asserts; latency SLO"
gh project item-add 1 --owner shadowkult --title "[THINK] /ask -> FTS5" --body "wrist bridge /ask: BM25 over notes, formatted reply, <5ms, zero VRAM"
gh project item-add 1 --owner shadowkult --title "[THINK] cognitive-consistency logging" --body "routing outcomes + drift + HR-stddev proxy to ledger; KCL-inspired: consistency over intensity"
gh project item-add 1 --owner shadowkult --title "[RIG] bridge auth" --body "localhost bind + token or Tailscale; remove 0.0.0.0 portproxy exposure"
gh project item-add 1 --owner shadowkult --title "[RIG] supervisor" --body "systemd user units / watchdog; closes relaunch-retry fragility"
gh project item-add 1 --owner shadowkult --title "[RIG] accent enrollment (user)" --body "python3 ~/sovereign_rig/bin/sculptor_accent.py enroll"
gh project item-add 1 --owner shadowkult --title "[DOC] regenerate synthesis audit" --body "from live tree, v9-truthful, before external review"
gh project item-add 1 --owner shadowkult --title "[TOPIC] obfuscation-with-teeth" --body "deferred twice; scheduled after merge"

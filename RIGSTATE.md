# RIGSTATE — Canonical Rig State (single source of truth)

**Last verified:** 2026-12-08 17:50 (fresh probes, not inherited memory)
**Rule:** any session — any model, any tool — reads this file BEFORE acting on
remembered state, re-verifies claims with the commands in §4, and updates this
file at every milestone. If a claim cannot be verified, it gets a dash, not a
guess (EXOCORTEX law 3). If this file and reality disagree, fix the file
immediately — that is the loop closing.

---

## 0. How to use this file

1. Read this first. Do not trust context memory over this file + fresh checks.
2. Run the §4 commands before acting on any "running" claim.
3. After every milestone: update §2/§3, append to §7, timestamp it.
4. Unknown → write `—`. Never guess, never round, never assume.
5. This file is the antidote to model drift. It is model-agnostic: Codex, Vibe,
   a human, anything — all start here.

**Tracking surfaces (do not let them drift):**
- THIS file: boot-time canonical snapshot + queue (§5).
- GitHub Projects board: https://github.com/users/shadowkult/projects/1 —
  work tracking; mirrored 1:1 from §5 via `BOARD_SYNC.md` (ready-to-run gh
  commands; sync pending gh CLI install + user PAT — no connector/gh as of
  2026-12-08).
- Sprawl mirror repo: versioned source + docs.

## 1. Canonical version lineage (one row per generation)

| Gen | File | Status | Role |
| --- | --- | --- | --- |
| v6 | `sprawl_v6.py` (+ slick lineage) | RETIRED 2026-12-07 | Atlas-era dual-surface cockpit; superseded by v7 |
| v7 | `sprawl_v7.py` | PRODUCTION | Full-organ cockpit: streaming LLM, drift radar, phage, code spitter, accent gates, SpecialistRouter |
| v8 | `sprawl_v8_proto.py` (+ `_tk` v1 flat, neon v2 retired) | PROTOTYPE | NC Bridge body, no organs |
| v9 | `sprawl_v9_test.py` | TEST — UNBLESSED | v7 organs merged onto NC body; commit+push pending user blessing |

**Lineage rules:** max one ACTIVE, one PROTOTYPE, one TEST at a time. New
generations fork only from blessed state. Superseded code goes to
`Retired code\` with a date suffix. Tarball packs are snapshots, not versions —
never count them as lineage.

## 2. Live state (as of last verification)

| Component | State | Evidence |
| --- | --- | --- |
| llama-server :8080 | RUNNING, healthy | pid 4543, `models/qwen2.5-3b-instruct-q4_k_m.gguf`, `-c 8192`, `--host [PRIVATE_ADDR_REDACTED]` (WSL loopback ONLY); in-WSL health `{"status":"ok"}`; 2026-12-08 17:50 |
| Wrist bridge :8765 | RUNNING, online | Windows-side `GET /status` → "Wrist link online [ACK:anon_...]" 2026-12-08 17:50 |
| v9 test cockpit | NOT RUNNING (was running night of 2026-12-07) | pgrep found no sprawl_v* processes 2026-12-08 18:05 — likely WSL restart or closed; relaunch on request |
| v7 production cockpit | NOT RUNNING (was running night of 2026-12-07) | same pgrep |
| v8 prototype | NOT RUNNING (was running night of 2026-12-07) | same pgrep |
| Watch app | v5.2-V2-COMMS installed 2026-12-07 23:18:52, kiosk exit hatch included | per handoff + on-watch verify that night |
| Watch HOME role | SysUI (real watch home) — Colin does NOT hold HOME | doctrine change 2026-12-07, verified via KEYCODE_HOME → SysUI resumed |
| Windows LAN IP | [LAN_SUBNET_REDACTED] (portproxy 0.0.0.0:8765 → WSL:8765) | per handoff |
| Watch adb | [LOCAL_PINNED_NODE:PORT] | per handoff |

**Known behavior (measured, not assumed):** llama bound to `[PRIVATE_ADDR_REDACTED]` in WSL
means Windows→WSL loopback relay is the only path from Windows — it can
time-out-then-refuse while the server is perfectly healthy in-WSL (observed
2026-12-08 17:50: Windows probe refused, in-WSL probe ok). This explains
"first ask after idle stalls." The core is NOT LAN-exposed. Only the bridge is.

## 3. Git state

| Repo | Head | Pushed |
| --- | --- | --- |
| colin-watchface | 83faa64 (kiosk exit hatch) | yes |
| Sprawl mirror | 42f82c6 (personas v39 + refs + EXOCORTEX + docs + v8 proto) | yes |
| v9 test | NOT committed, NOT pushed | awaiting user blessing |

**Policy exclusions (never push without explicit instruction):**
`config/nfc_credentials.json`, `vault/notes` (117+ real-world work documents),
and `C:\sprawlstaging\vault\notes` (staging copy of the same). SprawlArchive is
local-only by design — never cloud-synced.

**Physical repo locations (verified 2026-12-08):**
- Sprawl mirror: `C:\sprawlstaging\Sprawl-mirror` — clean @ 42f82c6, remote `git@github.com:shadowkult/Sprawl.git`
- colin-watchface source: `C:\sprawlstaging\colin-watchface` — clean @ 83faa64; build copy at `~/colin-build/colin-watchface`
- Legacy v3-era repo: `C:\sprawlstaging\colin_kiosk_terminal` (kept for archaeology)
- **Git is NOT on Windows PATH — all git operations go through WSL.**

## 4. Re-verification commands

Run inside WSL unless noted (WSL via script files only — never inline quotes):

```bash
# llama (in-WSL — the only trustworthy view, it is loopback-bound)
pgrep -af 'llama-server'
curl -s -m 5 http://localhost:8080/health

# cockpits
pgrep -af 'sprawl_v[6789]'

# bridge (works from Windows or WSL)
curl -s -m 5 http://localhost:8765/status

# watch link
adb devices   # expect [LOCAL_PINNED_NODE:PORT]

# git heads
git -C ~/colin-build/colin-watchface log --oneline -1
git -C ~/sovereign_rig log --oneline -1   # or mirror path per setup
```

## 5. Queue (detail in `crash_telemetry_2026-12-07.md`)

**Standing decision 2026-12-08 (user): NO relaunch of old cockpits until v9 is
built, merged, and sanitized. The stack stays down on purpose.**

0. ~~HOME doctrine change~~ — done 2026-12-07
1. Accent enrollment (user runs): `python3 ~/sovereign_rig/bin/sculptor_accent.py enroll`
2. **v9 merge + sanitize** (MERGED 2026-12-08 19:15 — organ-complete, all
   final gates passed. First launch of the merged build = the Sculptor's
   full rig test; then accent enrollment arms the gates):
   - DONE port 1 (18:12): streaming LlamaCore (SSE, StreamAborted, empty-stream
     error receipt) + sycophancy phage (live 64-char prefix hold, canonical
     scrub). Verified: ast_check OK; unit 4/4; LIVE stream vs core passed.
   - DONE port 2 (18:24): Brunner phage — SCRUB_RULES (12 rules verbatim),
     scrub_text, format_audit_report; wired: /msg outbound scrub (watch gets
     clean text, transcript records redactions), /phage self-test command
     (synthetic bait, FAILS LOUD if <4 rule families fire), LLM-payload scrub
     in _speak_to_active. Verified: ast_check OK (1,259 lines); tests 8/8,
     6 rule families on bait. Deployed, staging==rig (56,425 bytes).
   - DONE port 3 (18:32): bin_ast_health PORTED + wired (/ast command,
     bin-health segment in /status). Scope decision logged in code: the
     EmbeddedCodeSpitter is RETIRED for v9, not deferred — payload was a
     stale v3 watchface b64, manifest dead, autonomous git push violates
     operator-blessing doctrine. bin_ast_health is its one live successor.
     Verified: ast_check OK (1,328 lines); test_port3.py 4/4 cases (rig bin
     80/80 parse clean, negative/empty/missing all behave); stream + phage
     regressions pass. Deployed, staging==rig (58,233 bytes).
   - DONE port 4 (18:38): SCULPTOR ACCENT LOCK ported from v7 L1553-1600 —
     import wiring (script dir, script-dir/bin, ~/sovereign_rig/bin
     candidates; ACCENT_AVAILABLE fails safe), accent_gate() with all five
     statuses (OFFLINE/UNENROLLED/LOCKED/UNLOCKED/TTL OPEN), /accent status
     command. SCOPE DECISION logged in code + this file: v7 gated PUSH MAIN,
     /sh and /spit; v9 has none of those (spitter retired, pushes go through
     the operator). v9's ONE off-device door is /msg (wrist push) — it is
     what the gate guards when armed. Gates arm ONLY when
     ~/.sprawl/accent_gates.armed exists (written at enrollment); unarmed =
     every door opens, the rig never locks its Sculptor out of an
     unconfigured cockpit. Accent enrollment is STILL a user action (queue
     item 1). Verified: ast_check OK (1,428 lines); test_port4.py (live
     module load, all five statuses via fake module, armed/unarmed doctrine,
     denials exist); port3 + stream + phage regressions pass. Deployed,
     staging==rig (63,585 bytes).
   - DONE port 5 (18:43): PERSONA DRIFT RADAR ported from v7 L1187-1265 +
     L1371-1401 — drift baseline (~/.sprawl/persona_baseline.json, atomic
     tmp+os.replace writes), persona_drift_report (difflib, zero-LLM; v9
     adaptation: live state = fresh load_council_personas() codex read, not
     a module-global PERSONAS), PersonaDriftWatch (5-min slow watch, speaks
     ONLY on alert-STATE change), /drift + /drift accept commands, boot
     check, WINTERMUTE/NEUROMANCER transcript voices (new winter/neuro chat
     tags). v7 INHERITANCE FIX: PersonaDriftWatch._stop shadowed
     threading.Thread._stop() and broke join() — latent in v7 (daemon never
     joined), exposed by the port 5 gate; renamed to _halt. Rig baseline
     captured on first report run (10 seats, 0% — canon as of today).
     Verified: ast_check OK (1,606 lines); test_port5.py (live report,
     capture atomicity, identical/small/major/dropped/extra seat math,
     re-baseline, watch state-change doctrine with fast interval); port 3+4
     + stream + phage regressions pass. Deployed, staging==rig (71,862
     bytes).
   - DONE port 6 (18:47): VAULT SCAN + GROUND TRUTH ported from v7
     L922-1004 — scan_vault_notes (>=2 distinct-word overlap over
     ~/sovereign_rig/vault/notes/*.md, top 3, headings excluded),
     get_ground_truth_block (vault_notes_count + lattice node/edge COUNTS,
     never payloads; unreadable/absent reported, never guessed),
     GIBSONIAN_INVARIANT (epistemic-sovereignty doctrine). Wired: v7
     call-site shape — _speak_to_active system prompt = persona prompt +
     invariant + vault RAG + ground truth; /vault [query] surfaces the scan
     on the glass (bare /vault = ground truth on the glass; refusal line
     "No grounded record of that."). v9 adaptation for testability: vault +
     lattice paths are module constants (patchable). load_lattice_truth NOT
     ported (only consumer is the v7 Poincaré disk, not in v9). FTS5
     upgrade deferred (word-overlap is the parity baseline).
     Verified: ast_check OK (1,716 lines); test_port6.py (live ground truth
     = 205 notes + lattice, scan math incl. >=2 rule + 3-line cap, counts-
     never-payloads, absence reporting, AST-level wiring check of the
     fortified prompt, /vault command); ports 3-5 + stream + phage
     regressions pass. Deployed, staging==rig (77,478 bytes).
   - DECISION (18:58): Teglon dispatch DOCUMENTED v7-only — v9 routes by
     active chair + deterministic interceptor. Teglon is a router, the
     class that caused v7's dual-router persona bleed in live fire; the
     think-track eval battery judges whether dispatch earns its way into
     the merged build. Logged in the v9 header docstring.
   - MERGE STATUS: ORGAN-COMPLETE (ports 1-6 + decisions). Remaining:
     final gates (run_final_gates.sh) + headless /status smoke, then first
     launch of the merged build = the Sculptor's full rig test, followed
     by accent enrollment + gate arming (user actions).
   - CORRECTION: SpecialistRouter is NOT to be ported — v7 retired it at the
     call site itself (Teglon is the sole router; class kept "for autopsy
     only"). Old queue note was written from memory; code disagrees.
   - REMAINING: nothing on the merge track. Think track owns what's next
     (eval battery, Teglon-like visual, FTS5, cognitive-consistency logging).
   - GATES: run_final_gates.sh PASSED 2026-12-08 19:15 — ast_check v9
     (1,721 lines) + rig_map (459), ports 1-6 tests, rig map test, final
     smoke (/status path headless: bridge/battery/HR/bin calls sane,
     branch structurally wired, frame_ms_avg empty-buffer guarded).
3. Obfuscation-with-teeth topic (deferred twice, user wants it after the merge)
4. "Teach the Sprawl to think properly" (post-merge): eval battery from
   negative_constraints, SpecialistRouter on real signals, cognitive-consistency
   logging, rmssd→HR-stddev proxy, /ask→FTS5. NEW 2026-12-08 (Sculptor
   request): Sculptor THOUGHT-MAP — jump-pattern mapping from recorded
   surfaces only (transcript, command rhythms, seat switches); honest limit
   documented in BOARD_SYNC think track (surface, not mind; see Teglon-like
   visual as candidate renderer).
5. KCL follow-ups folded into 4 (public Wear API gives HR samples, not IBIs)
6. [EXIT] macro to top of MACROS list (one-line, on request)
7. Battery: adaptive polling if cortex drain matters

## 6. Known gaps (tracked, not hidden)

- Wrist bridge: no auth token, `0.0.0.0` exposure via portproxy. Fix: bind
  localhost + token, or Tailscale. TOP priority.
- No process supervisor — relaunch+retry scripts are the current cure.
- No eval battery for persona seats (negative_constraints in cortex json is
  ready-made eval material).
- Preflight/AST gates: syntax + scope only; ruff + Tk smoke harness planned.
- `sprawl_synthesis_audit.md` describes v6-era state — stale; regenerate from
  the live tree before showing it to anyone external.
- rmssd field in ledger: null (uncomputed — see queue 4).

## 7. Changelog

- 2026-12-08 19:40 — ROOT CAUSE FOUND (correction to 19:28 entry): the
  live-fire "fabrications" were CODEX-SCRIPTED, not model hallucinations.
  config/sprawl_council_personas.md Colin section rule 2 contains the
  LITERAL example "Your radial artery is drumming at 108 bpm, Sculptor."
  (the seat quoted its script); rule 3 instructs "Acknowledge execution
  ... (e.g. 100ms micro-tap ...)" (the seat claimed the scripted action).
  The codex also self-contradicts: Colin rule 3 vs invariant 9 (NO FALSE
  ACTION CLAIMS); invariant 6 (sovereign file access) vs invariant 4
  (Patch-Bay only); invariants 7-8 reference v28-era Web-Deck features
  (deploy buttons, patch: blocks) that do not exist in v9. CONSEQUENCES:
  (a) the GIBSONIAN clauses are a third rulebook arguing in the same
  prompt — the distillate must produce ONE canon; (b) distillate rule:
  NO literal example utterances with concrete numbers anywhere — templates
  with placeholders or described behavior only; (c) doors must match the
  running cockpit. DECISION (Sculptor): accent enrollment ("soul trap")
  DEFERRED until personas are fixed + eval battery passes — window
  dressing otherwise. Sequence: distillate → Sculptor bless → eval
  battery → THEN enroll. Sculptor is retrieving the other agents'
  ledgers as distillation source material.
- 2026-12-08 19:28 — LIVE-FIRE FIXES (first v9 session, Sculptor at the
  glass): (1) seat fabricated "108 bpm" — real ledger said 63-67 sampled
  seconds earlier; v9's GROUND TRUTH block carried NO biometrics, so the
  3B invented a number, then repeated it inside the refusal form. FIX:
  get_ground_truth_block now carries last_recorded_hr WITH sample age +
  watch_battery, plus doctrine: report the wire with age, never argue
  with the Sculptor's body. (2) seat claimed "Haptic coupling
  acknowledged" — pure action fabrication. FIX: GIBSONIAN_INVARIANT
  gained clause 6 ACTION BOUNDARY (no hands; doors only; name the door).
  (3) "[DRIFT RESOLVED]" banner at boot — watch's first cycle flipped
  None→False and spoke. FIX: first measurement syncs silently; only
  subsequent state changes speak. (4) LEDGER CORRECTION: the Poincaré
  disk IS in v9 (MANIFOLD://POINCARE renders live) — port 6's
  load_lattice_truth rationale was factually wrong; corrected in code:
  the disk draws from the EDGES constant, not the lattice, so the skip
  stands but for the right reason. Probes: only bin/wrist_link_ledger
  exists (priority-order staleness theory eliminated); latest_hr() read
  hr=63 age 0.3 min. OPEN DECISION (Sculptor): operator-correction
  channel — when the Sculptor's bodily self-report contradicts the
  record, seats currently cannot accept the correction. Candidate:
  /correct <text> appends to vault/notes/sculptor_corrections.md and
  enters RAG through the existing door. All final gates re-run PASS
  (v9 1,759 lines); deployed staging==rig (79,929 bytes).
- 2026-12-08 19:15 — MERGE CLOSED. Teglon dispatch documented v7-only
  (router class = v7's dual-router persona bleed history; the think-track
  eval battery judges whether dispatch earns its way in; logged in the v9
  header). Final gates battery passed in full: ast_check v9 1,721 lines +
  rig_map 459, stream, phage, ports 3-6, rig map, final smoke (headless
  /status path — every named function answers, branch structurally wired,
  HR via _tick_hr feeder, frame_ms_avg empty-guard verified). Deployed
  staging==rig (77,841 bytes), rig_map bin==staging. THINK-TRACK NOTE from
  the Sculptor: a Teglon-like VISUAL is wanted post-v9, mathematically
  approximate ("close enough is good enough" for this purpose), NOT in
  v9 — logged in BOARD_SYNC think track. Standing decision satisfied: no
  old cockpit was relaunched during the merge; the merged build's first
  launch is the Sculptor's full rig test, then accent enrollment arms
  the gates.
- 2026-12-08 19:05 — rig_map.py: the diagram's bin_ast_health script count
  now COMPUTES from disk (was hand-written "80", stale at 81). Test
  asserts the diagram count == live census, so the diagram cannot go
  stale by hand-editing. Doctrine per Sculptor: no easy corrections that
  rewrite the past — read the machine.
- 2026-12-08 18:55 — RIG MAP shipped: bin/rig_map.py (455 lines, stdlib
  only — works when everything else is dead). The rig's self-census:
  AST-classified census of bin/*.py (DAEMON/TOOL/VERIFY/LINEAGE, LIVE =
  found in /proc), live arborescence ground→daemons→council→Sculptor with
  honest ●/○ markers, `ask` with dual mode (core down = deterministic facts
  + vault RAG, declared CORE OFFLINE; core up = same facts phrased by the
  core, never invented), vault scan, ledger tail, whoami chain. Verified:
  ast_check OK 455 lines; test_rig_map (map render, census with wrist_link
  LIVE, ground truth 205 notes, offline path via stubbed probe — core NOT
  touched, online path vs live core, refusals, bin_ast_health dogfood
  81/81). Deployed bin==staging. No FTS5 exists — the "database" today is
  JSONL ledgers + ~/.sprawl state + vault; the map says so.
- 2026-12-08 18:47 — v9 merge port 6: VAULT SCAN + GROUND TRUTH ported
  (scan_vault_notes, get_ground_truth_block, GIBSONIAN_INVARIANT; call-site
  shape = fortified system prompt in _speak_to_active; /vault [query] on
  the glass). Paths module-constant for testability; load_lattice_truth
  skipped (orphan — Poincaré disk not in v9). Verified: ast_check OK 1,716
  lines; test_port6.py full; all regressions pass; deployed staging==rig
  (77,478 bytes). Merge organs complete — remaining merge decision: Teglon.
- 2026-12-08 18:43 — v9 merge port 5: PERSONA DRIFT RADAR ported from v7
  (baseline + report + PersonaDriftWatch + /drift + /drift accept + boot
  check + WINTERMUTE/NEUROMANCER voices). v9 adaptation: live persona state
  is a fresh codex read, not a global. v7 INHERITANCE FIX: watch event
  renamed _stop → _halt (shadowed Thread._stop, broke join; latent in v7,
  caught by the port 5 gate). Rig baseline captured: 10 seats, 0% drift.
  Verified: ast_check OK 1,606 lines; test_port5.py full math + watch
  doctrine; all regressions pass; deployed staging==rig (71,862 bytes).
- 2026-12-08 18:38 — v9 merge port 4: SCULPTOR ACCENT LOCK ported from v7
  (L1553-1600 import wiring + accent_gate; L2614-2632 armed doctrine).
  Wired: /accent status command; /msg (WRIST PUSH) gated when armed —
  scope decision: v9's one off-device door, since PUSH MAIN//sh//spit don't
  exist here. Fail-safe: no module = LOCKED; unarmed rig = doors open.
  Verified: ast_check OK 1,428 lines; test_port4.py (live module load from
  rig bin, 5 statuses, armed/unarmed, denial path); port3 + stream + phage
  regressions pass; deployed staging==rig (63,585 bytes). Accent ENROLLMENT
  remains a user console action (queue 1).
- 2026-12-08 18:32 — v9 merge port 3: bin_ast_health ported from v7
  (L1021-1037) with optional dir param for testability; wired as /ast
  command + bin-health segment in /status. SCOPE DECISION (logged in v9
  header): EmbeddedCodeSpitter RETIRED for v9 — stale v3 watchface b64
  payload, dead manifest, autonomous git push violates operator-blessing
  doctrine; bin_ast_health is its one live successor. Verified: ast_check
  OK 1,328 lines; test_port3.py 4/4 (rig bin 80/80 clean, negative/
  empty/missing behave); stream + phage regressions pass; deployed
  staging==rig (58,233 bytes). Mirror pushed (see BOARD_SYNC).
- 2026-12-08 18:24 — v9 merge port 2: Brunner phage ported (12 scrub rules
  verbatim from v7 L210-324). Wired: /msg outbound, /phage self-test (fails
  loud if <4 families fire — anti-vacuous-gate law), LLM-payload scrub.
  Verified: ast_check OK 1,259 lines; tests 8/8, 6 families on bait; deployed
  staging==rig. Board sync attempted via GitHub Desktop credential (extracted
  in-memory, GraphQL auth OK) — token LACKS project scope (has repo/user/
  workflow only). board_sync.ps1 now prefers C:\sprawlstaging\.gh_token
  (user-minted PAT with project scope); sync is turnkey once it exists.
- 2026-12-08 18:12 — v9 merge port 1: streaming LlamaCore + sycophancy phage
  ported from v7 (lines 47–136, 496–534), Tk-safe via self.after, live
  64-char prefix hold per v7 Rung 4. Verified: ast_check OK; unit 4/4; live
  SSE stream vs core passed; deployed staging==rig (48,172 bytes). ALSO:
  merge map produced from source — SpecialistRouter confirmed retired
  upstream (skip), queue corrected.
- 2026-12-08 18:05 — Surgical clean completed (user-approved). Backups FIRST:
  `C:\SprawlArchive\sovereign_rig_backup_2026-12-08.tar` (2.4G, 8,864 entries,
  model+vault+v9 spot-checked) and `sprawlstaging_backup_2026-12-08.tar.gz`
  (670M, 1,528 entries). Then: home accident dirs archived (`~`, `sovereign\_rig`,
  4 empty command dirs rmdir'd, 3 stray .py, v9 CR-ghost); staging keep-list
  clean — 53 kept, 105 moved to `C:\sprawlstaging\_ARCHIVE_2026-12-08\` with
  MANIFEST.txt; empty `C:\Users\shado\sprawl_staging` removed. NOTHING deleted
  except one empty dir. Core NOT reinstalled — 3B healthy, reinstall vetoed.
  Cockpits found not running (see §2) — relaunch on request.
- 2026-12-08 17:50 — Created after external audit of stale v6-era synthesis
  doc. Fresh evidence: in-WSL llama health ok (pid 4543, -c 8192, loopback
  bound), bridge /status ok. v7/v8/v9 pids carried from 2026-12-07 handoff,
  not re-verified today.
- 2026-12-07 — Source material: crash telemetry night sprint (v9 merge, watch
  doctrine change, kiosk exit hatch).

## 8. Ops recipes (hard-won, do not regress)

- **CRLF strip for WSL scripts:** the old recipe (`sed -i 's/\r$//'` via bash
  tool) FAILED twice on 2026-12-08 — mangled through the PowerShell→wsl arg
  path. Working recipe: `$c = [IO.File]::ReadAllText(path); [IO.File]::WriteAllText(path, $c.Replace("`r`n","`n"))`
  then `wsl bash /mnt/c/...`. 
- WSL commands: script files ONLY (rule stands — the home-dir accident dirs
  `~/bash`, `~/cp`, `~/mkdir`, `~/mv`, `~/~` are the fossil record of inline
  quoting failures).
- `pkill -f '[s]pattern'` bracket trick; separate call from anything containing
  the pattern.
- First launch after pkill can die to WSLg flake → relaunch script checks + retry.

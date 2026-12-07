# The Night of the Five Rungs (Session Ledger)

## Date: 2026-11 (DreddVictus field session)

## Rungs Installed and Field-Verified
- **Rung 1 — Rolling EMA tok/s meter**: batch-level rate with EMA smoothing (alpha 0.25); first batch skipped (prompt-eval latency is not throughput).
- **Rung 1.5 — True stream abort**: StreamAborted exception cuts the HTTP connection; llama.cpp cancels generation server-side. Previously the abort button was cosmetic.
- **Rung 1.6 — Gremlin scrubber**: HTML entities (`&amp;`), smart punctuation, zero-width chars, CRLF. Three doors: /clean command, runway paste interception, File Airlock. Root-level canonical module: ~/sovereign_rig/bin/gremlin_scrub.py (pclean / gclean aliases).
- **Rung 2 — Credential purge**: burned GitHub PAT revoked; ed25519 SSH key minted on-rig; colin-kiosk remote migrated to SSH; GitHub host key pinned for deterministic non-interactive pushes.
- **Rung 3 — Async command dispatcher**: ADB/socket-bound slash commands (/kick, /msg, /port, /pin, /colin_ip, /colin, /spit) run in a worker bay; GUI never freezes.
- **Rung 3.7 — Two-Key Shell Door**: /sh arms (echoes, never runs), /sh! fires (20s timeout, 4000-char output cap), /sh- disarms. The runway never executes on a single keystroke.
- **Rung 3.5 — Root-level sanitizer**: canonical scrubber installed in ~/sovereign_rig/bin; clipboard-in-place via tkinter/WSLg backend, zero new packages.
- **Rung 4 — Epistemic baseline**: (1) EPISTEMIC SOVEREIGNTY added as supreme invariant: no fabrication, "No grounded record" when data absent. (2) Ground-truth injection: live vault note count + lattice node/edge counts (counts only, never payloads) quoted verbatim into every system prompt. (3) Sycophancy Phage: live head-gate strips banned openers (vocative-aware: "Certainly, Sculptor." dies whole; "Sure, that works" keeps its object); trailing filler elided from the canonical record.
- **Rung 4 — Autokill/autolaunch**: sprawl_sentinel.py v2 (redeemed from quarantine): relaunches cockpit on abnormal death (SIGKILL/OOM, 3s cooldown), stands down on clean exit. Session checkpoint (~/.sprawl/session_checkpoint.json) written after every turn; cockpit restores memory on relaunch. FIELD-VERIFIED: SIGKILL -> resurrection in <4s with session restore; clean exit -> stand-down.

## Doctrine Established
- **Gremlin anatomy**: corruption enters via rich-text copy paths (browser DOM), not keyboards. `&amp;` cannot be typed. Channel-B base64 armor treats symptoms; scrubbers at ingestion doors cure.
- **Hallucination exhibit (Exhibit A)**: shell command typed into runway was not executed (architecture held) but the model roleplayed fake patch diffs — the Reverse-Turing gap. Cured by: Two-Key Door for real execution + epistemic invariant for fake work.
- **The CRT is theater; the vault is canonical.**
- **Clobber hazard**: extracting stale update packs over staging reverts live code (happened once this session; all rungs rebuilt from memory). Packs must be regenerated at every milestone.
- **WSL2 memory**: 15.3GB host, no .wslconfig at session start -> 7.4GB fence; cockpit died by OOM killer under load ("Killed"). Operator doctrine: the rig must ADAPT to scarcity (Starvation Protocol pending), not just get a bigger fence.

## Ground Truth at Session End (live numbers, may have grown)
- vault_notes_count: 204
- lattice_nodes: 194
- lattice_edges: 5709

## Pending (the ladder, in order)
1. Starvation Protocol: oom_score_adj sacrifice order, MemAvailable watchdog, graceful degradation ladder (NOMINAL/ECONOMY/STARVATION), checkpoint-based resurrection.
2. Rung 4 Layer 2: grammar-locked structured seats (llama.cpp build PROVEN to honor response_format json_schema at sampling level).
3. Rung 5: executable lattice wiring — cockpit reads ~/.sprawl/synaptic_lattice.json (schema: nodes = dict id->{title,domain,date}, edges = list of {source,target,weight,cosine,jaccard,id_gap,is_isomorphic,shared_terms}); Librarian router reads lattice priors; circuit-breaker validator as enforcement layer.
4. Sentinel logging to file (current stdout-only), Poincare radar live feed.

## Quirks of the Council
- The Lagosian Librarian is HE. Chrome is the only she/it. Do not err again.

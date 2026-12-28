# Omen (node B) setup runbook — 9B workhorse + delegate + probe calibration

Scope: the Omen rig side (Linux) or Windows daily side. Loopback-only serving,
token-auth at the bridge layer, nothing enters `config/bridge_allowlist.json`.

## 0. Pre-flight gate (mandatory — run before ANY serve attempt)
Fail loudly if the artifact is missing or empty; never serve on an unverified file:
```fish
test -s ~/models/qwen3.5-9b-q4_k_m.gguf && test (stat -c%s ~/models/qwen3.5-9b-q4_k_m.gguf) -gt 1000000000 || begin; echo "GGUF missing/empty — abort"; exit 1; end
sha256sum ~/models/*.gguf   # must NOT be e3b0c442... (empty-file hash); record real hashes in the run header
```
Lesson logged 2026-12-25: two failed serve attempts happened because the model file was 0 bytes; the empty-hash check was only run after the errors. Verify the artifact BEFORE the command, not after.

## 1. Verify and place the model
- Check the GGUF sha256 against the download record; save it under `models/` (gitignored).
- Record: GGUF sha256, file size, download source. This goes in every run's header (pre-reg PR #86).

## 2. Serve the 9B (loopback only)
```
llama-server -m models/qwen3.5-9b-q4_k_m.gguf \
  --host 127.0.0.1 --port 11435 -c 4096 -ngl 99 -t 6 \
  --chat-template-kwargs '{"enable_thinking":false}'
```
- `--host 127.0.0.1` is mandatory (NW hygiene: never 0.0.0.0, never in the allowlist, no :8765 on node B).
- `--chat-template-kwargs '{"enable_thinking":false}'` is the working thinking switch (stock /no_think is ignored -> empty-stream bug). Verify: no `reasoning` field in responses.
- ~6 GB weights fits 8 GB VRAM with 4K context; if it spills, drop `-c` to 2048.
- Fallback path per #85: `ollama serve` with `qwen3.5:9b` — record backend per run (pre-reg item: backend confound).

## 3. Health check (records the header)
```
curl -s http://127.0.0.1:11435/v1/models | jq '.data[0].id'
```
Write model id + server version + backend + GGUF sha256 + rig git sha + hostname + timestamp into the run header (pre-reg PR #86, NW turn-1 items 1-3).

## 4. Smoke test (pre-registered shape)
Run the WATSON probe prompt at temp 0.0, max_tokens 512; check: parses as JSON-shaped completion, no leaked reasoning field, finish_reason != "length". Empty-stream events are logged explicitly, never dropped.

## 5. Calibration = the probe
- Omen arm now: `python3 probe_diff.py --port 11435 out/probe_<hostname>.jsonl` (explicit port per pre-reg; the auto-detect stays for convenience but the ratified run uses --port + /v1/models header).
- Victus arm later (node A, 3B on :8080): same script, `--port 8080`.
- Push both JSONL (swept, hash-pinned in CHANNEL). Decision rule per PR #86: drop the 9B iff the 3B meets all minimum targets AND the 9B margin on groundedness/voice is within thresholds.

## 6. Delegate agent
- Today (no 3B on the Omen yet): point `config/delegate_allowlist.json` `model.port` at 11435 and run `python3 prototype/sprawl_delegate/delegate_agent.py` — this is setup/calibration day, not the standing split.
- After the probe: keep the winner as the delegate's model; loser stays available on its own loopback port for background jobs.
- Sprawl cockpit repoint to 11435 is a SEPARATE change after ratification (pre-reg item 6).

## 7. Rails (unchanged)
KILLSWITCH file honored from birth; Sculptor veto; payload sweeps before any push
(no health values, secrets, tokens, local-tier); kill-switch present for any
phage/scrubber PoC, quarantine-only, receipts.

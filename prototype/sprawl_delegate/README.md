# nodeB-delegate (pre-trial of the Sprawl Dixie)

Local agent for the Omen, node B rig side. Neutral designator until the 5-turn
naming rule resolves (ask Sculptor; if undecided, defer until the agent proposes).

## Run
- Linux rig side or Windows daily side (Python stdlib only): `python3 prototype/sprawl_delegate/delegate_agent.py`
- Model: 3B delegate on loopback port from `config/delegate_allowlist.json` (`model.port`); repoint to the 9B only after the PR #86 probe decides keep.
- Kill-switch: `touch prototype/sprawl_delegate/KILLSWITCH` stops all actions immediately; final veto is always Sculptor's.

## Rails (ratified, unchanged)
- Loopback-only API with token auth (the `sprawl_auth.py` pattern from #75); no network egress.
- Allowlist tiers: `allow` runs without asking; `borderline` is queued for Sculptor's express approval; `deny` never (codex, inbox, secrets/tokens, health/, local-tier, force-push, blocked-PR merges, self-modification).
- Broad at first by design; tighten after the trial once true needs are known.
- Scrubber/phage/inject PoCs: quarantine sandbox only, kill-switch present, receipts; live deployment needs desk ratification (#81).
- Comms: general messages to/from Sculptor on the ratified #68 leg without per-message auth; payload sweeps (no health/secrets/tokens/local-tier) always apply.
- Append-only `ledger.jsonl` receipts; hash-pinned on dead-drop.

## Tests
`python3 prototype/sprawl_delegate/tests/test_delegate_allowlist.py`

## Paste hygiene (paste_guard.sh)
Before pasting any command into fish/Konsole, pipe it through the guard:
```fish
function gp; xclip -o -selection clipboard | bash /home/shadowkult/Sprawl/prototype/sprawl_delegate/paste_guard.sh; end
```
It blocks: `/path/to` placeholders, `«»<>` markers, autofill-escaped `\~`/`\$`, tilde paths, tilde+`$HOME` globs, and bash `VAR=$(...)` syntax in fish. Exit 1 = do not paste.
Rules: one short line per paste, absolute paths, check each output before the next line.

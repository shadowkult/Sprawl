#!/usr/bin/env bash
# run_setup.sh — one-shot gated setup for the Omen: fetch (verified) -> preflight -> serve -> header.
# Self-locating: run from anywhere. Idempotent: re-run resumes/skips completed fetches.
set -euo pipefail
HERE=$(dirname "$(readlink -f "$0")")
M=~/models; mkdir -p "$M"
URL9B="https://huggingface.co/unsloth/Qwen3.5-9B-GGUF/resolve/main/Qwen3.5-9B-Q4_K_M.gguf"
URL3B="https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/resolve/main/qwen2.5-3b-instruct-q4_k_m.gguf"
ETAG9B=$(curl -sIL "$URL9B" | grep -i x-linked-etag | tr -d '"' | awk '{print $NF}')
ETAG3B=$(curl -sIL "$URL3B" | grep -i x-linked-etag | tr -d '"' | awk '{print $NF}')
echo "== fetch (gated, resumable) =="
bash "$HERE/fetch_model.sh" "$URL9B" "$M/qwen3.5-9b-q4_k_m.gguf" "$ETAG9B"
bash "$HERE/fetch_model.sh" "$URL3B" "$M/qwen2.5-3b-q4_k_m.gguf" "$ETAG3B"
echo "== preflight (hard stop) =="
bash "$HERE/preflight.sh" "$M/qwen3.5-9b-q4_k_m.gguf" "$ETAG9B"
echo "== serve 9B on 127.0.0.1:11435 =="
llama-server -m "$M/qwen3.5-9b-q4_k_m.gguf" --host 127.0.0.1 --port 11435 -c 4096 -ngl 99 -t 6 --reasoning off &
sleep 5
echo "== header =="
curl -s http://127.0.0.1:11435/v1/models | jq '.data[0].id'
llama-server --version
echo "OK — smoke test next"

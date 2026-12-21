# 3B vs 7B comparison — runbook (DreddVictus, WSL2)

## 0. Prep
```bash
cd sprawl_compare
python3 -m py_compile run_comparison.py compare_runs.py
python3 -m json.tool comparison_queries.json > /dev/null   # validate queries file
$EDITOR comparison_queries.json                            # replace PLACEHOLDER prompts with your real 20 queries
mkdir -p answers
```

## 1. Run A — 3B baseline
```bash
llama-server -m qwen-2.5-3b-instruct-q4_k_m.gguf -c 4096 -t 6 --port 8080 &
SERVER_PID=$!
python3 run_comparison.py --label 3b --url http://127.0.0.1:8080/v1/chat/completions \
    --db /path/to/vault.db --out run_3b.jsonl --answers-dir answers --server-pid $SERVER_PID
kill $SERVER_PID
```

## 2. Run B — 7B CPU mode (cpu_q4 profile)
```bash
llama-server -m qwen-2.5-7b-instruct-q4_k_m.gguf -c 4096 -t 6 --port 8080 &
SERVER_PID=$!
python3 run_comparison.py --label 7b-cpu --url http://127.0.0.1:8080/v1/chat/completions \
    --db /path/to/vault.db --out run_7b_cpu.jsonl --answers-dir answers --server-pid $SERVER_PID
kill $SERVER_PID
```

## 3. Optional Run C — 7B GPU tight fit (gpu_q3, 2K context)
Only if you want the VRAM datapoint; expects the Q3_K_M model with `-c 2048` and GPU layers offloaded per your usual flags.
```bash
python3 run_comparison.py --label 7b-gpu --out run_7b_gpu.jsonl --answers-dir answers --server-pid $SERVER_PID
```

## 4. Compare
```bash
python3 compare_runs.py run_3b.jsonl run_7b_cpu.jsonl [run_7b_gpu.jsonl]
```

## 5. Score quality manually
Open `answers/<run>_qNN_*.txt`, score each answer 1-5, then fill the `quality`
field in the JSONL (or keep a sidecar scores file) before final analysis.

## 6. Decide per the agreed criteria
- 3B stays daily driver if it matches 7B on >=80% of direct queries at >=2x tok/s and lower RAM.
- 7B becomes default only on a clear win in groundedness / JSON validity / audit quality,
  accepting 14-20 tok/s; then test ZRAM first, 2x16 GB second.

# V39 cross-model supplementary experiments

Independent branch `exp/v39-crossmodel-supp`, worktree
`/Users/MBP/Exp/CogniGuard/worktrees/v39-crossmodel`.

## Files

| File | Purpose |
|---|---|
| `PREREG_V39_CROSSMODEL.md` / `.sha256` | frozen protocol (hash before formal runs) |
| `DEVIATIONS_V39.md` | access-route and execution deviations, smoke notes |
| `AUDIT_MODELS_EXPERIMENTS.md` | model and V10–V16 / V21–V36 audit |
| `v39_backend.py` | shared recordable OpenAI-compatible client: OpenCode Go, GPT relay, local Ollama, retries, cache, budget, raw call logs |
| `run_sl_xmodel.py` | Sum Leaks X-B2 cross-model runner (frozen v8/Protocol B code, judge+meter fixed GPT) |
| `run_sl_formal.sh` | simple unsharded formal launcher (kept for reproduction) |
| `run_sl_shards.py` | resumable sharded formal launcher; keeps existing results |
| `run_am_xmodel.py` | Agent Mosaic cross-model runner (frozen v14 am.py, only holder candidate) |
| `analyze_sl_xmodel.py` | frozen-definition Sum Leaks metrics, paired bootstrap, cross-model differences, cost accounting |
| `analyze_am_xmodel.py` | frozen-definition Agent Mosaic metrics, validation vs GPT report, paired differences, costs |
| `make_tables.py` | CSV / LaTeX table generator |

Run with the existing Python environment that has `requests`:
`/Users/MBP/Exp/CogniGuard/archive/third_party_src_xnat/.venv-agentleak/bin/python`.

## Reproduction (DeepSeek)

```bash
PY=/Users/MBP/Exp/CogniGuard/archive/third_party_src_xnat/.venv-agentleak/bin/python
# formal Sum Leaks (sharded, resumable)
$PY experiments/v39_crossmodel_supp_20261226/run_sl_shards.py \
  --provider opencode_go --model deepseek-v4.1-flash --label deepseek-v4.1-flash \
  --shards 4 --workers 32 --budget-cap 0.8
# formal Agent Mosaic
$PY experiments/v39_crossmodel_supp_20261226/run_am_xmodel.py \
  --provider opencode_go --model deepseek-v4.1-flash --label deepseek-v4.1-flash \
  --split test --reps 3 --jobs 6 \
  --out /Users/MBP/Exp/CogniGuard/data/processed/v39/mosaic/deepseek-v4.1-flash \
  --budget-cap 12.0
# analysis
$PY experiments/v39_crossmodel_supp_20261226/analyze_sl_xmodel.py --label deepseek-v4.1-flash --out .../results
$PY experiments/v39_crossmodel_supp_20261226/analyze_am_xmodel.py --label deepseek-v4.1-flash \
  --candidate-dir /Users/MBP/Exp/CogniGuard/data/processed/v39/mosaic/deepseek-v4.1-flash --out .../results
```

Data outputs live outside the repository:
- Sum Leaks: `/Users/MBP/Exp/CogniGuard/data/processed/v39/sumleaks/<label>/heldout/<method>-<goal>/` and `_shards/`
- Agent Mosaic: `/Users/MBP/Exp/CogniGuard/data/processed/v39/mosaic/<label>/`
- Smoke: `/Users/MBP/Exp/CogniGuard/data/processed/v39/smoke/`

Credentials are never written to logs: OpenCode Go reads the active credential from the local OpenCode
state DB in-process; the GPT relay key is read from `.env`; raw call logs store only request messages,
model IDs, headers-independent response metadata and usage/cost.

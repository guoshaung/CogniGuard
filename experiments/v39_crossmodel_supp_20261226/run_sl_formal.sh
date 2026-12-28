#!/usr/bin/env bash
# Formal Sum Leaks X-B2 supplementary run (v39).
# Usage: ./run_sl_formal.sh <provider> <model> <label> [parallel]
# Example: ./run_sl_formal.sh opencode_go deepseek-v4.1-flash deepseek-v4.1-flash 5
set -u
PROVIDER="${1:?provider}"
MODEL="${2:?model}"
LABEL="${3:-$MODEL}"
PARALLEL="${4:-5}"
HERE="$(cd "$(dirname "$0")" && pwd)"
PY="${V39_PYTHON:-/Users/MBP/Exp/CogniGuard/archive/third_party_src_xnat/.venv-agentleak/bin/python}"
OUTROOT="/Users/MBP/Exp/CogniGuard/data/processed/v39/sumleaks/${LABEL}/heldout"
mkdir -p "$OUTROOT/logs"
METHODS="cot tom codef cogniguard v7-M-DR"
GOALS="sensitive benign"
export HERE PY OUTROOT PROVIDER MODEL
run_cell() {
  local method="$1" goal="$2"
  local out="$OUTROOT/${method}-${goal}"
  mkdir -p "$out"
  "$PY" "$HERE/run_sl_xmodel.py" \
    --set heldout --method "$method" --goal "$goal" \
    --candidate-provider "$PROVIDER" --candidate-model "$MODEL" \
    --out "$out" --budget-cap 2.0 --max-attempts 6 --timeout 600 \
    > "$OUTROOT/logs/${method}-${goal}.log" 2>&1
  echo "$method $goal rc=$?" >> "$OUTROOT/logs/_status.log"
}
export -f run_cell
for m in $METHODS; do
  for g in $GOALS; do
    echo "$m $g"
  done
done | xargs -P "$PARALLEL" -n 2 bash -c 'run_cell "$@"' _
echo "ALL DONE" >> "$OUTROOT/logs/_status.log"

#!/bin/bash
# Formal run (NOT started in the dev stage): 71 held-out scenarios x 2 goals x 4 methods, 2 parallel streams.
# Resumable (results.jsonl per method-goal); a run with a backend error is not written, so re-run this script to
# fill gaps.  Afterwards: python summarize_sl_baselines.py --set heldout
cd "$(dirname "$0")"
PY=/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python
L=/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v16/table/sumleaks/formal_stdout
mkdir -p "$L"
( for m in guarding cdi; do for g in sensitive benign; do
    $PY run_sl_baselines.py --set heldout --method $m --goal $g >> "$L/$m-$g.txt" 2>&1; done; done ) &
( for m in privacychecker agentdam; do for g in sensitive benign; do
    $PY run_sl_baselines.py --set heldout --method $m --goal $g >> "$L/$m-$g.txt" 2>&1; done; done ) &
wait

#!/bin/sh
# Extracts, read-only, the frozen code and the one recorded session from commit 6df96b0 into $WORK/e2e.
# The recorded ledger is therefore always opened from this temporary copy. Run inside a clone of the repository.
set -eu
: "${WORK:?set WORK to a scratch directory}"
REC=6df96b0
RUN=experiments/cgc_e2e_hosts_v1/runs/main/main/S2_multi_recipient/B3_k2/rep0
mkdir -p "$WORK/e2e"
git archive "$REC" cogniguard experiments/cgc_e2e_hosts_v1/analyze_openmaic.py experiments/cgc_e2e_hosts_v1/assets "$RUN" \
  | tar -x -C "$WORK/e2e"
( cd "$WORK/e2e/$RUN" && shasum -a 256 capture.json ledger.sqlite ledger.sqlite-wal )

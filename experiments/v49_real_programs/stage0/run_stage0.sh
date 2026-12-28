#!/bin/sh
# Stage 0 isolated execution. DATA_DIR = unpacked Refactory data/ (read-only), OUT_DIR = local results dir.
# Container: no network, user nobody, read-only root, tmpfs scratch, all capabilities dropped, no new privileges,
# memory/CPU/pid caps. One container per question, run in parallel.
set -eu
: "${DATA_DIR:?}" "${OUT_DIR:?}"
IMAGE=${IMAGE:-yuxi-sandbox:0.8.1.beta2}
HERE=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$OUT_DIR"; chmod 777 "$OUT_DIR"
for q in 1 2 3 4 5; do
  docker run --rm --network none --user 65534:65534 --read-only --tmpfs /tmp:rw,size=256m,mode=1777 \
    --cap-drop ALL --security-opt no-new-privileges --memory 1g --memory-swap 1g --cpus 1 --pids-limit 64 \
    -e PYTHONHASHSEED=0 -e PYTHONDONTWRITEBYTECODE=1 -e ONLY_Q=$q \
    -v "$DATA_DIR":/data:ro -v "$OUT_DIR":/out:rw -v "$HERE/sandbox_run.py":/run/sandbox_run.py:ro \
    --entrypoint python3 "$IMAGE" -I /run/sandbox_run.py > "$OUT_DIR/log_q$q.txt" 2>&1 &
done
wait

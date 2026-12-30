#!/bin/sh
# Isolated recheck. Env: TREE = IntroClass tree, WORK_DIR = raw output dir, IMAGE = LOCAL image with a C compiler.
# --pull never: this script never downloads an image. Student code is compiled and run only inside the container.
set -eu
: "${TREE:?}" "${WORK_DIR:?}" "${IMAGE:?}"
HERE=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$WORK_DIR"
[ -d "$WORK_DIR/sample" ] || python3 -I "$HERE/prepare_sample.py"
docker image inspect --format '{{.Id}} {{.Architecture}} {{json .RepoDigests}}' "$IMAGE" > "$WORK_DIR/image.txt"
docker run --rm --init --pull never --network none --user 65534:65534 --read-only \
  --tmpfs /tmp:rw,exec,size=256m,mode=1777 --cap-drop ALL --security-opt no-new-privileges \
  --memory 1g --memory-swap 1g --cpus 2 --pids-limit 64 \
  -e CFLAGS="${CFLAGS:--O0 -w}" -e LIMIT=5 -e CAP=65536 \
  -v "$WORK_DIR/sample":/sample:ro -v "$HERE/in_container.sh":/run/in_container.sh:ro \
  --entrypoint /bin/sh "$IMAGE" /run/in_container.sh > "$WORK_DIR/raw_results.txt" 2> "$WORK_DIR/container_stderr.txt"
PYTHONDONTWRITEBYTECODE=1 python3 "$HERE/compare.py" run

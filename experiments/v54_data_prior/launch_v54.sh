#!/bin/sh
# usage: launch_v54.sh <dev|formal> <n_main_workers> <n_curve_workers>
# environment: PY (python), V49_BANK, V54_RAW (outside the repository).
# Every worker is a single-threaded process at the lowest priority.  Logs are appended; the script waits for all
# workers and exits non-zero if any of them failed.  Formal runs are started only through this script: it refuses
# to start when an earlier formal worker stopped on the module check of the runner (a module outside the freeze
# manifest was imported; the unit computed with it was not written; PREREG_V54.md section 11), or when this
# interpreter's python / numpy / scipy differ from the versions recorded at the freeze.
set -eu
stage=$1; nm=$2; nc=$3
case "$stage" in dev|formal) ;; *) echo "stage must be dev or formal" >&2; exit 2;; esac
here=$(cd "$(dirname "$0")" && pwd)
logs="$V54_RAW/$stage/logs"
mkdir -p "$logs"
if [ "$stage" = formal ]; then
  if grep -qs "not in the freeze manifest" "$logs"/*.log; then
    echo "a formal worker stopped on the module check; the author decides before any restart (PREREG section 11)" >&2
    exit 2
  fi
  "$PY" -B -c '
import json, platform, sys
import numpy, scipy
env = json.load(open(sys.argv[1])).get("env") or {}
now = {"python": platform.python_version(), "numpy": numpy.__version__, "scipy": scipy.__version__}
sys.exit(0 if env == now else "interpreter %s differs from the freeze %s" % (now, env))
' "$here/FREEZE_MANIFEST_V54.json" || exit 2
fi
pids=""
start() {  # part worker n_workers
  log="$logs/$1_w$2.log"
  echo "=== start $(date '+%Y-%m-%d %H:%M:%S') $stage $1 worker $2 of $3" >> "$log"
  nice -n 19 "$PY" -B "$here/run_v54.py" "$stage" "$1" "$2" "$3" >> "$log" 2>&1 &
  pids="$pids $!:$1_w$2"
  echo "$!" > "$logs/$1_w$2.pid"
}
k=0; while [ "$k" -lt "$nm" ]; do start main "$k" "$nm"; k=$((k + 1)); done
k=0; while [ "$k" -lt "$nc" ]; do start curve "$k" "$nc"; k=$((k + 1)); done
bad=0
for e in $pids; do
  pid=${e%%:*}; name=${e#*:}
  if wait "$pid"; then echo "=== ok $(date '+%Y-%m-%d %H:%M:%S')" >> "$logs/$name.log"
  else echo "=== FAILED $(date '+%Y-%m-%d %H:%M:%S')" >> "$logs/$name.log"; echo "worker $name failed" >&2; bad=1; fi
done
exit "$bad"

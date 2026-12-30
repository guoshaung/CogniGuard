#!/bin/sh
# Runs INSIDE the container. Needs sh, a C compiler and GNU coreutils (busybox timeout leaves watchers behind
# that exhaust the pid limit). Results go to stdout, one line each:
#   ENV key value | COMPILE id rc base64(stderr) | RUN id suite test rc base64(stdout, capped)
# Exit code 124 (or 143/137) of a RUN line means the wall-clock limit was hit; 153 the output size limit.
CC=$(command -v gcc || command -v clang || command -v cc || command -v tcc) || { echo "ENV error no_compiler"; exit 3; }
timeout --version 2>/dev/null | grep -q GNU || { echo "ENV error no_gnu_timeout"; exit 4; }
CFLAGS=${CFLAGS:--O0 -w}
LIMIT=${LIMIT:-5}
CAP=${CAP:-65536}
b64() { base64 | tr -d '\n'; }
echo "ENV compiler $CC"
echo "ENV version $("$CC" --version 2>&1 | head -n 1)"
echo "ENV arch $(uname -m)"
echo "ENV cflags $CFLAGS -lm"
for d in /sample/p*; do
  id=${d##*/}; prob=$(cat "$d/problem")
  "$CC" $CFLAGS -o "/tmp/$id" "$d/prog.c" -lm 2> "/tmp/$id.err"; rc=$?
  echo "COMPILE $id $rc $(head -c 4096 "/tmp/$id.err" | b64)"
  [ "$rc" = 0 ] || continue
  for suite in blackbox whitebox; do
    for f in /sample/tests/"$prob"/$suite/*.in; do
      t=${f##*/}; t=${t%.in}
      # ulimit -f stops runaway output.
      rm -f /tmp/out
      ( ulimit -c 0; ulimit -f 256; exec timeout "$LIMIT" "/tmp/$id" < "$f" > /tmp/out 2> /dev/null ); rc=$?
      echo "RUN $id $suite $t $rc $(head -c "$CAP" /tmp/out | b64)"
    done
  done
done
echo "ENV done 1"

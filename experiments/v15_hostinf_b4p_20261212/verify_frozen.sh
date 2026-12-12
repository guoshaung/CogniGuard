#!/bin/bash
# Verify every frozen hash of X-HOSTINF (PREREG_HOSTINF.sha256); HOST: entries resolve to the host checkout.
cd "$(dirname "$0")/../.." || exit 2
bad=0
while read -r h f; do
  p="$f"; [[ "$f" == HOST:* ]] && p="/Users/MBP/Exp/hosts/${f#HOST:}"
  g=$(shasum -a 256 "$p" | cut -d' ' -f1)
  if [[ "$g" == "$h" ]]; then echo "OK   $f"; else echo "DIFF $f"; bad=1; fi
done < experiments/v9_host_infer_20261208/PREREG_HOSTINF.sha256
exit $bad

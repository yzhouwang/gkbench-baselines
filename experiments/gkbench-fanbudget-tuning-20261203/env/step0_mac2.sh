#!/usr/bin/env bash
# Step 0 on the Mac, resumed 22:42 in a new file under a code snapshot (the first file, 59 rows, stays valid).
set -eu
here=$(cd "$(dirname "$0")" && pwd -P); repo=$(cd "$here/.." && pwd -P)
cd "$repo"
./env/mac.sh <workspace>/fanbudget-tuning-20261203/out/snap/124c967cfb23/fbtune/play.py units/e2.json out/step0/control-mac2.jsonl.gz --settings control --rr-max 256 \
  --workers 10 --recycle 10 --reverse --cache out/cache/mac.sqlite --peer-file out/step0/control-mac2.jsonl.gz.peer \
  > out/step0/control-mac2.log 2>&1
echo "chain done $(date +%T)"

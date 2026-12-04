#!/usr/bin/env bash
# Step 0 on the Mac: the parity sample (control on rr < 7, no cache), then the control on rr < 256 with the decision
# cache, in reverse, sharing jobs with the workstation (env/peer_sync.sh runs beside it). 10 workers, nice 10.
set -eu
here=$(cd "$(dirname "$0")" && pwd -P); repo=$(cd "$here/.." && pwd -P)
cd "$repo"
mkdir -p out/step0 out/cache
./env/mac.sh play.py units/e2.json out/step0/parity-mac.jsonl.gz --settings control --rr-max 7 --workers 10 \
  --recycle 10 > out/step0/parity-mac.log 2>&1
./env/mac.sh play.py units/e2.json out/step0/control-mac.jsonl.gz --settings control --rr-max 256 --workers 10 \
  --recycle 10 --reverse --cache out/cache/mac.sqlite --peer-file out/step0/control-mac.jsonl.gz.peer \
  > out/step0/control-mac.log 2>&1
echo "chain done $(date +%T)"

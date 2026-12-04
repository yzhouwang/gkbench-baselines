#!/usr/bin/env bash
# Step 0 on the workstation: the parity sample (control on rr < 7, no cache), then the control on rr < 256 with the
# decision cache, sharing jobs with the Mac (forward). Run from the repo on the workstation, detached:
#   setsid nohup env/step0_ws.sh > out/step0/ws-chain.log 2>&1 < /dev/null &
set -eu
cd "$HOME/ghl/fanbudget-tuning-20261203"
mkdir -p out/step0 out/cache
cpus=0,2,4,6,8,10,12,14,16-31
taskset -c $cpus ./env/ws.sh play.py units/e2.json out/step0/parity-ws.jsonl.gz --settings control --rr-max 7 \
  --workers 24 --recycle 10 > out/step0/parity-ws.log 2>&1
taskset -c $cpus ./env/ws.sh play.py units/e2.json out/step0/control-ws.jsonl.gz --settings control --rr-max 256 \
  --workers 24 --recycle 10 --cache out/cache/ws.sqlite --peer-file out/step0/control-ws.jsonl.gz.peer \
  > out/step0/control-ws.log 2>&1
echo "chain done $(date +%T)"

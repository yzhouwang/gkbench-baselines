#!/usr/bin/env bash
# On the workstation, detached, once the audit A1 ends (PLAN.md §7 and §9; both diagnostic, no bar):
#   1. the audit summary (pipeline/audit_summary.py: A1 and A2 by collection, A2 by legal moves; 2.2's recall on the A1
#      screens from its ONNX), one thread;
#   2. the learning-curve check: train/choose.py on the half-data checkpoints (validation recall2 of each half-data
#      candidate; the report quotes z1-e1, the chosen setting), 6 threads on the CPUs A1 used.
# E2 keeps its 24 workers throughout. Ends with "DONE after_a1_ws"; log out/after-a1.log.
#   setsid nohup env/after_a1_ws.sh SHA22 > out/after-a1.log 2>&1 < /dev/null &
set -eu
sha=$1
repo=$HOME/ghl/uinet22-20261203
cd "$repo"
models=$HOME/ghl/uinet22-models
fin=$repo/out/labels-final
say() { echo "$(date '+%F %T') $*"; }

until grep -q '^DONE' out/audit/a1.log 2>/dev/null; do sleep 30; done
grep '^DONE' out/audit/a1.log
say "A1 done"

taskset -c 0 ./env/ws.sh audit_summary.py "$repo/out/audit/a1.jsonl.gz" "$repo/out/audit/a2.jsonl.gz" \
  "$fin/labels-val.jsonl.gz" "$fin/labels-train.jsonl.gz" "$repo/out/audit/summary.json" \
  "$models/v22/uinet22.onnx=$sha"
say "audit summary done"

UINET22_THREADS=6 taskset -c 0,2,4,6,8,10 ./env/ws_train.sh train/choose.py "$fin/labels-val.jsonl.gz" \
  "$repo/out/choose-half.json" "$models/v21" "$models/v22-half-ckpt" > out/choose-half.log 2>&1
say "half-data choice done"
echo "DONE after_a1_ws"

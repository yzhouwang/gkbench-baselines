#!/usr/bin/env bash
# The workstation chain's tail after 17:44 (env/after_dcopy_ws.sh stopped when nine runs at once ran out of CUDA
# memory): the nine runs in lanes (train/train_d_lanes.sh), then the choice (train/choose_d.py), appending to the same
# log the Mac's chain waits on (out/dcopy-final/after.log, "DONE after_dcopy_ws"). Reads no game score.
#   setsid nohup env/after_train_ws.sh >> out/dcopy-final/after.log 2>&1 < /dev/null &
set -eu
cd "$HOME/ghl/uinet22-20261203"
R=$PWD
fin=$R/out/dcopy-final
say() { echo "$(date '+%F %T') $*"; }
say "restart of training in lanes"
train/train_d_lanes.sh "$fin/train.jsonl.zst" "$HOME/ghl/uinet22-models/pilot-ckpt"
say "trained"
UINET22_THREADS=4 taskset -c 18-21 env/ws_train.sh train/choose_d.py "$fin/choose.json" "$HOME/ghl/uinet22-models/v21" \
  "$HOME/ghl/uinet22-models/pilot-ckpt" out/dcopy/d.jsonl.gz out/dcopy-mac/d.jsonl.gz
say "chosen"
echo "DONE after_dcopy_ws"

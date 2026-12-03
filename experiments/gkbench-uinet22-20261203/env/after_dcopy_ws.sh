#!/usr/bin/env bash
# Workstation chain after the pilot's labels (PILOT.md §2-§4): wait for out/dcopy-mac/FINAL (written by
# env/after_dcopy_mac.sh once both label runs are DONE and the Mac's last rows are here), convert (the workstation's
# rows first: its row kept for a unit both played), train the nine arms (train/train_d.sh), then choose
# (train/choose_d.py). Ends with "DONE after_dcopy_ws". Reads no game score.
#   setsid nohup env/after_dcopy_ws.sh > out/dcopy-final/after.log 2>&1 < /dev/null &
set -eu
cd "$HOME/ghl/uinet22-20261203"
R=$PWD
fin=$R/out/dcopy-final
mkdir -p "$fin"
say() { echo "$(date '+%F %T') $*"; }
say "waiting for out/dcopy-mac/FINAL"
until [ -f out/dcopy-mac/FINAL ]; do sleep 30; done
grep '^DONE' out/dcopy/d.log
for s in train val; do
  taskset -c 1 env/ws_train.sh train/to_zst_d.py "$fin/$s.jsonl.zst" --split "$s" out/dcopy/d.jsonl.gz out/dcopy-mac/d.jsonl.gz
done
sha256sum out/dcopy/d.jsonl.gz out/dcopy-mac/d.jsonl.gz "$fin"/*.jsonl.zst > "$fin/sha256.txt"
say "converted"
train/train_d.sh "$fin/train.jsonl.zst" "$HOME/ghl/uinet22-models/pilot-ckpt"
say "trained"
UINET22_THREADS=4 taskset -c 18-21 env/ws_train.sh train/choose_d.py "$fin/choose.json" "$HOME/ghl/uinet22-models/v21" \
  "$HOME/ghl/uinet22-models/pilot-ckpt" out/dcopy/d.jsonl.gz out/dcopy-mac/d.jsonl.gz
say "chosen"
echo "DONE after_dcopy_ws"

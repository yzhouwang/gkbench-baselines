#!/usr/bin/env bash
# The steps after the labels, on the workstation alone (the user, 2026-12-03 ~08:45: "I'll leave soon, so move all
# jobs to the workstation"; asked about installing onnx here, the user chose "No install; stop before export"):
#   1. wait for the label run's DONE line (the Mac's run was stopped at 08:45; its 778 rows are in out/labels-mac);
#   2. split by unit split (workstation file first; every unit present or listed as refused);
#   3. training files: all train units, and half of them (learning-curve check, PLAN.md §9);
#   4. encoder parity on every validation screen (stops the chain on a failure);
#   5. the audits A1 (12 threads) and A2 (11 threads), each with the watchdog at 3,000 MiB and the memory throttle;
#   6. the six fine-tuning runs on the GPU (CPU 20, CUDA memory capped at 2.5 GiB; the TTS keeps running);
#   7. the candidate choice and temperature (train/choose.py, PLAN.md §5 steps 1-3);
#   8. unless the choice is "stop": the chosen Z retrained on half the training units to the chosen epoch.
# It stops there: the ONNX export (no onnx package here) and the evaluation wait for the Mac.
# Run on the workstation from the repo, detached; it ends with "DONE after_labels_ws".
set -eu -o pipefail
repo="$HOME/ghl/uinet22-20261203"
cd "$repo"
models="$HOME/ghl/uinet22-models"
M="$models/v21"
fin="$repo/out/labels-final"
mkdir -p "$fin" out/audit
say() { echo "$(date '+%F %T') $*"; }

until grep -q '^DONE' out/labels/labels.log 2>/dev/null; do sleep 60; done
say "label run done"; grep '^DONE' out/labels/labels.log

failed=out/labels/labels.jsonl.gz.failed,out/labels-mac/labels.jsonl.gz.failed
./env/ws.sh split_labels.py "$repo/out/labels/labels.jsonl.gz,$repo/out/labels-mac/labels.jsonl.gz" "$fin" \
  --units "$repo/units/val.json,$repo/units/evalr.json,$repo/units/train.json" --failed "$failed"
say "split done"

./env/ws_train.sh train/to_zst.py "$fin/train.jsonl.zst" --split train "$fin/labels-train.jsonl.gz"
./env/ws_train.sh train/to_zst.py "$fin/train-half.jsonl.zst" --split train --half "$fin/labels-train.jsonl.gz"
(cd "$repo" && sha256sum out/labels-final/*.jsonl.gz out/labels-final/*.zst) > "$fin/sha256.txt"
cat "$fin/sha256.txt"

UINET22_THREADS=4 taskset -c 20,21,22,23 ./env/ws_train.sh train/parity.py "$M" "$fin/labels-val.jsonl.gz" \
  | tee "$fin/parity-val.json"
say "parity passed"

cont="$M/m0-G3a.onnx"
csha=bfa647bbe664b401cf98381dc7dd1d370b1e5945850cc66f2c553e192a1fdfdf
setsid nohup ./env/supervise.sh 3000 0 0,2,4,6,8,10,12,14,16,17,18,19 out/audit/a1.log \
  audit_labels.py a1 "$fin/labels-val.jsonl.gz" "$repo/out/audit/a1.jsonl.gz" --workers 12 --recycle 1 \
  > /dev/null 2>&1 < /dev/null &
setsid nohup ./env/supervise.sh 3000 0 21-31 out/audit/a2.log \
  audit_labels.py a2 "$fin/labels-train.jsonl.gz" "$repo/out/audit/a2.jsonl.gz" --workers 11 --recycle 1 \
  --continuation "$cont" --continuation-sha "$csha" > /dev/null 2>&1 < /dev/null &
sleep 10
setsid nohup ./env/throttle.sh 14000 20000 4 out/audit/a1.log.supervise > /dev/null 2>&1 < /dev/null &
setsid nohup ./env/throttle.sh 14000 20000 4 out/audit/a2.log.supervise > /dev/null 2>&1 < /dev/null &
sleep 2
cat out/audit/a1.log.supervise out/audit/a2.log.supervise
say "audits started"

export UINET22_MODELS="$M" UINET22_DEVICE=cuda UINET22_TRAIN="$repo/env/ws_train.sh $repo/train/cuda_cap.py 2.5"
taskset -c 20 train/train_all.sh "$fin/train.jsonl.zst" "$models/v22-ckpt"
say "training done"

UINET22_THREADS=4 taskset -c 20,21,22,23 ./env/ws_train.sh train/choose.py "$fin/labels-val.jsonl.gz" \
  "$repo/out/choose.json" "$M" "$models/v22-ckpt" | tee out/choose.log
say "choice done"

read -r decision chosen <<<"$(python3 -c "
import json; d = json.load(open('$repo/out/choose.json')); print(d['decision'].split(':')[0].split()[0], d['chosen'])")"
if [ "$decision" != "stop" ]; then
  z=${chosen%%-*}; z=${z#z}; e=${chosen##*-e}
  say "learning-curve check: Z=$z, $e epochs, half the training units"
  UINET22_EPOCHS=$e taskset -c 20 train/train_all.sh "$fin/train-half.jsonl.zst" "$models/v22-half-ckpt" "$z"
  say "half training done"
else
  say "choice says stop: no half training"
fi
echo "DONE after_labels_ws"

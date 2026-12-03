#!/usr/bin/env bash
# The steps after the labels on the workstation, second version (replaces env/after_labels_ws.sh before it did any
# work). The user, 2026-12-03 ~09:58: no Colab ("Keep it off Colab"), no VRAM cap, "go as fast as you can", and
# "Stop the TTS for training". So:
#   1. wait for the label run's DONE line; the Mac's rows arrive in out/labels-mac before its keys (env/peer_sync.sh);
#   2. split (retried for up to 15 min if a Mac row is still on its way), training files (all, half), sha256;
#   3. encoder parity on every validation screen (12 threads; stops the chain on a failure, before the TTS is touched);
#   4. the audits A1 and A2 (6 workers each, watchdog at 3,000 MiB and the memory throttle);
#   5. stop the drama 3 TTS (control.py stop tts; GPU memory before and after logged);
#   6. the six full-data runs at once on the GPU (CPUs 20-25);
#   7. the choice and temperature (CPUs 26-31) while the six half-data runs (both Z, every epoch kept, CPUs 20-25)
#      train for the learning-curve check;
#   8. log that the GPU is free: the user restarts the TTS (control.py start-tts --confirm-load-drama3).
# The ONNX export (no onnx package here, the user's choice) and the evaluation follow from the Mac.
set -eu -o pipefail
repo="$HOME/ghl/uinet22-20261203"
cd "$repo"
models="$HOME/ghl/uinet22-models"
M="$models/v21"
fin="$repo/out/labels-final"
ctl="$HOME/eidolon-sc/deploy/private-5090/control.py"
mkdir -p "$fin" out/audit
say() { echo "$(date '+%F %T') $*"; }
gpu() { nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader; }

until grep -q '^DONE' out/labels/labels.log 2>/dev/null; do sleep 30; done
say "label run done"; grep '^DONE' out/labels/labels.log

failed=out/labels/labels.jsonl.gz.failed,out/labels-mac/labels.jsonl.gz.failed
for try in $(seq 15); do
  if ./env/ws.sh split_labels.py "$repo/out/labels/labels.jsonl.gz,$repo/out/labels-mac/labels.jsonl.gz" "$fin" \
       --units "$repo/units/val.json,$repo/units/evalr.json,$repo/units/train.json" --failed "$failed"; then
    break
  fi
  [ "$try" = 15 ] && { say "split still incomplete after 15 tries"; exit 1; }
  say "split try $try incomplete; retrying in 60 s"; sleep 60
done
say "split done"

./env/ws_train.sh train/to_zst.py "$fin/train.jsonl.zst" --split train "$fin/labels-train.jsonl.gz"
./env/ws_train.sh train/to_zst.py "$fin/train-half.jsonl.zst" --split train --half "$fin/labels-train.jsonl.gz"
(cd "$repo" && sha256sum out/labels-final/*.jsonl.gz out/labels-final/*.zst) > "$fin/sha256.txt"
cat "$fin/sha256.txt"

UINET22_THREADS=12 taskset -c 20-31 ./env/ws_train.sh train/parity.py "$M" "$fin/labels-val.jsonl.gz" \
  | tee "$fin/parity-val.json"
say "parity passed"

cont="$M/m0-G3a.onnx"
csha=bfa647bbe664b401cf98381dc7dd1d370b1e5945850cc66f2c553e192a1fdfdf
setsid nohup ./env/supervise.sh 3000 0 0,2,4,6,8,10 out/audit/a1.log \
  audit_labels.py a1 "$fin/labels-val.jsonl.gz" "$repo/out/audit/a1.jsonl.gz" --workers 6 --recycle 1 \
  > /dev/null 2>&1 < /dev/null &
setsid nohup ./env/supervise.sh 3000 0 12,14,16,17,18,19 out/audit/a2.log \
  audit_labels.py a2 "$fin/labels-train.jsonl.gz" "$repo/out/audit/a2.jsonl.gz" --workers 6 --recycle 1 \
  --continuation "$cont" --continuation-sha "$csha" > /dev/null 2>&1 < /dev/null &
sleep 10
setsid nohup ./env/throttle.sh 14000 20000 4 out/audit/a1.log.supervise > /dev/null 2>&1 < /dev/null &
setsid nohup ./env/throttle.sh 14000 20000 4 out/audit/a2.log.supervise > /dev/null 2>&1 < /dev/null &
sleep 2
cat out/audit/a1.log.supervise out/audit/a2.log.supervise
say "audits started"

say "GPU before the TTS stop: $(gpu)"
python3 "$ctl" stop tts
sleep 5
say "TTS stopped; GPU: $(gpu)"

train/train_par.sh "$fin/train.jsonl.zst" "$models/v22-ckpt" "20 21 22 23 24 25" 1 2
say "full-data training done; GPU: $(gpu)"

train/train_par.sh "$fin/train-half.jsonl.zst" "$models/v22-half-ckpt" "20 21 22 23 24 25" 1 2 > out/half-train.log 2>&1 &
half=$!
UINET22_THREADS=6 taskset -c 26-31 ./env/ws_train.sh train/choose.py "$fin/labels-val.jsonl.gz" \
  "$repo/out/choose.json" "$M" "$models/v22-ckpt" | tee out/choose.log
say "choice done"
wait "$half"; cat out/half-train.log
say "half-data training done; GPU: $(gpu)"
say "GPU free: the TTS can be restarted (python3 $ctl start-tts --confirm-load-drama3)"
echo "DONE after_labels_ws2"

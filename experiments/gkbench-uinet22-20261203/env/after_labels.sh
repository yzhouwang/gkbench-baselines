#!/usr/bin/env bash
# The steps after the label runs (PLAN.md §3-§4, §7), chained so nothing waits on a person:
#   1. wait for both machines' DONE lines;
#   2. fetch the workstation's rows and refused units;
#   3. split by unit split (workstation file first; every unit present or listed as refused);
#   4. training files: all train units, and half of them for the learning-curve check (§9);
#   5. encoder parity on every validation screen (stops the chain on a failure);
#   6. the audits A1 and A2 on the workstation (12 threads each, watchdog at 3,000 MiB and the memory throttle);
#   7. the six fine-tuning runs on the Mac (train/train_all.sh).
# Run on the Mac from the repo, detached; it ends with "DONE after_labels". Logs go to out/labels-final/after.log.
#   env/after_labels.sh
set -eu
repo=$(cd "$(dirname "$0")/.." && pwd -P)
cd "$repo"
models=$(cd "$repo/.." && pwd -P)/uinet22-models
ws=(ssh -o HostKeyAlias=<workstation> -o ServerAliveInterval=30 -i "<ssh key>" <user>@<workstation>)
fin=out/labels-final
mkdir -p "$fin" out/labels-ws
say() { echo "$(date '+%F %T') $*"; }

until grep -q '^DONE' out/labels-mac/labels.log 2>/dev/null \
      && "${ws[@]}" "grep -q '^DONE' ~/ghl/uinet22-20261203/out/labels/labels.log" 2>/dev/null; do
  sleep 60
done
say "both label runs done"
grep '^DONE' out/labels-mac/labels.log
"${ws[@]}" "grep '^DONE' ~/ghl/uinet22-20261203/out/labels/labels.log"

scp -q -o HostKeyAlias=<workstation> -i "<ssh key>" \
  "<user>@<workstation>:ghl/uinet22-20261203/out/labels/labels.jsonl.gz*" out/labels-ws/
ls -la out/labels-ws/
failed=out/labels-mac/labels.jsonl.gz.failed
[ -f out/labels-ws/labels.jsonl.gz.failed ] && failed="out/labels-ws/labels.jsonl.gz.failed,$failed"
env/mac.sh split_labels.py out/labels-ws/labels.jsonl.gz,out/labels-mac/labels.jsonl.gz "$fin" \
  --units units/val.json,units/evalr.json,units/train.json --failed "$failed"
say "split done"

/opt/anaconda3/bin/python3 train/to_zst.py "$fin/train.jsonl.zst" --split train "$fin/labels-train.jsonl.gz"
/opt/anaconda3/bin/python3 train/to_zst.py "$fin/train-half.jsonl.zst" --split train --half "$fin/labels-train.jsonl.gz"
shasum -a 256 "$fin"/*.jsonl.gz "$fin"/*.zst > "$fin/sha256.txt"
cat "$fin/sha256.txt"

train/env.sh train/parity.py "$models/v21" "$fin/labels-val.jsonl.gz" | tee "$fin/parity-val.json"
say "parity passed"

"${ws[@]}" "mkdir -p ~/ghl/uinet22-20261203/out/labels-final ~/ghl/uinet22-20261203/out/audit"
rsync -a -e "ssh -o HostKeyAlias=<workstation> -i <ssh key>" \
  "$fin/labels-val.jsonl.gz" "$fin/labels-train.jsonl.gz" "$fin/sha256.txt" \
  <user>@<workstation>:ghl/uinet22-20261203/out/labels-final/
"${ws[@]}" 'bash -s' <<'EOF'
set -eu
cd ~/ghl/uinet22-20261203
sha256sum -c --ignore-missing out/labels-final/sha256.txt
cont=$HOME/ghl/uinet22-models/v21/m0-G3a.onnx
csha=bfa647bbe664b401cf98381dc7dd1d370b1e5945850cc66f2c553e192a1fdfdf
setsid nohup ./env/supervise.sh 3000 0 0,2,4,6,8,10,12,14,16,17,18,19 out/audit/a1.log \
  audit_labels.py a1 out/labels-final/labels-val.jsonl.gz out/audit/a1.jsonl.gz --workers 12 --recycle 1 \
  > /dev/null 2>&1 < /dev/null &
setsid nohup ./env/supervise.sh 3000 0 20-31 out/audit/a2.log \
  audit_labels.py a2 out/labels-final/labels-train.jsonl.gz out/audit/a2.jsonl.gz --workers 12 --recycle 1 \
  --continuation "$cont" --continuation-sha "$csha" > /dev/null 2>&1 < /dev/null &
sleep 5
setsid nohup ./env/throttle.sh 14000 20000 4 out/audit/a1.log.supervise > /dev/null 2>&1 < /dev/null &
setsid nohup ./env/throttle.sh 14000 20000 4 out/audit/a2.log.supervise > /dev/null 2>&1 < /dev/null &
sleep 2
cat out/audit/a1.log.supervise out/audit/a2.log.supervise
EOF
say "audits started on the workstation"

train/train_all.sh "$fin/train.jsonl.zst" "$models/v22-ckpt"
say "training done"
echo "DONE after_labels"

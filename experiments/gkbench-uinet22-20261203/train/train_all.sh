#!/usr/bin/env bash
# PLAN.md §4: six fine-tuning runs (gate Z in {1, 2} x members 0-2), each 4 epochs with every epoch saved.
#   train/train_all.sh TRAIN.jsonl.zst CKDIR [Z ...]
# Run on the Mac (MPS). Logs to CKDIR/z{Z}-m{i}.log; the command lines are appended to CKDIR/commands.txt.
# On the workstation (from 2026-12-03 ~09:00, the Mac away) set UINET22_MODELS (2.1's recovered members),
# UINET22_DEVICE=cuda and UINET22_TRAIN (the trainer command, e.g. "env/ws_train.sh train/cuda_cap.py 2.5").
# UINET22_EPOCHS narrows the epochs and the Z list is the third argument (the learning-curve check: the chosen Z and
# epoch). The trainer changes the cwd: give absolute paths.
set -eu
labels=$1; ck=$2; shift 2
zs=${*:-1 2}
here=$(cd "$(dirname "$0")" && pwd -P)
M=${UINET22_MODELS:-<workspace>/uinet22-models/v21}
device=${UINET22_DEVICE:-mps}
trainer=${UINET22_TRAIN:-$here/env.sh -m uinet.train}
epochs=${UINET22_EPOCHS:-4}
names=(m0-G3a m1-G3b m2-G2)
mkdir -p "$ck"
for z in $zs; do
  for i in 0 1 2; do
    out="$ck/z$z-m$i.pt"
    if [ -f "$ck/z$z-m$i.e$epochs.pt" ]; then echo "skip $out (done)"; continue; fi
    cmd="$trainer $out $labels --size S --obs v2 --init $M/${names[$i]}.pt --teacher $M/m0-G3a.pt,$M/m1-G3b.pt,$M/m2-G2.pt --gate $z --epochs $epochs --lr 1e-4 --wd 0.01 --batch 256 --tau 0.01 --w-adv 1.0 --w-val 0.5 --device $device --val-frac 0 --save-epochs --value-target q --seed $((20261203 + i))"
    echo "$(date '+%F %T') $cmd" >> "$ck/commands.txt"
    $cmd > "$ck/z$z-m$i.log" 2>&1
    echo "$(date '+%T') done z$z m$i"
  done
done
echo "DONE train_all"

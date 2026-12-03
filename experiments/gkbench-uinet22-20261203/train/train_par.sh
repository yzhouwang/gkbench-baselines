#!/usr/bin/env bash
# PLAN.md §4's fine-tuning runs, in parallel on one GPU (the workstation, with the TTS stopped on the user's OK,
# 2026-12-03 ~09:58: to free the GPU for training): one process per (Z, member), each pinned to its own CPU, the same
# arguments and seeds as train/train_all.sh, no CUDA memory cap. Logs CKDIR/z{Z}-m{i}.log; commands to
# CKDIR/commands.txt. Fails if any run fails.
#   train/train_par.sh TRAIN.jsonl.zst CKDIR "CPU CPU ..." Z [Z ...]      (absolute paths: the trainer changes the cwd)
set -eu
labels=$1; ck=$2; read -r -a cpus <<<"$3"; shift 3
repo=$(cd "$(dirname "$0")/.." && pwd -P)
M=${UINET22_MODELS:-$HOME/ghl/uinet22-models/v21}
names=(m0-G3a m1-G3b m2-G2)
mkdir -p "$ck"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
k=0; pids=()
for z in "$@"; do
  for i in 0 1 2; do
    cpu=${cpus[$k]}; k=$((k + 1))
    cmd="$repo/env/ws_train.sh -m uinet.train $ck/z$z-m$i.pt $labels --size S --obs v2 --init $M/${names[$i]}.pt --teacher $M/m0-G3a.pt,$M/m1-G3b.pt,$M/m2-G2.pt --gate $z --epochs 4 --lr 1e-4 --wd 0.01 --batch 256 --tau 0.01 --w-adv 1.0 --w-val 0.5 --device cuda --val-frac 0 --save-epochs --value-target q --seed $((20261203 + i))"
    echo "$(date '+%F %T') cpu $cpu $cmd" >> "$ck/commands.txt"
    taskset -c "$cpu" $cmd > "$ck/z$z-m$i.log" 2>&1 &
    pids+=($!)
  done
done
fail=0
for p in "${pids[@]}"; do wait "$p" || fail=1; done
[ "$fail" = 0 ] || { echo "$(date '+%T') a training run failed (see $ck/*.log)"; exit 1; }
echo "$(date '+%T') DONE train_par $ck"

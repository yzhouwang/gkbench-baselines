#!/usr/bin/env bash
# PILOT.md §3: the nine size-pilot runs, in parallel on the workstation's GPU, one CPU each (the TTS stopped since
# 12:17). Logs CKDIR/ARM.log; command lines to CKDIR/commands.txt. Fails if any run fails.
#   train/train_d.sh TRAIN.jsonl.zst CKDIR        (on the workstation, from the repo; absolute paths)
set -eu
labels=$1; ck=$2
repo=$(cd "$(dirname "$0")/.." && pwd -P)
M=${UINET22_MODELS:-$HOME/ghl/uinet22-models/v21}
mkdir -p "$ck"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
common="--obs v2 --batch 256 --wd 0.01 --tau 0.01 --w-adv 1.0 --w-val 0.5 --value-target final --val-frac 0 --save-epochs --device cuda"
#      arm          size frac  epochs lr     seed      init
runs=("S0-f25       S    0.25  10     3e-4   20261203  -"
      "S0-f50       S    0.5   10     3e-4   20261203  -"
      "S0-f100      S    1     10     3e-4   20261203  -"
      "S0-f100-s2   S    1     10     3e-4   20261204  -"
      "M0-f25       M    0.25  10     3e-4   20261203  -"
      "M0-f50       M    0.5   10     3e-4   20261203  -"
      "M0-f100      M    1     10     3e-4   20261203  -"
      "M0-f100-s2   M    1     10     3e-4   20261204  -"
      "S21          S    1     4      1e-4   20261203  $M/m0-G3a.pt")
cpus=(0 2 4 6 8 10 12 14 16)
pids=(); k=0
for r in "${runs[@]}"; do
  read -r arm size frac ep lr seed init <<<"$r"
  extra=""; [ "$init" != "-" ] && extra="--init $init"
  cmd="$repo/env/ws_train.sh -m uinet.train $ck/$arm.pt $labels --size $size --train-frac $frac --epochs $ep --lr $lr --seed $seed $extra $common"
  echo "$(date '+%F %T') cpu ${cpus[$k]} $cmd" >> "$ck/commands.txt"
  taskset -c "${cpus[$k]}" $cmd > "$ck/$arm.log" 2>&1 &
  pids+=($!); k=$((k + 1))
done
fail=0
for p in "${pids[@]}"; do wait "$p" || fail=1; done
[ "$fail" = 0 ] || { echo "$(date '+%T') a training run failed (see $ck/*.log)"; exit 1; }
echo "$(date '+%T') DONE train_d $ck"

#!/usr/bin/env bash
# PILOT.md §3's nine runs with the same arguments and seeds as train/train_d.sh, in two lanes so they fit the 5090's
# 31 GiB (17:44: nine at once ran out of CUDA memory; an M run holds ~12 GB, an S run ~6 GB):
#   lane M: the four M runs one at a time (full data first);  lane S: the five S runs two at a time.
# Logs CKDIR/ARM.log; command lines to CKDIR/commands.txt. Fails if any run fails.
#   train/train_d_lanes.sh TRAIN.jsonl.zst CKDIR        (on the workstation, from the repo; absolute paths)
set -eu
labels=$1; ck=$2
repo=$(cd "$(dirname "$0")/.." && pwd -P)
M=${UINET22_MODELS:-$HOME/ghl/uinet22-models/v21}
mkdir -p "$ck"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
common="--obs v2 --batch 256 --wd 0.01 --tau 0.01 --w-adv 1.0 --w-val 0.5 --value-target final --val-frac 0 --save-epochs --device cuda"

run() {  # cpu arm size frac epochs lr seed init
  local cpu=$1 arm=$2 size=$3 frac=$4 ep=$5 lr=$6 seed=$7 init=$8 extra=""
  [ "$init" != "-" ] && extra="--init $init"
  local cmd="$repo/env/ws_train.sh -m uinet.train $ck/$arm.pt $labels --size $size --train-frac $frac --epochs $ep --lr $lr --seed $seed $extra $common"
  echo "$(date '+%F %T') cpu $cpu $cmd" >> "$ck/commands.txt"
  taskset -c "$cpu" $cmd > "$ck/$arm.log" 2>&1
  echo "$(date '+%T') done $arm"
}

lane_m() {
  run 0 M0-f100    M 1    10 3e-4 20261203 -
  run 0 M0-f100-s2 M 1    10 3e-4 20261204 -
  run 0 M0-f50     M 0.5  10 3e-4 20261203 -
  run 0 M0-f25     M 0.25 10 3e-4 20261203 -
}
lane_s1() {
  run 2 S0-f100    S 1    10 3e-4 20261203 -
  run 2 S21        S 1    4  1e-4 20261203 "$M/m0-G3a.pt"
  run 2 S0-f25     S 0.25 10 3e-4 20261203 -
}
lane_s2() {
  run 4 S0-f100-s2 S 1    10 3e-4 20261204 -
  run 4 S0-f50     S 0.5  10 3e-4 20261203 -
}
lane_m & a=$!
lane_s1 & b=$!
lane_s2 & c=$!
fail=0
for p in $a $b $c; do wait "$p" || fail=1; done
[ "$fail" = 0 ] || { echo "$(date '+%T') a training run failed (see $ck/*.log)"; exit 1; }
echo "$(date '+%T') DONE train_d_lanes $ck"

#!/usr/bin/env bash
# Play a stage's job list (stages/STAGE.jobs.json, fbtune/stages.py; amendment A15) on one machine, from a code
# snapshot, resuming from its rows, sharing through claims (env/peer_sync4.sh). Detach it on Linux:
#   setsid nohup env/stage.sh STAGE MACHINE WORKERS [CPUS] [play.py args] > /dev/null 2>&1 < /dev/null &
# MACHINE: ws | lap (Linux, the workstation's layout under $HOME/ghl; CPUS for taskset, default all) or mac (caffeinate,
# nice 10, --reverse added by default). Output out/STAGE/STAGE-MACHINE.jsonl.gz with .log, .peer, .started; cache
# out/cache/MACHINE-v2.sqlite unless CACHE is set; VERIFY (default 0.02). Directions used so far: ws forward, lap
# --rotate-frac 0.5, mac reverse (REVERSE=0 for forward).
set -eu
stage=$1; machine=$2; workers=$3; shift 3
cpus=""; if [ $# -gt 0 ] && [ "${1#-}" = "$1" ]; then cpus=$1; shift; fi
case "$machine" in
  mac) here=$(cd "$(dirname "$0")" && pwd -P); cd "$here/.." ;;
  *)   cd "$HOME/ghl/fanbudget-tuning-20261203" ;;
esac
[ -f "stages/$stage.jobs.json" ] || { echo "no stages/$stage.jobs.json"; exit 2; }
snap=$(./env/snap.sh)
out="out/$stage/$stage-$machine.jsonl.gz"
mkdir -p "out/$stage" out/cache
args=("$snap/fbtune/play.py" "stages/$stage.jobs.json" "$out" --jobs --workers "$workers" --recycle 10
      --cache "${CACHE:-out/cache/$machine-v2.sqlite}" --cache-verify "${VERIFY:-0.02}" --peer-file "$out.peer")
case "$machine" in
  mac) rev=(--reverse); [ "${REVERSE:-1}" = 0 ] && rev=()      # REVERSE=0: forward (the confirmation's prefix)
       caffeinate -i ./env/mac.sh "${args[@]}" ${rev[@]+"${rev[@]}"} "$@" > "${out%.jsonl.gz}.log" 2>&1 ;;
  *)   if [ -n "$cpus" ]; then taskset -c "$cpus" ./env/ws.sh "${args[@]}" "$@" > "${out%.jsonl.gz}.log" 2>&1
       else ./env/ws.sh "${args[@]}" "$@" > "${out%.jsonl.gz}.log" 2>&1; fi ;;
esac
echo "stage $stage on $machine done $(date +%T)"

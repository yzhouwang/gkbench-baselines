#!/usr/bin/env bash
# One shared run on the workstation, forward, from a code snapshot (env/snap.sh on the workstation's copy).
#   env/run_ws.sh WORKERS CPUS OUT UNITS RRMIN RRMAX SETTINGS [more play.py args]
# Log: OUT without .jsonl.gz, plus .log. Detach it: setsid nohup env/run_ws.sh ... > /dev/null 2>&1 < /dev/null &
set -eu
# CACHE (default out/cache/ws-v2.sqlite: the namespace after the prior-table fix of amendment 1) and VERIFY
# (default 0.02) may be set in the environment.
cd "$HOME/ghl/fanbudget-tuning-20261203"
workers=$1; cpus=$2; out=$3; units=$4; rrmin=$5; rrmax=$6; settings=$7; shift 7
snap=$(./env/snap.sh)
mkdir -p "$(dirname "$out")" out/cache
taskset -c "$cpus" ./env/ws.sh "$snap/fbtune/play.py" "$units" "$out" --settings "$settings" --rr-min "$rrmin" \
  --rr-max "$rrmax" --workers "$workers" --recycle 10 --cache "${CACHE:-out/cache/ws-v2.sqlite}" --cache-verify "${VERIFY:-0.02}" \
  --peer-file "$out.peer" "$@" > "${out%.jsonl.gz}.log" 2>&1

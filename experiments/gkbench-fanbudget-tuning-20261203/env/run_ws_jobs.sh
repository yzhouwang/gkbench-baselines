#!/usr/bin/env bash
# One job-list run on the workstation from a named code snapshot (frontier pilot, 2026-12-04).
#   env/run_ws_jobs.sh SNAP CPUS WORKERS STAGE OUT [more play.py args, e.g. --slice A:B --reverse --peer-file OUT.peer]
# Run there, detached: setsid nohup env/run_ws_jobs.sh ... > /dev/null 2>&1 < /dev/null &
# No cache (the workstation's disk is nearly full). Log: OUT without .jsonl.gz, plus .log.
set -eu
cd "$HOME/ghl/fanbudget-tuning-20261203"
snap=$1; cpus=$2; workers=$3; stage=$4; out=$5; shift 5
[ -f "out/snap/$snap/fbtune/play.py" ] || { echo "no snapshot $snap" >&2; exit 1; }
mkdir -p "$(dirname "$out")"
exec taskset -c "$cpus" ./env/ws.sh "$PWD/out/snap/$snap/fbtune/play.py" "stages/$stage.jobs.json" "$out" --jobs \
  --workers "$workers" --recycle 10 "$@" > "${out%.jsonl.gz}.log" 2>&1

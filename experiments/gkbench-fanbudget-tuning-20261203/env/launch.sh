#!/usr/bin/env bash
# Start one study script on the workstation, detached (setsid, nohup), pinned to CPUS, logging to LOG.
#   env/launch.sh CPUS LOG SCRIPT [ARGS...]      (run on the workstation, from the repo)
set -eu
cpus=$1; log=$2; shift 2
cd "$HOME/ghl/fanbudget-tuning-20261203"
mkdir -p "$(dirname "$log")"
setsid nohup taskset -c "$cpus" ./env/ws.sh "$@" > "$log" 2>&1 < /dev/null &
echo "started pid $! on $cpus -> $log"

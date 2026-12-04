#!/usr/bin/env bash
# Copy the repo's code, env and units to the home laptop under Linux (never out/), as sync_ws.sh does for the
# workstation. With --runtime, also the runtime staged from the workstation in out/lapstage (the frozen-source mirror
# with its venv, the engine, SDK and Linux kernel, UINet 2.2): the laptop then has the workstation's layout under its
# home, and env/ws.sh and env/run_ws.sh run there unchanged.
set -eu
here=$(cd "$(dirname "$0")" && pwd -P); repo=$(cd "$here/.." && pwd -P)
host=${LAP_HOST:-<user>@<laptop>}
e="ssh -o ConnectTimeout=10 -o BatchMode=yes -o HostKeyAlias=<laptop> -o UserKnownHostsFile=<laptop known_hosts> -i <ssh key> -o IdentitiesOnly=yes"
$e "$host" "mkdir -p ghl/fanbudget-tuning-20261203" < /dev/null
if [ "${1:-}" = "--runtime" ]; then
  rsync -a -e "$e" "$repo/out/lapstage/fairjudge-20261202" "$repo/out/lapstage/gkbench-full-20261201" \
    "$repo/out/lapstage/uinet22-models" "$host:ghl/"
fi
rsync -a --exclude out --exclude .git --exclude __pycache__ -e "$e" "$repo/" "$host:ghl/fanbudget-tuning-20261203/"
echo "synced to $host"

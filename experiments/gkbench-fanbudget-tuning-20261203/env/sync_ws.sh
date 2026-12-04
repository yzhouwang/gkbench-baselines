#!/usr/bin/env bash
# Copy the repo's code, env and units to the workstation (never out/).
set -eu
here=$(cd "$(dirname "$0")" && pwd -P); repo=$(cd "$here/.." && pwd -P)
host=${WS_HOST:-<workstation>}
rsync -a --exclude out --exclude .git --exclude __pycache__ -e "ssh -o ConnectTimeout=15 -o ServerAliveInterval=15 -o HostKeyAlias=<workstation> -i <ssh key>" \
  "$repo/" "<user>@<workstation>:ghl/fanbudget-tuning-20261203/"
echo "synced to $host"

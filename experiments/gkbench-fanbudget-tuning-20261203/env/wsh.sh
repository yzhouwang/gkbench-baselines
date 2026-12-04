#!/usr/bin/env bash
# Run a command on the workstation (the study's ssh options): env/wsh.sh 'COMMAND'
exec ssh -o ConnectTimeout=15 -o ServerAliveInterval=15 -o BatchMode=yes -o HostKeyAlias=<workstation> -i "<ssh key>" "<user>@<workstation>{WS_HOST:-<workstation>}" "$@"

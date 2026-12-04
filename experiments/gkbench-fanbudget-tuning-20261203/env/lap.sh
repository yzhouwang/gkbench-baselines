#!/usr/bin/env bash
# ssh to the home laptop under Linux (<user>@<laptop>; its Linux host key is pinned under the alias <laptop>
# in <laptop known_hosts>, apart from the Windows key of the same address).   env/lap.sh "command"
exec ssh -o ConnectTimeout=10 -o ServerAliveInterval=15 -o BatchMode=yes -o HostKeyAlias=<laptop> \
  -o UserKnownHostsFile="<laptop known_hosts>" -i "<ssh key>" -o IdentitiesOnly=yes \
  -o LogLevel=ERROR "${LAP_HOST:-<user>@<laptop>}" "$@"

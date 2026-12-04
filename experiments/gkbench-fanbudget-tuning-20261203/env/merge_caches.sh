#!/usr/bin/env bash
# Merge the two machines' decision caches while no run uses them: checkpoint both, pull the workstation's file, merge
# it into the Mac's (merge_cache.py refuses on any differing payload), push the union back as the workstation's file.
set -eu
here=$(cd "$(dirname "$0")" && pwd -P); repo=$(cd "$here/.." && pwd -P)
cd "$repo"
host=${WS_HOST:-<workstation>}
ssh_opts=(-o ConnectTimeout=15 -o ServerAliveInterval=15 -o HostKeyAlias=<workstation> -i "<ssh key>")
py=<workspace>/<UINet venv python>
ckpt='import sqlite3,sys; d=sqlite3.connect(sys.argv[1]); print(d.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone())'
ssh "${ssh_opts[@]}" "<user>@<workstation>" "cd ~/ghl/fanbudget-tuning-20261203 && python3 -c '$ckpt' out/cache/ws.sqlite" < /dev/null
"$py" -c "$ckpt" out/cache/mac.sqlite
scp -q "${ssh_opts[@]}" "<user>@<workstation>:ghl/fanbudget-tuning-20261203/out/cache/ws.sqlite" out/cache/ws-pulled.sqlite
"$py" fbtune/merge_cache.py out/cache/mac.sqlite out/cache/ws-pulled.sqlite
"$py" -c "$ckpt" out/cache/mac.sqlite
scp -q "${ssh_opts[@]}" out/cache/mac.sqlite "<user>@<workstation>:ghl/fanbudget-tuning-20261203/out/cache/ws.sqlite.new"
ssh "${ssh_opts[@]}" "<user>@<workstation>" "cd ~/ghl/fanbudget-tuning-20261203/out/cache && rm -f ws.sqlite-wal ws.sqlite-shm && mv ws.sqlite.new ws.sqlite && ls -la" < /dev/null
mv out/cache/ws-pulled.sqlite "out/cache/ws-pulled-$(date +%H%M%S).sqlite"   # kept: the study deletes nothing
echo "caches merged $(date +%T)"

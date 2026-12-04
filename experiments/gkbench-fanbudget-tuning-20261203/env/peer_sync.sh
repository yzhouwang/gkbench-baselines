#!/usr/bin/env bash
# Run on the Mac: every 90 s, copy the started/done keys of each machine's run into the other's peer file, so
# neither starts a unit the other has taken. Ends when both outputs' logs hold a DONE line.
#   env/peer_sync.sh MAC_OUT.jsonl.gz WS_OUT.jsonl.gz(remote path, relative to ~/ghl/fanbudget-tuning-20261203) [WS_ROWS_DIR]
# With WS_ROWS_DIR (remote, relative to the repo) the Mac's rows and refused units are copied there each cycle, after
# the Mac's keys are read and before they are sent: every unit the workstation sees as done by the Mac already has its
# row in that copy, so a chain on the workstation can split as soon as the workstation's run ends (from 2026-12-03
# 09:58, when the steps after the labels run on the workstation). WS_HOST picks the address (default: Tailscale).
set -u
mac_out=$1; ws_out=$2; rows_dir=${3:-}
here=$(cd "$(dirname "$0")" && pwd -P)
repo=$(cd "$here/.." && pwd -P)
host=${WS_HOST:-<workstation>}
key="<ssh key>"
ssh_cmd=(ssh -o ConnectTimeout=15 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 -o HostKeyAlias=<workstation> -i "$key" "<user>@<workstation>")
mac_py=<workspace>/<UINet venv python>
while true; do
  if "${ssh_cmd[@]}" "cd ~/ghl/fanbudget-tuning-20261203 && ~/ghl/fairjudge-20261202/venv/bin/python fbtune/done_keys.py $ws_out" > "$mac_out.peer.tmp" 2>/dev/null; then
    mv "$mac_out.peer.tmp" "$mac_out.peer"
  fi
  "$mac_py" "$repo/fbtune/done_keys.py" "$mac_out" > "$mac_out.claims"
  ok=1
  if [ -n "$rows_dir" ]; then
    files=("$mac_out")
    [ -f "$mac_out.failed" ] && files+=("$mac_out.failed")
    rsync -a -e "ssh -o ConnectTimeout=15 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 -o HostKeyAlias=<workstation> -i $key" "${files[@]}" \
      "<user>@<workstation>:ghl/fanbudget-tuning-20261203/$rows_dir/" 2>/dev/null || ok=0
  fi
  if [ "$ok" = 1 ]; then
    "${ssh_cmd[@]}" "cat > ~/ghl/fanbudget-tuning-20261203/$ws_out.peer.tmp && mv ~/ghl/fanbudget-tuning-20261203/$ws_out.peer.tmp ~/ghl/fanbudget-tuning-20261203/$ws_out.peer" < "$mac_out.claims" 2>/dev/null
  fi
  echo "$(date +%T) sync mac: $(cut -c1 "$mac_out.claims" | sort | uniq -c | tr -s " \n" " ") ws: $(cut -c1 "$mac_out.peer" 2>/dev/null | sort | uniq -c | tr -s " \n" " ")$([ "$ok" = 1 ] || echo ' (rows copy failed; keys not sent)')"
  if grep -q "^DONE" "${mac_out%.jsonl.gz}.log" 2>/dev/null && "${ssh_cmd[@]}" "grep -q '^DONE' ~/ghl/fanbudget-tuning-20261203/${ws_out%.jsonl.gz}.log" 2>/dev/null; then
    echo "both runs DONE"; break
  fi
  sleep 90
done

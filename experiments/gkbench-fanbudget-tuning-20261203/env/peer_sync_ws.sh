#!/usr/bin/env bash
# Run on the Mac: claims between the Mac's run and the workstation's run(s) of one stage, every 60 s (frontier pilot,
# 2026-12-04; peer_sync4.sh without the laptop and Colab).
#   env/peer_sync_ws.sh MAC_OUT WS_OUT[,WS_OUT2,...]      (WS_OUTs relative to ~/ghl/fanbudget-tuning-20261203 there)
# Each cycle: the workstation's claims of every WS_OUT (done_keys.py there) become MAC_OUT.peer; the Mac's claims
# become every WS_OUT.peer there. A "started" claim expires after 45 minutes (fbtune/common.py). Ends when the file
# MAC_OUT.sync/stop exists.
set -u
mac_out=$1; ws_outs=$2
here=$(cd "$(dirname "$0")" && pwd -P); repo=$(cd "$here/.." && pwd -P)
cd "$repo"
py=<workspace>/<UINet venv python>
ws=(ssh -o ConnectTimeout=15 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 -o BatchMode=yes -o HostKeyAlias=<workstation> -i "<ssh key>" "<user>@<workstation>{WS_HOST:-<workstation>}")
st="$mac_out.sync"; mkdir -p "$st"; rm -f "$st/stop"
W='~/ghl/fanbudget-tuning-20261203'
while [ ! -f "$st/stop" ]; do
  cmd="cd $W"
  for o in ${ws_outs//,/ }; do cmd="$cmd && ~/ghl/fairjudge-20261202/venv/bin/python fbtune/done_keys.py $o"; done
  if "${ws[@]}" "$cmd" > "$st/ws.tmp" 2>/dev/null; then mv "$st/ws.tmp" "$st/ws.claims"; fi
  touch "$st/ws.claims"
  "$py" fbtune/done_keys.py "$mac_out" > "$st/mac.claims"
  cp "$st/ws.claims" "$mac_out.peer.tmp" && mv "$mac_out.peer.tmp" "$mac_out.peer"
  for o in ${ws_outs//,/ }; do
    "${ws[@]}" "mkdir -p $W/$(dirname "$o") && cat > $W/$o.peer.tmp && mv $W/$o.peer.tmp $W/$o.peer" < "$st/mac.claims" 2>/dev/null
  done
  cnt() { awk '{print substr($0,1,1)}' "$1" 2>/dev/null | sort | uniq -c | tr -s " \n" " "; }
  echo "$(date +%T) mac: $(cnt "$st/mac.claims") ws: $(cnt "$st/ws.claims")"
  sleep 60
done
echo "$(date +%T) stopped"

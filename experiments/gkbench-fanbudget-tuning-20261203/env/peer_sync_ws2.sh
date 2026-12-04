#!/usr/bin/env bash
# Run on the Mac: claims among the Mac's run (or none), the workstation's run(s) and the Colab blocks of one stage,
# every 60 s (frontier pilot, 2026-12-04).
#   env/peer_sync_ws2.sh STAGE MAC_OUT|- WS_OUT[,WS_OUT2,...]   (WS_OUTs relative to ~/ghl/fanbudget-tuning-20261203)
# Each cycle: the workstation's claims of every WS_OUT (done_keys.py there) and the done claims ("D" lines only) of
# the stage's Colab blocks (out/STAGE/colab/*.claims, refreshed by env/colab.sh fetch) become MAC_OUT.peer; the Mac's
# claims and the same Colab done claims become every WS_OUT.peer there. A Colab block's reservation is not passed
# on: a block that is still running is kept apart by its slice, and ended (env/colab.sh kill) when another machine
# reaches it. Ends when the file out/STAGE/sync-ws/stop exists.
set -u
stage=$1; mac_out=$2; ws_outs=$3
here=$(cd "$(dirname "$0")" && pwd -P); repo=$(cd "$here/.." && pwd -P)
cd "$repo"
py=<workspace>/<UINet venv python>
ws=(ssh -o ConnectTimeout=15 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 -o BatchMode=yes -o HostKeyAlias=<workstation> -i "<ssh key>" "<user>@<workstation>{WS_HOST:-<workstation>}")
st="out/$stage/sync-ws"; mkdir -p "$st"; rm -f "$st/stop"
W='~/ghl/fanbudget-tuning-20261203'
while [ ! -f "$st/stop" ]; do
  cmd="cd $W"
  for o in ${ws_outs//,/ }; do cmd="$cmd && ~/ghl/fairjudge-20261202/venv/bin/python fbtune/done_keys.py $o"; done
  if "${ws[@]}" "$cmd" > "$st/ws.tmp" 2>/dev/null; then mv "$st/ws.tmp" "$st/ws.claims"; fi
  touch "$st/ws.claims"
  cat "out/$stage"/colab/*.claims 2>/dev/null | grep '^D' | sort -u > "$st/colab.claims"
  if [ "$mac_out" != "-" ]; then
    "$py" fbtune/done_keys.py "$mac_out" > "$st/mac.claims"
    cat "$st/ws.claims" "$st/colab.claims" > "$mac_out.peer.tmp" && mv "$mac_out.peer.tmp" "$mac_out.peer"
  else
    : > "$st/mac.claims"
  fi
  for o in ${ws_outs//,/ }; do
    cat "$st/mac.claims" "$st/colab.claims" | "${ws[@]}" "mkdir -p $W/$(dirname "$o") && cat > $W/$o.peer.tmp && mv $W/$o.peer.tmp $W/$o.peer" 2>/dev/null
  done
  cnt() { awk '{print substr($0,1,1)}' "$1" 2>/dev/null | sort | uniq -c | tr -s " \n" " "; }
  echo "$(date +%T) mac: $(cnt "$st/mac.claims") ws: $(cnt "$st/ws.claims") colab: $(cnt "$st/colab.claims")"
  sleep 60
done
echo "$(date +%T) stopped"

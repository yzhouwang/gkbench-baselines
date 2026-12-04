#!/usr/bin/env bash
# Run on the Mac: claims among the Mac, the workstation and the home laptop for one stage, every 60 s (frontier
# pilot, 2026-12-04; peer_sync_ws.sh plus the laptop under PLAN.md's laptop rules).
#   env/peer_sync_lap.sh STAGE LAP_OUT MAC_OUT|- WS_OUT[,WS_OUT2,...]|-
# Every OUT is a path relative to the repo on its machine (out/STAGE/...). Each cycle:
#   - the laptop's rows file and its .started/.failed files are copied to the Mac under out/STAGE/lap/, and the
#     laptop's claims are taken from that copy: a game counts as the laptop's only once its row is on the Mac;
#   - MAC_OUT.peer = the workstation's and the laptop's claims; every WS_OUT.peer there = the Mac's and the laptop's;
#     LAP_OUT.peer on the laptop = the Mac's and the workstation's.
# "-" leaves a machine out. A "started" claim expires after 45 minutes (fbtune/common.py). Ends when the file
# out/STAGE/sync-lap/stop exists. LAP_HOST defaults to the laptop's tailnet address.
set -u
stage=$1; lap_out=$2; mac_out=$3; ws_outs=$4
here=$(cd "$(dirname "$0")" && pwd -P); repo=$(cd "$here/.." && pwd -P)
cd "$repo"
py=<workspace>/<UINet venv python>
lap_host=${LAP_HOST:-<user>@<laptop>}
lap_ssh="ssh -o ConnectTimeout=15 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 -o BatchMode=yes -o HostKeyAlias=<laptop> -o UserKnownHostsFile=<laptop known_hosts> -i <ssh key> -o IdentitiesOnly=yes"
lap=($lap_ssh "$lap_host")
ws=(ssh -o ConnectTimeout=15 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 -o BatchMode=yes -o HostKeyAlias=<workstation> -i "<ssh key>" "<user>@<workstation>{WS_HOST:-<workstation>}")
st="out/$stage/sync-lap"; mkdir -p "$st" "out/$stage/lap"; rm -f "$st/stop"
W='~/ghl/fanbudget-tuning-20261203'
base=$(basename "$lap_out")
copy="out/$stage/lap/$base"
while [ ! -f "$st/stop" ]; do
  # the laptop's rows first, then its claims from the Mac's copy
  # (ssh and cat, not rsync: the Mac's openrsync copied a folder to the laptop silently not at all, 14:57)
  for f in "" .started .failed; do
    if "${lap[@]}" "if [ -f $W/$lap_out$f ]; then cat $W/$lap_out$f; fi" > "$copy$f.tmp" 2>/dev/null; then
      mv "$copy$f.tmp" "$copy$f"
    else
      rm -f "$copy$f.tmp"
    fi
  done
  "$py" fbtune/done_keys.py "$copy" > "$st/lap.claims"
  : > "$st/mac.claims.tmp"
  [ "$mac_out" != "-" ] && "$py" fbtune/done_keys.py "$mac_out" > "$st/mac.claims.tmp"
  mv "$st/mac.claims.tmp" "$st/mac.claims"
  if [ "$ws_outs" != "-" ]; then
    cmd="cd $W"
    for o in ${ws_outs//,/ }; do cmd="$cmd && ~/ghl/fairjudge-20261202/venv/bin/python fbtune/done_keys.py $o"; done
    if "${ws[@]}" "$cmd" > "$st/ws.tmp" 2>/dev/null; then mv "$st/ws.tmp" "$st/ws.claims"; fi
  fi
  touch "$st/ws.claims"
  if [ "$mac_out" != "-" ]; then
    cat "$st/ws.claims" "$st/lap.claims" > "$mac_out.peer.tmp" && mv "$mac_out.peer.tmp" "$mac_out.peer"
  fi
  if [ "$ws_outs" != "-" ]; then
    cat "$st/mac.claims" "$st/lap.claims" > "$st/to-ws"
    for o in ${ws_outs//,/ }; do
      "${ws[@]}" "mkdir -p $W/$(dirname "$o") && cat > $W/$o.peer.tmp && mv $W/$o.peer.tmp $W/$o.peer" < "$st/to-ws" 2>/dev/null
    done
  fi
  cat "$st/mac.claims" "$st/ws.claims" > "$st/to-lap"
  "${lap[@]}" "mkdir -p $W/$(dirname "$lap_out") && cat > $W/$lap_out.peer.tmp && mv $W/$lap_out.peer.tmp $W/$lap_out.peer" < "$st/to-lap" 2>/dev/null
  cnt() { awk '{print substr($0,1,1)}' "$1" 2>/dev/null | sort | uniq -c | tr -s " \n" " "; }
  echo "$(date +%T) mac: $(cnt "$st/mac.claims") ws: $(cnt "$st/ws.claims") lap: $(cnt "$st/lap.claims")"
  sleep 60
done
echo "$(date +%T) stopped"

#!/usr/bin/env bash
# Run on the Mac: job sharing among the Mac, the workstation, the home laptop and Colab blocks (amendment A14), every 90 s.
#   env/peer_sync4.sh MAC_OUT WS_OUT LAP_OUT        (WS_OUT and LAP_OUT relative to ~/ghl/fanbudget-tuning-20261203 there)
# As peer_sync3.sh, plus: the claims of every Colab block of the stage (<dirname MAC_OUT>/colab/*.claims, written by
# env/colab.sh block and fetch: D for rows on the Mac, S dated hours ahead for the rest of the block) are added to every
# machine's peer file. The Colab runtimes themselves get only a done-claims snapshot when a block starts.
# Each cycle: the workstation's claims (done_keys.py there); the laptop's rows, start list and failures are copied to
# the Mac first (out/<stage>/lap/), and its claims are computed from that copy, so a "done" key is announced only
# once its row is on the Mac (the laptop is reachable on the home LAN only); the Mac's claims. Then each machine's
# peer file is the union of the other two's claims. A machine that cannot be reached keeps its last claims, whose
# "started" lines expire after 45 minutes, so the others then play its units. Ends when every machine's log holds DONE.
set -u
mac_out=$1; ws_out=$2; lap_out=$3
here=$(cd "$(dirname "$0")" && pwd -P); repo=$(cd "$here/.." && pwd -P)
py=<workspace>/<UINet venv python>
dk="$repo/fbtune/done_keys.py"
ws=(ssh -o ConnectTimeout=15 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 -o HostKeyAlias=<workstation> -i "<ssh key>" "<user>@<workstation>{WS_HOST:-<workstation>}")
lap_host=${LAP_HOST:-<user>@<laptop>}
lapssh="ssh -o ConnectTimeout=10 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 -o BatchMode=yes -o HostKeyAlias=<laptop> -o UserKnownHostsFile=<laptop known_hosts> -i <ssh key> -o IdentitiesOnly=yes"
lapdir="$(dirname "$mac_out")/lap"; mkdir -p "$lapdir"
lap_copy="$lapdir/$(basename "$lap_out")"
st="$mac_out.sync"; mkdir -p "$st"
while true; do
  if "${ws[@]}" "cd ~/ghl/fanbudget-tuning-20261203 && ~/ghl/fairjudge-20261202/venv/bin/python fbtune/done_keys.py $ws_out" > "$st/ws.tmp" 2>/dev/null; then
    mv "$st/ws.tmp" "$st/ws.claims"
  fi
  lap_ok=1
  rsync -a -e "$lapssh" "$lap_host:ghl/fanbudget-tuning-20261203/$lap_out*" "$lap_host:ghl/fanbudget-tuning-20261203/${lap_out%.jsonl.gz}.log" "$lapdir/" 2>/dev/null || lap_ok=0
  if [ -f "$lap_copy" ] || [ -f "$lap_copy.started" ]; then "$py" "$dk" "$lap_copy" > "$st/lap.claims"; fi
  "$py" "$dk" "$mac_out" > "$st/mac.claims"
  touch "$st/ws.claims" "$st/lap.claims"
  cat "$(dirname "$mac_out")"/colab/*.claims > "$st/colab.claims" 2>/dev/null || : > "$st/colab.claims"
  cat "$st/ws.claims" "$st/lap.claims" "$st/colab.claims" > "$mac_out.peer.tmp" && mv "$mac_out.peer.tmp" "$mac_out.peer"
  cat "$st/mac.claims" "$st/lap.claims" "$st/colab.claims" | "${ws[@]}" "cat > ~/ghl/fanbudget-tuning-20261203/$ws_out.peer.tmp && mv ~/ghl/fanbudget-tuning-20261203/$ws_out.peer.tmp ~/ghl/fanbudget-tuning-20261203/$ws_out.peer" 2>/dev/null
  if [ $lap_ok = 1 ]; then
    cat "$st/mac.claims" "$st/ws.claims" "$st/colab.claims" | $lapssh "$lap_host" "cat > ~/ghl/fanbudget-tuning-20261203/$lap_out.peer.tmp && mv ~/ghl/fanbudget-tuning-20261203/$lap_out.peer.tmp ~/ghl/fanbudget-tuning-20261203/$lap_out.peer" 2>/dev/null || lap_ok=0
  fi
  cnt() { awk '{print substr($0,1,1)}' "$1" 2>/dev/null | sort | uniq -c | tr -s " \n" " "; }
  echo "$(date +%T) mac: $(cnt "$st/mac.claims") ws: $(cnt "$st/ws.claims") lap: $(cnt "$st/lap.claims") colab: $(cnt "$st/colab.claims")$([ $lap_ok = 1 ] || echo ' (laptop unreachable)')"
  done_mac=0; done_ws=0; done_lap=0
  grep -q "^DONE" "${mac_out%.jsonl.gz}.log" 2>/dev/null && done_mac=1
  "${ws[@]}" "grep -q '^DONE' ~/ghl/fanbudget-tuning-20261203/${ws_out%.jsonl.gz}.log" 2>/dev/null && done_ws=1
  grep -q "^DONE" "$lapdir/$(basename "${lap_out%.jsonl.gz}").log" 2>/dev/null && done_lap=1
  if [ $done_mac = 1 ] && [ $done_ws = 1 ] && [ $done_lap = 1 ]; then echo "all three runs DONE"; break; fi
  sleep 90
done

#!/usr/bin/env bash
# On the Mac, from the repo, once both machines' HIF core runs end (HIFCORE.md): fetch the workstation's rows, merge
# (pipeline/merge_e2.py: manifests equal, every deal present or refused), then eval/hifcore_stats.py once.
# Writes its own log (out/hifcore-final/after.log); ends with "DONE after_hifcore". WS_HOST picks the address.
#   env/after_hifcore.sh
set -eu
repo=$(cd "$(dirname "$0")/.." && pwd -P)
cd "$repo"
fin=$repo/out/hifcore-final
mkdir -p "$fin" "$repo/out/hifcore-ws"
exec >> "$fin/after.log" 2>&1
host=${WS_HOST:-<workstation>}
key="<ssh key>"
ws=(ssh -o ConnectTimeout=15 -o HostKeyAlias=<workstation> -o ServerAliveInterval=30 -i "$key" "<user>@<workstation>")
R=ghl/uinet22-20261203
say() { echo "$(date '+%F %T') $*"; }

say "waiting for both runs"
until grep -q '^DONE' out/hifcore-mac/hc.log 2>/dev/null && "${ws[@]}" "grep -q '^DONE' ~/$R/out/hifcore/hc.log" 2>/dev/null; do
  sleep 30
done
say "both runs done"
grep '^DONE' out/hifcore-mac/hc.log
"${ws[@]}" "grep '^DONE' ~/$R/out/hifcore/hc.log"
rsync -a -e "ssh -o ConnectTimeout=15 -o HostKeyAlias=<workstation> -i $key" \
  "<user>@<workstation>:$R/out/hifcore/hc.jsonl.gz*" "$repo/out/hifcore-ws/"
env/mac.sh merge_e2.py "$repo/units/hifcore.json" 480 "$fin/hc.jsonl.gz" "$fin/merge.json" \
  "$repo/out/hifcore-ws/hc.jsonl.gz" "$repo/out/hifcore-mac/hc.jsonl.gz"
say "merged"
/opt/anaconda3/bin/python3 -I eval/hifcore_stats.py "$fin/hc.jsonl.gz" "$fin/stats.json"
say "stats done"
echo "DONE after_hifcore"

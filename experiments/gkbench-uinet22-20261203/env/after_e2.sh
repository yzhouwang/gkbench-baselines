#!/usr/bin/env bash
# On the Mac, from the repo, detached, once both E2 runs end (PLAN.md §6; the scores are read here, once):
#   1. wait for both runs' DONE lines;
#   2. fetch the workstation's rows, refused deals and manifest;
#   3. merge (pipeline/merge_e2.py: manifests equal, every deal present or refused; counts only);
#   4. E4 on the then-quiet Mac (pipeline/latency.py, 500 eval-R screens, 2 threads; load average logged before and
#      after);
#   5. eval/stats.py on the merged file, then eval/verdict.py with the choice, the stats and E4.
# Logs to out/e2-final/after.log; ends with "DONE after_e2". WS_HOST picks the workstation's address.
#   env/after_e2.sh SHA22
set -eu
sha=$1
repo=$(cd "$(dirname "$0")/.." && pwd -P)
cd "$repo"
work=$(cd "$repo/.." && pwd -P)
host=${WS_HOST:-<workstation>}
key="<ssh key>"
ws=(ssh -o ConnectTimeout=15 -o HostKeyAlias=<workstation> -o ServerAliveInterval=30 -i "$key" "<user>@<workstation>")
R=ghl/uinet22-20261203
fin=$repo/out/e2-final
mkdir -p "$fin" "$repo/out/e2-ws" "$repo/out/e4"
say() { echo "$(date '+%F %T') $*"; }

until grep -q '^DONE' out/e2-mac/e2.log 2>/dev/null && "${ws[@]}" "grep -q '^DONE' ~/$R/out/e2/e2.log" 2>/dev/null; do
  sleep 60
done
say "both E2 runs done"
grep '^DONE' out/e2-mac/e2.log
"${ws[@]}" "grep '^DONE' ~/$R/out/e2/e2.log"

rsync -a -e "ssh -o ConnectTimeout=15 -o HostKeyAlias=<workstation> -i $key" \
  "<user>@<workstation>:$R/out/e2/e2.jsonl.gz*" "$repo/out/e2-ws/"
ls -la out/e2-ws/
env/mac.sh merge_e2.py "$repo/units/e2.json" 1024 "$fin/e2.jsonl.gz" "$fin/merge.json" \
  "$repo/out/e2-ws/e2.jsonl.gz" "$repo/out/e2-mac/e2.jsonl.gz"
say "merged"

say "E4 start; load: $(sysctl -n vm.loadavg)"
env/mac.sh latency.py "$repo/out/labels-final/labels-eval.jsonl.gz" "$repo/out/e4/latency.json" \
  "$work/third_party/gkmsuinet/repo/model/gkms_uinet.onnx=5895807a112ca6eec82bbe2dd252a27b140add528e1f33db841eef7c92057824" \
  "$work/uinet22-models/v22/uinet22.onnx=$sha"
say "E4 done; load: $(sysctl -n vm.loadavg)"

/opt/anaconda3/bin/python3 -I eval/stats.py "$fin/e2.jsonl.gz" "$fin/stats.json" > "$fin/stats.log" 2>&1
say "stats done"
/opt/anaconda3/bin/python3 -I eval/verdict.py "$repo/out/choice/choose.json" "$fin/stats.json" "$repo/out/e4/latency.json" \
  "$fin/verdict.json"
say "verdict done"
echo "DONE after_e2"

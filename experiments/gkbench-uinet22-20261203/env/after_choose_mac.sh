#!/usr/bin/env bash
# The pilot's evaluation chain on the Mac (PILOT.md §5-§6), once the workstation's chain (env/after_dcopy_ws.sh) has
# trained and chosen:
#   1. fetch choose.json, the five full-data arms' chosen checkpoints and the validation rows;
#   2. export each as ONNX (train/build_d.py, T = 1) and the pick at its T ("pick"); every export check must pass;
#   3. copy the ONNX to the workstation; G there (E2's units rr < 512, 24 workers), H here (HIF core rr < 480);
#   4. F split: the workstation forward after G, the Mac reverse after H, claims shared by env/peer_sync.sh;
#   5. merge G, H, F (pipeline/merge_e2.py); P5 latency on the then-quiet Mac (S and M, each against 2.1);
#   6. eval/pilot_stats.py once.
# Writes its own log (out/pilot-final/after.log); ends with "DONE after_choose_mac". WS_HOST picks the address.
set -eu
repo=$(cd "$(dirname "$0")/.." && pwd -P)
work=$(cd "$repo/.." && pwd -P)
cd "$repo"
fin=$repo/out/pilot-final
mkdir -p "$fin" out/pilot-h-mac out/pilot-f-mac out/pilot-ws
exec >> "$fin/after.log" 2>&1
host=${WS_HOST:-<workstation>}
key="<ssh key>"
ws=(ssh -o ConnectTimeout=15 -o HostKeyAlias=<workstation> -o ServerAliveInterval=30 -i "$key" "<user>@<workstation>")
rs=(rsync -a -e "ssh -o ConnectTimeout=15 -o HostKeyAlias=<workstation> -i $key")
R=ghl/uinet22-20261203
models=$work/uinet22-models/pilot
mkdir -p "$models"
say() { echo "$(date '+%F %T') $*"; }

say "waiting for the workstation's choice"
until "${ws[@]}" "grep -q '^DONE after_dcopy_ws' ~/$R/out/dcopy-final/after.log" < /dev/null 2>/dev/null; do sleep 60; done
"${ws[@]}" "cd ~/$R && ~/ghl/fairjudge-20261202/venv/bin/python -c \"
import gzip, json
with gzip.open('out/dcopy/d.jsonl.gz','rt') as f, gzip.open('out/dcopy-final/val-rows.jsonl.gz','wt') as o:
    for line in f:
        try: r = json.loads(line)
        except Exception: break
        if r.get('split') == 'val': o.write(line)
\"" < /dev/null
"${rs[@]}" "<user>@<workstation>:$R/out/dcopy-final/choose.json" "<user>@<workstation>:$R/out/dcopy-final/val-rows.jsonl.gz" \
  "<user>@<workstation>:$R/out/dcopy-final/sha256.txt" "$fin/"
cp "$fin/choose.json" "$models/choose.json"
arms=(S0-f100 S0-f100-s2 M0-f100 M0-f100-s2 S21)
pick=$(/opt/anaconda3/bin/python3 -c "import json;print(json.load(open('$fin/choose.json'))['pick'])")
T=$(/opt/anaconda3/bin/python3 -c "import json;print(json.load(open('$fin/choose.json'))['T'])")
for a in "${arms[@]}"; do
  ck=$(/opt/anaconda3/bin/python3 -c "import json;print(json.load(open('$fin/choose.json'))['arms']['$a']['checkpoint'])")
  "${rs[@]}" "<user>@<workstation>:ghl/uinet22-models/pilot-ckpt/$ck" "$models/"
  echo "$a $ck" >> "$models/chosen.txt"
done
say "fetched; pick $pick T $T"
for a in "${arms[@]}"; do
  ck=$(awk -v a="$a" '$1 == a {print $2}' "$models/chosen.txt" | tail -1)
  train/env.sh train/build_d.py "$models" "$a" 1.0 "$fin/val-rows.jsonl.gz" "$models/$ck" > /dev/null
done
ck=$(awk -v a="$pick" '$1 == a {print $2}' "$models/chosen.txt" | tail -1)
train/env.sh train/build_d.py "$models" pick "$T" "$fin/val-rows.jsonl.gz" "$models/$ck" > /dev/null
/opt/anaconda3/bin/python3 -c "
import json
for n in ['S0-f100','S0-f100-s2','M0-f100','M0-f100-s2','S21','pick']:
    b = json.load(open('$models/' + n + '.build.json')); assert b['passed'], n
    print(n, b['sha256'][:12], 'worst', round(b['worst_abs_dp'], 6), 'argmax', b['argmax'])"
say "exported"
"${ws[@]}" "mkdir -p ~/ghl/uinet22-models/pilot" < /dev/null
"${rs[@]}" "$models/"*.onnx "<user>@<workstation>:ghl/uinet22-models/pilot/"
sha() { shasum -a 256 "$models/$1.onnx" | cut -d' ' -f1; }
nets_ws=""; nets_mac=""
for a in "${arms[@]}"; do
  nets_ws+="${nets_ws:+,}$a=<workstation home>/ghl/uinet22-models/pilot/$a.onnx:$(sha "$a")"
  nets_mac+="${nets_mac:+,}$a=$models/$a.onnx:$(sha "$a")"
done
psha=$(sha pick)
# G on the workstation, H here.
"${ws[@]}" "cd ~/$R && mkdir -p out/pilot-g out/pilot-f && ./env/launch.sh 0,2,4,6,8,10,12,14,16-31 out/pilot-g/g.log play_greedy_d.py units/e2.json out/pilot-g/g.jsonl.gz --nets $nets_ws --workers 24 --rr-max 512" < /dev/null
say "G started on the workstation"
env/mac.sh play_greedy_d.py units/hifcore.json out/pilot-h-mac/h.jsonl.gz --nets "$nets_mac" --workers 14 --rr-max 480 > out/pilot-h-mac/h.log 2>&1
say "H done: $(grep '^DONE' out/pilot-h-mac/h.log)"
# F: the Mac now (reverse); the workstation once G ends (forward).
env/mac.sh play_eval.py units/e2.json out/pilot-f-mac/f.jsonl.gz --model "$models/pick.onnx" --model-sha "$psha" --workers 14 \
  --rr-max 256 --reverse --recycle 25 --peer-file out/pilot-f-mac/f.jsonl.gz.peer > out/pilot-f-mac/f.log 2>&1 &
macf=$!
until "${ws[@]}" "grep -q '^DONE' ~/$R/out/pilot-g/g.log" < /dev/null 2>/dev/null; do sleep 30; done
say "G done on the workstation"
"${ws[@]}" "cd ~/$R && (setsid nohup ./env/supervise.sh 3000 0 0,2,4,6,8,10,12,14,16-31 out/pilot-f/f.log play_eval.py units/e2.json out/pilot-f/f.jsonl.gz --model <workstation home>/ghl/uinet22-models/pilot/pick.onnx --model-sha $psha --workers 24 --rr-max 256 --recycle 4 --peer-file out/pilot-f/f.jsonl.gz.peer > /dev/null 2>&1 < /dev/null &) && sleep 5 && (setsid nohup ./env/throttle.sh 14000 20000 4 out/pilot-f/f.log.supervise > /dev/null 2>&1 < /dev/null &)" < /dev/null
say "F started on the workstation"
WS_HOST=$host env/peer_sync.sh out/pilot-f-mac/f.jsonl.gz out/pilot-f/f.jsonl.gz > out/pilot-f-mac/sync.log 2>&1 &
wait "$macf"
until "${ws[@]}" "grep -q '^DONE' ~/$R/out/pilot-f/f.log" < /dev/null 2>/dev/null; do sleep 30; done
say "F done on both"
"${rs[@]}" "<user>@<workstation>:$R/out/pilot-g/g.jsonl.gz*" "<user>@<workstation>:$R/out/pilot-f/f.jsonl.gz*" out/pilot-ws/
env/mac.sh merge_e2.py "$repo/units/e2.json" 512 "$fin/g.jsonl.gz" "$fin/g-merge.json" "$repo/out/pilot-ws/g.jsonl.gz"
env/mac.sh merge_e2.py "$repo/units/hifcore.json" 480 "$fin/h.jsonl.gz" "$fin/h-merge.json" "$repo/out/pilot-h-mac/h.jsonl.gz"
env/mac.sh merge_e2.py "$repo/units/e2.json" 256 "$fin/f.jsonl.gz" "$fin/f-merge.json" "$repo/out/pilot-ws/f.jsonl.gz" \
  "$repo/out/pilot-f-mac/f.jsonl.gz"
say "merged"
m21="$work/third_party/gkmsuinet/repo/model/gkms_uinet.onnx=5895807a112ca6eec82bbe2dd252a27b140add528e1f33db841eef7c92057824"
say "P5 start; load: $(sysctl -n vm.loadavg)"
env/mac.sh latency.py "$repo/out/labels-final/labels-eval.jsonl.gz" "$fin/latency-S.json" "$m21" "$models/S0-f100.onnx=$(sha S0-f100)"
env/mac.sh latency.py "$repo/out/labels-final/labels-eval.jsonl.gz" "$fin/latency-M.json" "$m21" "$models/M0-f100.onnx=$(sha M0-f100)"
say "P5 done; load: $(sysctl -n vm.loadavg)"
/opt/anaconda3/bin/python3 -I eval/pilot_stats.py "$fin/g.jsonl.gz" "$fin/h.jsonl.gz" "$fin/f.jsonl.gz" "$fin/choose.json" \
  "$fin/latency-S.json" "$fin/latency-M.json" "$fin/stats.json" > "$fin/stats.log" 2>&1
say "stats done"
echo "DONE after_choose_mac"

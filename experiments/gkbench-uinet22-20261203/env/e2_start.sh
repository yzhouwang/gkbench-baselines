#!/usr/bin/env bash
# PLAN.md §5 step 4 and §6 E2/E3, from the Mac, once the workstation chain has made its choice (out/choose.json):
#   1. stop if the choice is "stop" (2.2 is not shipped and E2 is not run);
#   2. fetch the validation labels and the chosen epoch's three members from the workstation;
#   3. export 2.2 on the Mac (train/build.py: members to ONNX, float16 ensemble, x 1/T, 500-screen check);
#   4. copy the ONNX to the workstation (sha256 checked there);
#   5. start E2/E3 (pipeline/play_eval.py on units/e2.json, rr < 1,024 a collection): the workstation forward on its
#      24 threads under the watchdog and the throttle, the Mac in reverse with 14 workers (its 10 performance and 4
#      efficiency cores: the user, 11:18, "also use efficiency cores for both workstation and the mac"), claims shared by
#      env/peer_sync.sh. Progress lines carry no scores.
#   env/e2_start.sh        (on the Mac, from the repo; WS_HOST picks the workstation's address)
set -eu -o pipefail
repo=$(cd "$(dirname "$0")/.." && pwd -P)
cd "$repo"
models=$(cd "$repo/.." && pwd -P)/uinet22-models
host=${WS_HOST:-<workstation>}
key="<ssh key>"
ws=(ssh -o ConnectTimeout=15 -o HostKeyAlias=<workstation> -i "$key" "<user>@<workstation>")
rs=(rsync -a -e "ssh -o ConnectTimeout=15 -o HostKeyAlias=<workstation> -i $key")
R=ghl/uinet22-20261203
say() { echo "$(date '+%F %T') $*"; }

mkdir -p out/choice out/labels-final "$models/v22"
"${rs[@]}" "<user>@<workstation>:$R/out/choose.json" "<user>@<workstation>:$R/out/choose.log" out/choice/
"${rs[@]}" "<user>@<workstation>:$R/out/labels-final/labels-val.jsonl.gz" "<user>@<workstation>:$R/out/labels-final/labels-eval.jsonl.gz" \
  "<user>@<workstation>:$R/out/labels-final/labels-split.json" "<user>@<workstation>:$R/out/labels-final/sha256.txt" out/labels-final/
read -r decision chosen T <<<"$(python3 -I -c "
import json; d = json.load(open('out/choice/choose.json'))
print(d['decision'].split(':')[0].split()[0], d['chosen'], d.get('T', 'none'))")"
say "choice: $decision $chosen T=$T"
if [ "$decision" = stop ]; then
  say "validation stop: 2.2 is not shipped and E2 is not run"; exit 0
fi
z=${chosen%%-*}; z=${z#z}; e=${chosen##*-e}
cks=()
for i in 0 1 2; do
  f="z$z-m$i.e$e.pt"
  "${rs[@]}" "<user>@<workstation>:ghl/uinet22-models/v22-ckpt/$f" "$models/v22/"
  cks+=("$models/v22/$f")
done
"${rs[@]}" "<user>@<workstation>:ghl/uinet22-models/v22-ckpt/commands.txt" "$models/v22/train-commands.txt"
shasum -a 256 "${cks[@]}"

train/env.sh train/build.py "$models/v22" uinet22 "$T" "$repo/out/labels-final/labels-val.jsonl.gz" "${cks[@]}"
onnx="$models/v22/uinet22.onnx"
sha=$(shasum -a 256 "$onnx" | awk '{print $1}')
cp "$models/v22/uinet22.build.json" out/choice/build.json      # build.py's own record (its stdout carries other lines)
python3 -I -c "import json,sys; d=json.load(open('out/choice/build.json')); sys.exit(0 if d['passed'] and d['sha256'] == sys.argv[1] else 1)" "$sha"
say "export passed: $onnx $sha"

"${ws[@]}" "mkdir -p ~/ghl/uinet22-models/v22 ~/$R/out/e2"
"${rs[@]}" "$onnx" "<user>@<workstation>:ghl/uinet22-models/v22/"
"${ws[@]}" "cd ~/ghl/uinet22-models/v22 && echo '$sha  uinet22.onnx' | sha256sum -c"

"${ws[@]}" 'bash -s' <<EOF
set -eu
cd ~/$R
setsid nohup ./env/supervise.sh 3000 0 0,2,4,6,8,10,12,14,16-31 out/e2/e2.log \
  play_eval.py units/e2.json \$HOME/$R/out/e2/e2.jsonl.gz --model \$HOME/ghl/uinet22-models/v22/uinet22.onnx \
  --model-sha $sha --workers 24 --rr-max 1024 --recycle 4 --peer-file \$HOME/$R/out/e2/e2.jsonl.gz.peer \
  > /dev/null 2>&1 < /dev/null &
sleep 10
setsid nohup ./env/throttle.sh 14000 20000 4 out/e2/e2.log.supervise > /dev/null 2>&1 < /dev/null &
sleep 2
cat out/e2/e2.log.supervise
EOF
say "E2 started on the workstation"
mkdir -p out/e2-mac
echo "started: E2 on the Mac with $onnx ($sha)"

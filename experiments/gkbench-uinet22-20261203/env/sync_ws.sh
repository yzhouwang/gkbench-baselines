#!/usr/bin/env bash
# Copy this repo (code, split, units), the recovered single-member ONNX files and every question file the split names
# to the workstation. Uses the fair judge's mirror for FanBudget's frozen sources (already there, checked by sha).
set -eu
here=$(cd "$(dirname "$0")" && pwd -P)
repo=$(cd "$here/.." && pwd -P)
work=$(cd "$repo/.." && pwd -P)
host="${WS_HOST:-<workstation>}"
ssh_cmd="ssh -o HostKeyAlias=<workstation> -i <ssh key>"
rsync -a --exclude .git --exclude __pycache__ --exclude 'out/' -e "$ssh_cmd" "$repo/" "<user>@<workstation>:ghl/uinet22-20261203/"
rsync -a -e "$ssh_cmd" "$work/uinet22-models/" "<user>@<workstation>:ghl/uinet22-models/" --include '*/' --include '*.onnx' --exclude '*'
qs=$(python3 -I -c "
import json
d=json.load(open('$repo/split/split.json'))
print(' '.join(sorted({'gkbench-p3-full-20261201/questions/'+q+'.json' for c in d['collections'].values() for s in ('train','val','eval') for f in c[s] for q in f['questions']})))")
cd "$work" && rsync -a -R -e "$ssh_cmd" $qs "<user>@<workstation>:ghl/fairjudge-20261202/"
echo synced

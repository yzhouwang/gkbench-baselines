#!/usr/bin/env bash
# The tail panel (amendment 1, A5; A15): every finalist and the control on the panel's deals (fbtune/tail_panel.py
# output), 2 threads a game, 4 games at a time, no cache, on the Mac only, from a code snapshot, as T was played.
#   env/tail_mac.sh PANEL_UNITS.json SETTINGS OUT.jsonl.gz [CELL]
# With CELL (A15: the factorial cell, which T never played), the cell also plays T's deals (E2 rr < 13) first, into
# OUT's directory as t-cell.jsonl.gz; timing.py then takes its CPU ratio against T's control rows.
set -eu
here=$(cd "$(dirname "$0")" && pwd -P); repo=$(cd "$here/.." && pwd -P)
cd "$repo"
units=$1; settings=$2; out=$3; cell=${4:-}
snap=$(./env/snap.sh)
mkdir -p "$(dirname "$out")"
if [ -n "$cell" ]; then
  tc="$(dirname "$out")/t-cell.jsonl.gz"
  caffeinate -i ./env/mac.sh "$snap/fbtune/play.py" units/e2.json "$tc" --settings "$cell" --rr-max 13 \
    --workers 4 --threads 2 --recycle 10 > "${tc%.jsonl.gz}.log" 2>&1
fi
caffeinate -i ./env/mac.sh "$snap/fbtune/play.py" "$units" "$out" --settings "control,$settings" --rr-max 1024 \
  --workers 4 --threads 2 --recycle 10 > "${out%.jsonl.gz}.log" 2>&1
echo "tail panel done $(date +%T)"

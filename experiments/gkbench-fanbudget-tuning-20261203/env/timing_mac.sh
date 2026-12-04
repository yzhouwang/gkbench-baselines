#!/usr/bin/env bash
# Timing sample T (PLAN.md §8): the control and every screen setting on E2 rr < 13 (65 deals), 2 threads a game,
# 4 games at a time (8 threads), no cache, on the Mac only (no peer), from a code snapshot.
set -eu
here=$(cd "$(dirname "$0")" && pwd -P); repo=$(cd "$here/.." && pwd -P)
cd "$repo"
snap=$(./env/snap.sh)
mkdir -p out/timing
settings=$(cd "$snap" && "$repo/../<UINet venv python>" -c "from fbtune.settings import SCREEN; print(','.join(SCREEN))")
caffeinate -i ./env/mac.sh "$snap/fbtune/play.py" units/e2.json out/timing/t.jsonl.gz --settings "$settings" \
  --rr-max 13 --workers 4 --threads 2 --recycle 10 > out/timing/t.log 2>&1
echo "timing done $(date +%T)"

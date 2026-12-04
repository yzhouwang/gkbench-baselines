#!/usr/bin/env bash
# One shared run on the Mac, in reverse, from a code snapshot, under caffeinate -i, nice 10 (env/mac.sh).
#   env/run_mac.sh WORKERS OUT UNITS RRMIN RRMAX SETTINGS [more play.py args]
set -eu
# CACHE (default out/cache/mac-v2.sqlite: the namespace after the prior-table fix of amendment 1) and VERIFY
# (default 0.02) may be set in the environment.
here=$(cd "$(dirname "$0")" && pwd -P); repo=$(cd "$here/.." && pwd -P)
cd "$repo"
workers=$1; out=$2; units=$3; rrmin=$4; rrmax=$5; settings=$6; shift 6
snap=$(./env/snap.sh)
mkdir -p "$(dirname "$out")" out/cache
caffeinate -i ./env/mac.sh "$snap/fbtune/play.py" "$units" "$out" --settings "$settings" --rr-min "$rrmin" \
  --rr-max "$rrmax" --workers "$workers" --recycle 10 --cache "${CACHE:-out/cache/mac-v2.sqlite}" --cache-verify "${VERIFY:-0.02}" \
  --reverse --peer-file "$out.peer" "$@" > "${out%.jsonl.gz}.log" 2>&1

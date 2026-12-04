#!/usr/bin/env bash
# The cache-sequence test of amendment 1 (plan review P0-3). E2 rr < 4 (20 deals), eight settings chosen to touch the
# prior table (prior-2, prior-off), the world grouping (group-4), the transition budget (trans-2500), the screen and
# rich paths and the estimator (low-gate-2.0, rich-16, est-logpair: these share most calls with the control), and
# the control. One thread a game.
#   A  workstation, fresh cache cs-ws.sqlite, settings in this order (prior-2 first, control last), forward: a mix
#      of misses and hits in one history.
#   D  Mac, no cache, the feature audit on, settings reversed (control first), reverse order: cold.
#   B  Mac, a copy of A's cache (cs-mac.sqlite), --cache-verify 1.0, settings reversed: every stored call is computed
#      again in another history on the other machine and compared byte for byte (a difference stops the run).
#   C  Mac, the same cache, no verify: every call a hit.
# Bars: A, B, C and D agree in score, moves and every logical counter for all 160 games (parity.py pair --logical);
# every control game equals fan21; the audit finds no live card whose feature differs from its plain row's.
#   T  (added 23:15) workstation, no cache, the table audit on (fbtune/table_audit.py).
#   env/cachetest.sh ws-a | mac-d | mac-b | mac-c | ws-t
set -eu
here=$(cd "$(dirname "$0")" && pwd -P); repo=$(cd "$here/.." && pwd -P)
fwd="prior-2,prior-off,group-4,trans-2500,low-gate-2.0,rich-16,est-logpair,control"
rev="control,est-logpair,rich-16,low-gate-2.0,trans-2500,group-4,prior-off,prior-2"
case "$1" in
  ws-a)
    cd "$HOME/ghl/fanbudget-tuning-20261203"
    CACHE=out/cache/cs-ws.sqlite VERIFY=0 ./env/run_ws.sh 20 0,2,4,6,8,10,12,14,16-31 out/cachetest/a-ws.jsonl.gz \
      units/e2.json 0 4 "$fwd" ;;
  mac-d)
    cd "$repo"; snap=$(./env/snap.sh); mkdir -p out/cachetest/audit
    FBTUNE_FEATURE_AUDIT="$repo/out/cachetest/audit" caffeinate -i ./env/mac.sh "$snap/fbtune/play.py" units/e2.json \
      out/cachetest/d-mac.jsonl.gz --settings "$rev" --rr-max 4 --workers 10 --recycle 10 --reverse \
      > out/cachetest/d-mac.log 2>&1 ;;
  ws-t)
    # the table audit (fbtune/table_audit.py): no cache, settings reversed, on the workstation
    cd "$HOME/ghl/fanbudget-tuning-20261203"; snap=$(./env/snap.sh); mkdir -p out/cachetest/table-audit
    FBTUNE_TABLE_AUDIT="$PWD/out/cachetest/table-audit" taskset -c 0,2,4,6,8,10,12,14,16-31 ./env/ws.sh \
      "$snap/fbtune/play.py" units/e2.json out/cachetest/t-ws.jsonl.gz --settings "$rev" --rr-max 4 --workers 20 \
      --recycle 10 > out/cachetest/t-ws.log 2>&1 ;;
  mac-b|mac-c)
    cd "$repo"; snap=$(./env/snap.sh)
    v=1.0; [ "$1" = mac-c ] && v=0
    caffeinate -i ./env/mac.sh "$snap/fbtune/play.py" units/e2.json "out/cachetest/${1#mac-}-mac.jsonl.gz" \
      --settings "$rev" --rr-max 4 --workers 10 --recycle 10 --reverse --cache out/cache/cs-mac.sqlite \
      --cache-verify "$v" > "out/cachetest/${1#mac-}-mac.log" 2>&1 ;;
  *) echo "usage: $0 ws-a|mac-d|mac-b|mac-c|ws-t"; exit 2 ;;
esac
echo "cachetest $1 done $(date +%T)"

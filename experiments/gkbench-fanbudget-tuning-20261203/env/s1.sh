#!/usr/bin/env bash
# S1 (PLAN.md §5.1): the control and all 27 settings on E2 rr < 256, setting-major (play.py --order setting), so the
# settings that share the control's calls run after it and find them in the cache (amendment 1 note, RUNS.md 23:20).
# The control's 1,280 games are not part of the race (it compares with E2's fan21); they lead the cache and repeat
# Step 0 under the amended code (bar: all equal fan21). Order: the control, the settings that share its calls, then
# the settings whose every call differs (the Mac, in reverse, starts with those).
#   env/s1.sh ws      (on the workstation, detached by the caller)
#   env/s1.sh lap [W] [SETTING]  (the home laptop under Linux: forward from SETTING's first job, default trans-12000)
#   env/s1.sh mac [W] (on the Mac, after T; W workers, default 10; 8 while the kernel session uses its 4 threads)
set -eu
S1="control,est-logpair,low-margin-0.05,low-margin-0.01,rich-gate-2.0,rich-16,income-40,low-gate-1.5,low-gate-2.0,low-seq-z2,ord-12,ord-20,trans-2500,trans-5000,trans-12000,trans-20000,trans-40000,joint-x2,joint-half,prefix-0,prefix-2,prefix-8,group-4,prior-off,prior-0.5,prior-2,ord-8,ord-32"
case "$1" in
  ws)  cd "$HOME/ghl/fanbudget-tuning-20261203"
       ./env/run_ws.sh 24 0,2,4,6,8,10,12,14,16-31 out/s1/s1-ws.jsonl.gz units/e2.json 0 256 "$S1" --order setting ;;
  mac) here=$(cd "$(dirname "$0")" && pwd -P); cd "$here/.."
       ./env/run_mac.sh "${2:-10}" out/s1/s1-mac.jsonl.gz units/e2.json 0 256 "$S1" --order setting ;;
  lap) cd "$HOME/ghl/fanbudget-tuning-20261203"    # the home laptop under Linux, the workstation's layout and env
       CACHE=out/cache/lap-v2.sqlite ./env/run_ws.sh "${2:-20}" 0-31 out/s1/s1-lap.jsonl.gz units/e2.json 0 256 "$S1" \
         --order setting --rotate "${3:-trans-12000}" ;;
  *) echo "usage: $0 ws|mac [W]|lap [W] [ROTATE]"; exit 2 ;;
esac
echo "s1 $1 done $(date +%T)"

#!/usr/bin/env bash
# The capped run's transitions (amendment A15), one module each; run on the Mac. Each step only reads finished files and
# writes new ones; none starts a game except `launch`.
#   env/next.sh collect STAGE          copy the workstation's and the laptop's rows of STAGE to out/STAGE/{ws,lap}/ and
#                                      fetch every Colab block of STAGE; print the row files (comma-joined) on the last line
#   env/next.sh timing                 timing.py on T (and the tail panel, the cell's T games, when they exist)
#   env/next.sh after-s1               race.py after-s1 and after-s1-capped, factorial.py choose --max-levels 2,
#                                      stages/s2.jobs.json (the capped 4 on rr 256-511, the cell on rr < 512), the tail
#                                      panel's deals (out/tail/panel-units.json)
#   env/next.sh launch STAGE           commit stages/STAGE.jobs.json if new, copy the repo to the workstation and the
#                                      laptop, start the workstation (20 workers, cpus 0,2,...,14,16-27; 24 on
#                                      0,2,...,14,16-31 with FULL=1) and the laptop (18 workers, --rotate-frac 0.5),
#                                      start env/peer_sync4.sh for the stage; the Mac and the Colab slices are started
#                                      separately (env/stage.sh STAGE mac W; env/colab.sh pack-repo, code, slice)
#   env/next.sh after-s2               final.py --rr-max 512 on S1+S2 rows with the timing file; stages/confirm.jobs.json
#   env/next.sh confirm                confirm.py on the confirmation's rows, --complete-prefix confirm
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd -P); repo=$(cd "$here/.." && pwd -P)
cd "$repo"
py=<workspace>/<UINet venv python>
export FBTUNE_WORKSPACE=${FBTUNE_WORKSPACE:-$(cd "$repo/.." && pwd -P)}   # common.py (final.py's provenance) needs it, as env/mac.sh sets it
ws=(ssh -o ConnectTimeout=15 -o ServerAliveInterval=15 -o HostKeyAlias=<workstation> -i "<ssh key>" "<user>@<workstation>{WS_HOST:-<workstation>}")
wse="ssh -o ConnectTimeout=15 -o ServerAliveInterval=15 -o HostKeyAlias=<workstation> -i <ssh key>"
lap="$repo/env/lap.sh"
W=ghl/fanbudget-tuning-20261203          # relative to the remote home (a ~ here would expand on the Mac)
rows_of() {   # every row file of a stage on the Mac (own, copies, Colab blocks), comma-joined
  ls out/"$1"/"$1"-mac.jsonl.gz out/"$1"/ws/*.jsonl.gz out/"$1"/lap/*.jsonl.gz out/"$1"/colab/*.jsonl.gz 2>/dev/null | paste -sd, -
}
cmd=${1:?collect|timing|after-s1|launch|after-s2|confirm}
case "$cmd" in
  collect)
    st=${2:?STAGE}
    mkdir -p out/"$st"/ws out/"$st"/lap
    rsync -a -e "$wse" "<user>@<workstation>{WS_HOST:-<workstation>}:ghl/fanbudget-tuning-20261203/out/$st/$st-ws*" out/"$st"/ws/ 2>/dev/null || echo "workstation copy failed"
    rsync -a -e "ssh -o ConnectTimeout=10 -o BatchMode=yes -o HostKeyAlias=<laptop> -o UserKnownHostsFile=<laptop known_hosts> -i <ssh key> -o IdentitiesOnly=yes" "<user>@<laptop>:ghl/fanbudget-tuning-20261203/out/$st/$st-lap*" out/"$st"/lap/ 2>/dev/null || echo "laptop copy failed"
    for s in $(ls out/"$st"/colab/*.block.json 2>/dev/null | sed 's|.*/||; s|-b[0-9]*\.block\.json||' | sort -u); do
      bash env/colab.sh fetch "$s" | grep "^$s" || true
    done
    rows_of "$st"
    ;;
  timing)
    extra=$(ls out/tail/panel.jsonl.gz out/tail/t-cell.jsonl.gz 2>/dev/null | paste -sd, -)
    "$py" fbtune/timing.py "out/timing/t.jsonl.gz${extra:+,$extra}" out/timing/timing.json
    ;;
  after-s1)
    r=$(rows_of s1)
    [ -f out/timing/timing.json ] || { echo "no out/timing/timing.json (env/next.sh timing after T)"; exit 2; }
    "$py" fbtune/race.py after-s1 "$r" out/s1/after-s1.json --timing out/timing/timing.json || exit 3
    "$py" fbtune/race.py after-s1-capped "$r" out/s1/after-s1-capped.json --timing out/timing/timing.json || exit 3
    "$py" fbtune/factorial.py choose out/s1/after-s1.json out/s1/factorial-2.json --max-levels 2 > /dev/null || exit 3
    four=$("$py" -c "import json; print(','.join(json.load(open('out/s1/after-s1-capped.json'))['continue_']))")
    cell=$("$py" -c "import json; c=list(json.load(open('out/s1/factorial-2.json'))['new_cells']); print(c[0] if c else '')")
    echo "capped four: $four; cell: ${cell:-none}"
    if [ -n "$cell" ]; then
      "$py" fbtune/stages.py make s2 --settings "$four" --units e2 --rr 256:512 --and "$cell@0:512" || exit 3
    else
      "$py" fbtune/stages.py make s2 --settings "$four" --units e2 --rr 256:512 || exit 3
    fi
    mkdir -p out/tail
    "$py" fbtune/tail_panel.py "$r" out/tail/panel-units.json --settings "$four${cell:+,$cell}" || exit 3
    ;;
  launch)
    st=${2:?STAGE}
    git add "stages/$st.jobs.json" && git commit -q -m "stages/$st.jobs.json (A15)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" 2>/dev/null; git log --oneline | head -1
    bash env/sync_ws.sh && bash env/sync_lap.sh || exit 4
    if [ "${FULL:-0}" = 1 ]; then n=24; c=0,2,4,6,8,10,12,14,16-31; else n=20; c=0,2,4,6,8,10,12,14,16-27; fi
    "${ws[@]}" "cd $W && uptime && (setsid nohup bash env/stage.sh $st ws $n $c > /dev/null 2>&1 < /dev/null &) ; sleep 8; head -1 out/$st/$st-ws.log" < /dev/null
    "$lap" "cd $W && uptime && (setsid nohup bash env/stage.sh $st lap 18 0-31 --rotate-frac 0.5 > /dev/null 2>&1 < /dev/null &) ; sleep 8; head -1 out/$st/$st-lap.log" < /dev/null
    mkdir -p out/"$st"
    (caffeinate -i nice -n 10 bash env/peer_sync4.sh "out/$st/$st-mac.jsonl.gz" "out/$st/$st-ws.jsonl.gz" "out/$st/$st-lap.jsonl.gz" \
      > "out/$st/peer_sync4.log" 2>&1 < /dev/null &)
    echo "launched $st on ws ($n) and lap (18); peer_sync4 running; start the Mac and Colab slices separately"
    ;;
  after-s2)
    r="$(rows_of s1),$(rows_of s2)"
    sets=$("$py" -c "import json; d=json.load(open('stages/s2.jobs.json')); print(','.join(dict.fromkeys(s for s,_k,_u in d['jobs'])))")
    mkdir -p out/final
    "$py" fbtune/final.py "$r" out/timing/timing.json out/final/final.json --settings "$sets" --rr-max 512 || exit 3
    final=$("$py" -c "import json; print(json.load(open('out/final/final.json'))['final'])")
    sec=$("$py" -c "import json; d=json.load(open('out/final/final.json')); print(','.join(f'{c}:{v[\"choice\"]}' for c,v in d['per_collection'].items() if v['secondary_arm']))")
    echo "final: $final; secondary: ${sec:-none}"
    if [ "$final" = control ]; then echo "the final is the control: no confirmation (A15)"; exit 0; fi
    "$py" fbtune/stages.py make-confirm confirm --final "$final" ${sec:+--secondary "$sec"} || exit 3
    ;;
  confirm)
    r=$(rows_of confirm)
    final=$("$py" -c "import json; print(json.load(open('out/final/final.json'))['final'])")
    sec=$("$py" -c "import json; print(','.join(f'{c}:{a}' for c,a in json.load(open('stages/confirm.jobs.json'))['meta']['secondary'].items()))")
    mkdir -p out/confirm
    "$py" fbtune/confirm.py "$r" "$r" ${CONFIRM_OUT:-out/confirm/confirm.json} --final "$final" ${sec:+--secondary "$sec"} --complete-prefix confirm
    ;;
  *) sed -n 2,22p "$0"; exit 2 ;;
esac

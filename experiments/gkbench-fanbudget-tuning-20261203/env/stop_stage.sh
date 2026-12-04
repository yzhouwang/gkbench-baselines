#!/usr/bin/env bash
# env/stop_stage.sh STAGE: end every pool of STAGE on this machine: the process group of each `env/stage.sh STAGE ...`
# process gets TERM, then KILL after 10 s. Rows already written stay (one fsynced gzip member a game), and a later
# `env/stage.sh STAGE ...` resumes from them. The confirmation's hard stop (amendment A15); Colab blocks end with
# `env/colab.sh kill NAME`. Never kills its own process group, nor a group holding a Claude process.
# Evidence (results review P1): after the stop, one line per rows file of STAGE here: "ROWS <path> <bytes> <sha256>
# <last log line>"; exits 1 if a group holding the Claude app was skipped or any play.py of STAGE is left.
set -u
st=${1:?STAGE}
here=$(cd "$(dirname "$0")" && pwd -P); cd "$here/.."
me=$(ps -o pgid= -p $$ | tr -d ' ')
groups=$(ps -eo pgid=,args= | awk -v pat="env/stage.sh $st " 'index($0, pat) && !/awk/ {print $1}' | sort -u)
skipped=0; killed=""
[ -n "$groups" ] || echo "$(hostname -s): no pool of $st running"
for g in $groups; do
  if [ "$g" = "$me" ]; then echo "skip group $g: my own (a caller whose command line names the stage)"; continue; fi
  # the Claude app itself (not the .claude/shell-snapshots path every one of its shells carries, the Mac pool's included)
  if ps -eo pgid=,args= | awk -v g="$g" '$1 == g' | grep -q -e "claude.app/Contents" -e "/claude-code/[0-9]"; then
    echo "skip group $g: it holds the Claude app"; skipped=1; continue
  fi
  kill -TERM -- "-$g" 2>/dev/null && killed="$killed $g"
done
[ -n "$killed" ] && sleep 10
for g in $killed; do kill -KILL -- "-$g" 2>/dev/null; done
sleep 1
left=$(ps -eo args= | grep -c "[f]btune/play.py stages/$st.jobs.json")
for g in $killed; do          # the pool's spawn workers carry no play.py in their command line: count the groups too
  left=$((left + $(ps -eo pgid= | awk -v g="$g" '$1 == g' | wc -l)))
done
echo "$(hostname -s) $(date +%T): stopped $st (groups$killed); processes left (play.py, or in a stopped group): $left"
for f in out/"$st"/"$st"-*.jsonl.gz; do
  [ -f "$f" ] || continue
  sha=$( (sha256sum "$f" 2>/dev/null || shasum -a 256 "$f") | cut -c1-16)
  echo "ROWS $f $(wc -c < "$f" | tr -d ' ') $sha | $(tail -1 "${f%.jsonl.gz}.log" 2>/dev/null | cut -c1-60)"
done
[ "$skipped" = 0 ] && [ "$left" = 0 ]

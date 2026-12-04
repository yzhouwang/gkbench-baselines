#!/usr/bin/env bash
# One lane of the pilot's rest on the Mac (frontier/lane_plan2.py): env/lane.sh's loop with the Mac's runner
# (env/mac.sh: the Mac's engine and venv, nice 10), no CPU pinning, each item in its own process group (perl setsid),
# and the deadline enforced here (the Mac has no cap guard): at DEADLINE_EPOCH the running item's group gets TERM.
#   caffeinate -i env/lane_mac.sh LANE WORKERS QUEUE DEADLINE_EPOCH
# QUEUE lines: "STAGE SNAP A:B FOLDER" (# comments allowed), read again before each item; an item is done once it is
# in out/lanes/LANE.done. No item starts in the last 30 minutes before the deadline, and none once out/lanes/stop exists.
set -u
here=$(cd "$(dirname "$0")" && pwd -P); repo=$(cd "$here/.." && pwd -P)
cd "$repo"
lane=$1; workers=$2; queue=$3; deadline=$4
L=out/lanes; mkdir -p "$L"
log="$L/$lane.log"; touch "$L/$lane.done"
echo $$ > "$L/$lane.runner"
say() { echo "$(date '+%F %T') $*" >> "$log"; }
say "lane $lane workers $workers queue $queue deadline $(date -r "$deadline" '+%F %T')"
(
  while [ "$(date +%s)" -lt "$deadline" ]; do sleep 30; [ -f "$L/$lane.runner" ] || exit 0; done
  touch "$L/stop"
  p=$(cat "$L/$lane.pgid" 2>/dev/null) && kill -TERM -- "-$p" 2>/dev/null && say "deadline: TERM to group $p"
) &
watch=$!
while true; do
  [ -f "$L/stop" ] && { say "stop file: no more items"; break; }
  item=$(awk -v d="$L/$lane.done" 'BEGIN { while ((getline l < d) > 0) seen[l] = 1 } /^[^#]/ && NF >= 4 && !($0 in seen) { print; exit }' "$queue")
  [ -z "$item" ] && { say "queue done"; break; }
  [ "$(date +%s)" -gt $((deadline - 1800)) ] && { say "within 30 minutes of the deadline: no more items"; break; }
  read -r stage snap sl folder <<< "$item"
  [ -f "out/snap/$snap/fbtune/play.py" ] || { say "no snapshot $snap: lane stops"; break; }
  [ -f "stages/$stage.jobs.json" ] || { say "no stages/$stage.jobs.json: lane stops"; break; }
  [ -f "out/$folder/static.peer" ] || { say "no out/$folder/static.peer: lane stops"; break; }
  out="out/$folder/$stage-$lane-${sl/:/-}.jsonl.gz"
  cp "out/$folder/static.peer" "$out.peer"
  say "start $item -> $out"
  perl -MPOSIX -e 'POSIX::setsid(); exec @ARGV or die "exec: $!"' ./env/mac.sh "$repo/out/snap/$snap/fbtune/play.py" \
    "stages/$stage.jobs.json" "$out" --jobs --workers "$workers" --recycle 10 --slice "$sl" --peer-file "$out.peer" \
    > "${out%.jsonl.gz}.log" 2>&1 < /dev/null &
  pid=$!
  echo "$pid" > "$L/$lane.pgid"
  wait "$pid"; rc=$?
  rm -f "$L/$lane.pgid"
  say "end $item rc $rc | $(tail -1 "${out%.jsonl.gz}.log" | cut -c1-150)"
  echo "$item" >> "$L/$lane.done"
done
rm -f "$L/$lane.runner"
kill "$watch" 2>/dev/null
say "lane $lane exits"

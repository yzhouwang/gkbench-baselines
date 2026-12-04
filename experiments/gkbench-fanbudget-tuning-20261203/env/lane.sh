#!/usr/bin/env bash
# One lane of the pilot's rest on the workstation or the laptop (frontier/lane_plan.py; no Mac, no Colab, no claim
# loop between machines): play the queue's items one after another, each from its own code snapshot, with the
# stage's static peer file, 8 workers pinned to CPUS.
#   env/lane.sh LANE CPUS WORKERS QUEUE DEADLINE_EPOCH
# QUEUE lines: "STAGE SNAP A:B FOLDER" (# comments allowed). The file is read again before each item, so lines may
# be inserted while the lane runs; an item is done once it is in out/lanes/LANE.done. No item starts in the last
# 30 minutes before DEADLINE_EPOCH, and none starts once out/lanes/stop exists. out/lanes/cap_guard.py may pause the
# running item (SIGSTOP to its process group) to keep the machine within its thread cap.
set -u
here=$(cd "$(dirname "$0")" && pwd -P); repo=$(cd "$here/.." && pwd -P)
cd "$repo"
lane=$1; cpus=$2; workers=$3; queue=$4; deadline=$5
L=out/lanes; mkdir -p "$L"
log="$L/$lane.log"; touch "$L/$lane.done"
echo $$ > "$L/$lane.runner"
say() { echo "$(date '+%F %T') $*" >> "$log"; }
say "lane $lane cpus $cpus workers $workers queue $queue deadline $(date -d @"$deadline" '+%F %T' 2>/dev/null || echo "$deadline")"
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
  setsid taskset -c "$cpus" ./env/ws.sh "$repo/out/snap/$snap/fbtune/play.py" "stages/$stage.jobs.json" "$out" --jobs \
    --workers "$workers" --recycle 10 --slice "$sl" --peer-file "$out.peer" > "${out%.jsonl.gz}.log" 2>&1 < /dev/null &
  pid=$!
  echo "$pid" > "$L/$lane.pgid"
  wait "$pid"; rc=$?
  rm -f "$L/$lane.pgid"
  say "end $item rc $rc | $(tail -1 "${out%.jsonl.gz}.log" | cut -c1-150)"
  echo "$item" >> "$L/$lane.done"
done
rm -f "$L/$lane.runner"
say "lane $lane exits"

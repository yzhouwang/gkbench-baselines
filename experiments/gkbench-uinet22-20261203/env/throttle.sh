#!/usr/bin/env bash
# Memory throttle for a pipeline run on the workstation: pause workers instead of killing them.
#   env/throttle.sh LOW_MB HIGH_MB MIN_RUNNING SUPERVISE_LOG      (run on the workstation, detached)
# Every 20 s: below LOW_MB available, SIGSTOP the running worker with the least memory (it grows no further and
# keeps its unit), keeping at least MIN_RUNNING running; above HIGH_MB, SIGCONT the paused worker with the most
# memory (the furthest along). The run is the last "started pgid" in SUPERVISE_LOG; workers are its spawn_main
# processes. Why: a restart replays the units that were in flight, which are length-biased (long, memory-heavy), all
# at once, and the next restart kills them again (units started 4-6 times by 06:25). Pausing never loses work.
set -u
low=$1; high=$2; minrun=$3; slog=$4
log="$slog.throttle"
say() { echo "$(date '+%F %T') $*" >> "$log"; }
say "throttle on: pause below $low MiB, resume above $high MiB, keep $minrun running"
while :; do
  pg=$(awk '/started pgid/ {p=$NF} END {print p}' "$slog")
  grep -q "supervisor ends" "$slog" && { say "supervisor ended; throttle ends"; exit 0; }
  avail=$(awk '/^MemAvailable:/ {print int($2 / 1024)}' /proc/meminfo)
  # pid state rss for the run's workers
  ws=$(ps -eo pid=,pgid=,stat=,rss=,args= | awk -v pg="$pg" '$2==pg && /spawn_main/ && !/resource_tracker/ {print $1, substr($3,1,1), $4}')
  running=$(echo "$ws" | awk '$2!="T" && NF' | wc -l)
  if [ "$avail" -lt "$low" ] && [ "$running" -gt "$minrun" ]; then
    p=$(echo "$ws" | awk '$2!="T" && NF' | sort -k3 -n | head -n 1 | awk '{print $1}')
    [ -n "$p" ] && kill -STOP "$p" && say "pause $p ($avail MiB available, $((running - 1)) running)"
  elif [ "$avail" -gt "$high" ]; then
    p=$(echo "$ws" | awk '$2=="T"' | sort -k3 -nr | head -n 1 | awk '{print $1}')
    [ -n "$p" ] && kill -CONT "$p" && say "resume $p ($avail MiB available)"
  fi
  sleep 20
done

#!/usr/bin/env bash
# Keep a long pipeline run on the workstation inside memory: when MemAvailable falls below MIN_MB, stop the run's
# process group and start the same command again. The run resumes from its own rows (gen_r.py and play_eval.py skip
# the units already in OUT and repair a torn last row), so nothing is relabelled or replayed except the units that
# were in flight. Why: the cached kernel's per-process state cache grows with every unit (about 2 GB a worker an
# hour on the label run), and 24 workers would exhaust the machine, which also serves the user's TTS.
#   env/supervise.sh MIN_MB PGID CPUS LOG SCRIPT [ARGS...]    (run on the workstation, detached; PGID = the running
#                                                             run's process group, or 0 to start it here)
# Every restart is a line in LOG.supervise; the stopped run's log is kept as LOG.YYYYmmdd-HHMMSS. Ends when LOG has a DONE line.
set -u
min=$1; pgid=$2; cpus=$3; log=$4; shift 4
cd "$HOME/ghl/uinet22-20261203"
slog="$log.supervise"
say() { echo "$(date '+%F %T') $*" >> "$slog"; }
start() {
  setsid nohup taskset -c "$cpus" ./env/ws.sh "$@" > "$log" 2>&1 < /dev/null &
  pgid=$!
  say "started pgid $pgid"
}
[ "$pgid" = 0 ] && start "$@"
say "watching pgid $pgid, restart below $min MiB available"
n=0
while :; do
  if grep -q '^DONE' "$log" 2>/dev/null; then say "DONE seen; supervisor ends"; exit 0; fi
  avail=$(awk '/^MemAvailable:/ {print int($2 / 1024)}' /proc/meminfo)
  if [ "$avail" -lt "$min" ]; then
    n=$((n + 1))
    say "restart $n: $avail MiB available; stopping pgid $pgid"
    kill -TERM -- "-$pgid" 2>/dev/null
    for _ in $(seq 60); do pgrep -g "$pgid" > /dev/null || break; sleep 1; done
    pgrep -g "$pgid" > /dev/null && { say "SIGKILL pgid $pgid"; kill -KILL -- "-$pgid" 2>/dev/null; sleep 2; }
    mv "$log" "$log.$(date +%Y%m%d-%H%M%S)"      # a time stamp: a new supervisor never overwrites an old log
    start "$@"
    sleep 120
  fi
  sleep 30
done

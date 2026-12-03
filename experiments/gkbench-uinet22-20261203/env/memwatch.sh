# Sent to the workstation as `ssh host 'bash -s' < env/memwatch.sh` (no command line carries a pattern): one line a
# minute while MemAvailable is under 8,000 MiB, and one line an hour regardless.
n=0
while true; do
  a=$(awk '/^MemAvailable:/ {print int($2 / 1024)}' /proc/meminfo)
  if [ "$a" -lt 8000 ] || [ $((n % 60)) -eq 0 ]; then echo "ws memory available ${a} MiB"; fi
  n=$((n + 1))
  sleep 60
done

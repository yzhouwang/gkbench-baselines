#!/usr/bin/env bash
# A registered read made on the workstation, not on the Mac (the user, 2026-12-04 18:1x: no work on the Mac).
#   env/read_ws.sh NAME BOUND --arms A,B [reader args]
# 1. the laptop's and the workstation's lane rows are copied to the Mac (out/FOLDER/lap/, out/FOLDER/ws/), checked by
#    sha256; 2. a mirror of the reader's inputs (code, units, stage lists, out/confirm, out/pilot*, the reads log) is
#    unpacked fresh in ~/ghl/fbt-read on the workstation; 3. frontier/pilot_read2.py runs there at nice 10 on one
#    P-core (the lanes hold 16-31); 4. its JSON, its printout (out/frontier/read-NAME.txt) and the new reads-log line
#    come back to the Mac. LAP_HOST as in env/lap.sh.
set -eu
here=$(cd "$(dirname "$0")" && pwd -P); repo=$(cd "$here/.." && pwd -P)
cd "$repo"
name=$1; shift
export LAP_HOST=${LAP_HOST:-<user>@<laptop>}
W='~/ghl/fanbudget-tuning-20261203'
for folder in pilot-reuse pilot-stack pilot-nr3 pilot-nr pilot-sel pilot-nr5; do
  for f in $(./env/lap.sh "cd $W && ls out/$folder/*-lap-*.jsonl.gz 2>/dev/null" || true); do
    mkdir -p "out/$folder/lap"; d="out/$folder/lap/$(basename "$f")"
    h=$(./env/lap.sh "cp $W/$f ~/.fbt-snap.gz && sha256sum ~/.fbt-snap.gz | cut -c1-64")     # a still-growing file:
    ./env/lap.sh "cat ~/.fbt-snap.gz" > "$d.tmp" && mv "$d.tmp" "$d"                           # one frozen copy
    [ "$h" = "$(shasum -a 256 "$d" | cut -c1-64)" ] || { echo "sha mismatch $f"; exit 1; }
    ./env/lap.sh "if [ -f $W/$f.failed ]; then cat $W/$f.failed; fi" > "$d.failed"; [ -s "$d.failed" ] || rm -f "$d.failed"
  done
  for f in $(./env/wsh.sh "cd $W && ls out/$folder/*-ws-[AB]-*.jsonl.gz 2>/dev/null" || true); do
    mkdir -p "out/$folder/ws"; d="out/$folder/ws/$(basename "$f")"
    h=$(./env/wsh.sh "cp $W/$f ~/.fbt-snap.gz && sha256sum ~/.fbt-snap.gz | cut -c1-64")
    ./env/wsh.sh "cat ~/.fbt-snap.gz" > "$d.tmp" && mv "$d.tmp" "$d"
    [ "$h" = "$(shasum -a 256 "$d" | cut -c1-64)" ] || { echo "sha mismatch $f"; exit 1; }
    ./env/wsh.sh "if [ -f $W/$f.failed ]; then cat $W/$f.failed; fi" > "$d.failed"; [ -s "$d.failed" ] || rm -f "$d.failed"
  done
done
t=$(mktemp)
COPYFILE_DISABLE=1 tar --no-xattrs -cf "$t" --exclude '*.peer' --exclude '*.started' --exclude '*.log' --exclude '*.tmp' \
  fbtune frontier units/confirm.json stages $(ls -d out/confirm out/pilot out/pilot-* 2>/dev/null) out/frontier/*.json 2>/dev/null
./env/wsh.sh 'rm -rf ~/ghl/fbt-read && mkdir -p ~/ghl/fbt-read && cd ~/ghl/fbt-read && tar xf - 2>/dev/null' < "$t"
rm -f "$t"
./env/wsh.sh 'cat > ~/ghl/fbt-read/frontier/results/reads.log' < frontier/results/reads.log    # the tar leaves out *.log
n0=$(wc -l < frontier/results/reads.log)
./env/wsh.sh "cd ~/ghl/fbt-read && nice -n 10 taskset -c 0-3 ~/ghl/fairjudge-20261202/venv/bin/python frontier/pilot_read2.py $*" > "out/frontier/read-$name.txt" 2>&1
./env/wsh.sh "cd ~/ghl/fbt-read && tail -n +$((n0 + 1)) frontier/results/reads.log" > /tmp/read_ws_new.$$
cat /tmp/read_ws_new.$$ >> frontier/results/reads.log
for j in $(awk '{print $NF}' /tmp/read_ws_new.$$); do ./env/wsh.sh "cat ~/ghl/fbt-read/out/frontier/$j" > "out/frontier/$j"; done
rm -f /tmp/read_ws_new.$$
echo "read $name done: out/frontier/read-$name.txt"

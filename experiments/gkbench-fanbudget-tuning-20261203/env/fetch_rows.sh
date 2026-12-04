#!/usr/bin/env bash
# Copy the laptop's and the workstation's lane rows of the named folders to the Mac (out/FOLDER/lap/, out/FOLDER/ws/),
# each from one frozen copy, checked by sha256 (env/read_ws.sh's step 1, for any folder).
#   env/fetch_rows.sh FOLDER ...          LAP_HOST as in env/lap.sh
set -eu
here=$(cd "$(dirname "$0")" && pwd -P); repo=$(cd "$here/.." && pwd -P)
cd "$repo"
export LAP_HOST=${LAP_HOST:-<user>@<laptop>}
W='~/ghl/fanbudget-tuning-20261203'
for folder in "$@"; do
  for f in $(./env/lap.sh "cd $W && ls out/$folder/*-lap-*.jsonl.gz 2>/dev/null" || true); do
    mkdir -p "out/$folder/lap"; d="out/$folder/lap/$(basename "$f")"
    h=$(./env/lap.sh "cp $W/$f ~/.fbt-snap.gz && sha256sum ~/.fbt-snap.gz | cut -c1-64")
    ./env/lap.sh "cat ~/.fbt-snap.gz" > "$d.tmp" && mv "$d.tmp" "$d"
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
echo "fetched: $*"

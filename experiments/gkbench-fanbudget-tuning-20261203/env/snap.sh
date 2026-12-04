#!/usr/bin/env bash
# Freeze the code a run uses: copy fbtune/ to out/snap/<sha256 of its files>/fbtune and print that directory.
# Runs start their scripts from the snapshot, so editing the repo never reaches a running pool's new workers
# (2026-12-03 22:39: a recycled worker imported an edited play.py and the Mac's Step 0 pool failed).
set -eu
here=$(cd "$(dirname "$0")" && pwd -P); repo=$(cd "$here/.." && pwd -P)
cd "$repo"
# the runtime pins travel with the code (fbtune/runtime.py reads env/runtime-pins.json next to fbtune/)
if command -v sha256sum >/dev/null; then h=$(cat fbtune/*.py env/runtime-pins.json | sha256sum | cut -c1-12); else h=$(cat fbtune/*.py env/runtime-pins.json | shasum -a 256 | cut -c1-12); fi
dst="$repo/out/snap/$h"
if [ ! -d "$dst/fbtune" ]; then
  mkdir -p "$dst/fbtune" "$dst/env"
  cp fbtune/*.py "$dst/fbtune/"
  cp env/runtime-pins.json "$dst/env/"
  chmod -R a-w "$dst/fbtune" "$dst/env"
fi
echo "$dst"

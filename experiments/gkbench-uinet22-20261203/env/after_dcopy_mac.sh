#!/usr/bin/env bash
# Mac side of the pilot's label hand-over: once both label runs are DONE, copy the Mac's final rows (and refused
# units) to the workstation, then write out/dcopy-mac/FINAL there (env/after_dcopy_ws.sh starts on it).
#   WS_HOST=... nohup env/after_dcopy_mac.sh > out/dcopy-mac/after.log 2>&1 &
set -eu
repo=$(cd "$(dirname "$0")/.." && pwd -P)
cd "$repo"
host=${WS_HOST:-<workstation>}
key="<ssh key>"
ws=(ssh -o ConnectTimeout=15 -o HostKeyAlias=<workstation> -o ServerAliveInterval=30 -i "$key" "<user>@<workstation>")
R=ghl/uinet22-20261203
say() { echo "$(date '+%F %T') $*"; }
say "waiting for both label runs"
until grep -q '^DONE' out/dcopy-mac/d.log 2>/dev/null && "${ws[@]}" "grep -q '^DONE' ~/$R/out/dcopy/d.log" < /dev/null 2>/dev/null; do
  sleep 30
done
grep '^DONE' out/dcopy-mac/d.log
files=(out/dcopy-mac/d.jsonl.gz out/dcopy-mac/d.jsonl.gz.manifest.json)
[ -f out/dcopy-mac/d.jsonl.gz.failed ] && files+=(out/dcopy-mac/d.jsonl.gz.failed)
rsync -a -e "ssh -o ConnectTimeout=15 -o HostKeyAlias=<workstation> -i $key" "${files[@]}" "<user>@<workstation>:$R/out/dcopy-mac/"
local_sha=$(shasum -a 256 out/dcopy-mac/d.jsonl.gz | cut -d' ' -f1)
remote_sha=$("${ws[@]}" "sha256sum ~/$R/out/dcopy-mac/d.jsonl.gz" < /dev/null | cut -d' ' -f1)
[ "$local_sha" = "$remote_sha" ] || { say "sha mismatch after copy"; exit 1; }
"${ws[@]}" "echo $local_sha > ~/$R/out/dcopy-mac/FINAL" < /dev/null
say "FINAL written ($local_sha)"
echo "DONE after_dcopy_mac"

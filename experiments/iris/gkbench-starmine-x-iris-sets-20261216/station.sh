#!/bin/bash
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
cd "$here/../gkbench-asp-race-fast-20261212"
exec bash env.sh "$here/hosted.py" "$@"

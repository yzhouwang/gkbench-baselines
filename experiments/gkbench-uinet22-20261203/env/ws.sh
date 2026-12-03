#!/usr/bin/env bash
# Workstation: the fair judge's mirror (~/ghl/fairjudge-20261202, the dev tree's layout), the rules-67 engine and SDK
# of ~/ghl/gkbench-full-20261201, the Linux memo kernel, the mirror's venv. This repo is synced to ~/ghl/uinet22-20261203.
set -eu
repo="$HOME/ghl/uinet22-20261203"
base="$HOME/ghl/fairjudge-20261202"
full="$HOME/ghl/gkbench-full-20261201"
export UINET22_WORKSPACE="$base"
export GKMS_ROOT="$full/engine"
export PYTHONPATH="$full/sdk"
export GKMSCLIGPU_LIB="$full/gkbench-p3-research-20261201/exact/libgkmscore-cached.so"
export UINET_NATIVE_LIB="$GKMSCLIGPU_LIB"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
# glibc raises its mmap threshold after the first free of a large block, so the engine's 331 KB states then come from
# a heap that fragments and is never returned: a label worker reached ~4 GB here where the Mac's stays near 1.2 GB.
# A fixed threshold keeps every such state its own mapping, returned on free. Allocation only; results do not change.
export GLIBC_TUNABLES=glibc.malloc.mmap_threshold=262144
# Tried and dropped (06:10-06:16): the system's tcmalloc_minimal made it worse (about 4 GB a minute for 24 workers
# after a start, against 1.5 with this threshold).
script="$1"; shift
case "$script" in /*) ;; *) script="$repo/pipeline/$script" ;; esac
exec nice -n 10 "$base/venv/bin/python" -u "$script" "$@"

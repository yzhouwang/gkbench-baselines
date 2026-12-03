#!/usr/bin/env bash
# Mac: the rules-67 SDK and engine of the GKBench studies, the memo kernel, the UINet venv (no torch, no zstandard).
set -eu
here=$(cd "$(dirname "$0")" && pwd -P)
repo=$(cd "$here/.." && pwd -P)
work=$(cd "$repo/.." && pwd -P)
export UINET22_WORKSPACE="$work"
export GKMS_ROOT=<rules-67 GKMS_ROOT>
export PYTHONPATH=<GKBench SDK>:<python deps>
export GKMSCLIGPU_LIB="$work/gkbench-p3-research-20261201/exact/libgkmscore-memo.dylib"
export UINET_NATIVE_LIB="$GKMSCLIGPU_LIB"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
script="$1"; shift
case "$script" in /*) ;; *) script="$repo/pipeline/$script" ;; esac
exec "$work/third_party/gkmsuinet/venv/bin/python" -u "$script" "$@"

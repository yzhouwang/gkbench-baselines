#!/usr/bin/env bash
# Mac: the rules-67 SDK and engine of the GKBench studies, the memo kernel, the UINet venv (as uinet22-20261203/env/mac.sh).
set -eu
here=$(cd "$(dirname "$0")" && pwd -P)
repo=$(cd "$here/.." && pwd -P)
work=$(cd "$repo/.." && pwd -P)
export FBTUNE_WORKSPACE="$work"
export GKMS_ROOT=<rules-67 root>
export PYTHONPATH=<benchmark SDK>:<python deps>
export KERNEL_LIB="$work/<kernel build dir>/exact/<native kernel>"
export UINET_NATIVE_LIB="$KERNEL_LIB"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
script="$1"; shift
case "$script" in /*) ;; *) script="$repo/fbtune/$script" ;; esac
exec nice -n 10 "$work/<UINet venv python>" -u "$script" "$@"

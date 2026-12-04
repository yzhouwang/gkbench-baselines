#!/usr/bin/env bash
# Workstation: the fair judge's mirror (~/ghl/fairjudge-20261202, the dev tree's layout), the rules-67 engine and SDK
# of ~/ghl/gkbench-full-20261201, the Linux memo kernel, the mirror's venv (as uinet22-20261203/env/ws.sh).
# This repo is synced to ~/ghl/fanbudget-tuning-20261203.
set -eu
repo="$HOME/ghl/fanbudget-tuning-20261203"
base="$HOME/ghl/fairjudge-20261202"
full="$HOME/ghl/gkbench-full-20261201"
export FBTUNE_WORKSPACE="$base"
export FBTUNE_MODEL22="$HOME/ghl/uinet22-models/v22/uinet22.onnx"
export GKMS_ROOT="$full/engine"
export PYTHONPATH="$full/sdk"
export KERNEL_LIB="$full/<kernel build dir>/exact/<native kernel>"
export UINET_NATIVE_LIB="$KERNEL_LIB"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
# glibc mmap threshold: keeps the engine's large states as their own mappings, returned on free (uinet22 RUNS.md).
export GLIBC_TUNABLES=glibc.malloc.mmap_threshold=262144
script="$1"; shift
case "$script" in /*) ;; *) script="$repo/fbtune/$script" ;; esac
exec nice -n 10 "$base/venv/bin/python" -u "$script" "$@"

#!/usr/bin/env bash
# Workstation training environment (the user, 2026-12-03 ~08:45: "I'll leave soon, so move all jobs to the
# workstation"; no new install, so no ONNX export here). Python and torch are an existing venv's, used read-only
# (~/strands-decider/venv: torch 2.14.1+cu130, sm_120); zstandard comes from the group venv's copy through a
# symlink directory; the uinet package is the group tree's (dca1d5a, identical to the Mac's copy); engine, native
# core and master tables are the rules-67 tree the label workers use. Neither tree is edited.
#   env/ws_train.sh SCRIPT_OR_-m ARGS...      (run on the workstation, from the repo)
set -eu
full="$HOME/ghl/gkbench-full-20261201"
L="$full/gkbench-p3-research-20261201/exact/libgkmscore-cached.so"
export GKMSCLIGPU_LIB=$L UINET_NATIVE_LIB=$L GKMS_ROOT="$full/engine" UINET_PROJECT="$full/engine"
export PYTHONPATH="$HOME/ghl/GKMSProject/GKMSUINet:$full/engine:$full/sdk:$HOME/ghl/uinet22-train-extra"
th=${UINET22_THREADS:-1}
export OMP_NUM_THREADS=$th MKL_NUM_THREADS=$th OPENBLAS_NUM_THREADS=$th
exec nice -n 10 "$HOME/strands-decider/venv/bin/python" -B "$@"

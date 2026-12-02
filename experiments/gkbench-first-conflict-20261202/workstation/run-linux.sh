#!/usr/bin/env bash
set -eu
root="$HOME/ghl/gkbench-full-20261201"
prior="$HOME/ghl/fairjudge-20261202"
export GKMS_ROOT="$root/engine" PYTHONPATH="$root/sdk"
export GKMSCLIGPU_LIB="$root/gkbench-p3-research-20261201/exact/libgkmscore-cached.so"
export UINET_NATIVE_LIB="$GKMSCLIGPU_LIB" GKMS_UINET_MODEL="$prior/third_party/gkmsuinet/repo/model/gkms_uinet.onnx"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
here=$(cd "$(dirname "$0")" && pwd -P)
exec "$prior/venv/bin/python" -u "$here/measure.py" "$here/lan.json" "$@"

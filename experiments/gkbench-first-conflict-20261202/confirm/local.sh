#!/usr/bin/env bash
set -eu
here=$(cd "$(dirname "$0")" && pwd)
ws=$(cd "$here/../.." && pwd)
export GKMS_ROOT=/private/tmp/gkbench-p3-rules67
export PYTHONPATH=/private/tmp/gkbench-p3-sdk-20261201:/private/tmp/gkbench-p3-pydeps
export GKMSCLIGPU_LIB="$ws/gkbench-p3-research-20261201/exact/libgkmscore-memo.dylib"
if [[ "$1" == report.py ]]; then export GKMSCLIGPU_LIB="$GKMS_ROOT/GakumasCLI/native/build/libgkmscore.dylib"; fi
export UINET_NATIVE_LIB="$GKMSCLIGPU_LIB" GKMS_UINET_MODEL="$ws/third_party/gkmsuinet/repo/model/gkms_uinet.onnx"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
exec "$ws/third_party/gkmsuinet/venv/bin/python" "$here/$@"

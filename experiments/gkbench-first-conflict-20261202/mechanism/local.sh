#!/usr/bin/env bash
set -eu
directory=$(cd "$(dirname "$0")" && pwd)
work=$(cd "$directory/../.." && pwd)
export GKMS_ROOT=/private/tmp/gkbench-p3-rules67
export PYTHONPATH=/private/tmp/gkbench-p3-sdk-20261201:/private/tmp/gkbench-p3-pydeps
export GKMSCLIGPU_LIB="$work/gkbench-p3-research-20261201/exact/libgkmscore-memo.dylib"
export UINET_NATIVE_LIB="$GKMSCLIGPU_LIB"
export GKMS_UINET_MODEL="$work/third_party/gkmsuinet/repo/model/gkms_uinet.onnx"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
entry="$1"; shift
exec "$work/third_party/gkmsuinet/venv/bin/python" "$directory/$entry" "$@"

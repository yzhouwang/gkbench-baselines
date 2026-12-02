#!/bin/bash
set -eu
d=$(cd "$(dirname "$0")" && pwd -P)
root=$(cd "$d/../.." && pwd -P)
export GKMS_ROOT=/private/tmp/gkbench-p3-rules67 PYTHONPATH=/private/tmp/gkbench-p3-sdk-20261201:/private/tmp/gkbench-p3-pydeps
export GKMS_UINET_MODEL="$root/third_party/gkmsuinet/repo/model/gkms_uinet.onnx"
export GKMSCLIGPU_LIB="$d/libgkmscore-draw.dylib"
if [[ "$1" == verify.py ]]; then export GKMSCLIGPU_LIB="$GKMS_ROOT/GakumasCLI/native/build/libgkmscore.dylib"; fi
export UINET_NATIVE_LIB="$GKMSCLIGPU_LIB" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
exec "$root/third_party/gkmsuinet/venv/bin/python" -u "$d/$1" "${@:2}"

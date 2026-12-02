#!/bin/bash
set -eu
here=$(cd "$(dirname "$0")" && pwd -P)
workspace=$(cd "$here/../.." && pwd -P)
export GKMS_ROOT=/private/tmp/gkbench-p3-rules67 PYTHONPATH=/private/tmp/gkbench-p3-sdk-20261201:/private/tmp/gkbench-p3-pydeps
export GKMS_UINET_MODEL="$workspace/third_party/gkmsuinet/repo/model/gkms_uinet.onnx"
export GKMSCLIGPU_LIB="$GKMS_ROOT/GakumasCLI/native/build/libgkmscore.dylib" UINET_NATIVE_LIB="$GKMS_ROOT/GakumasCLI/native/build/libgkmscore.dylib"
export GK_TAIL_PANEL=extension OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
exec "$workspace/third_party/gkmsuinet/venv/bin/python" -u "$here/$1" "${@:2}"

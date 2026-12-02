#!/bin/bash
set -eu
here=$(cd "$(dirname "$0")" && pwd -P)
workspace=$(cd "$here/../.." && pwd -P)
export GKMS_ROOT=/private/tmp/gkbench-p3-rules67 PYTHONPATH=/private/tmp/gkbench-p3-sdk-20261201:/private/tmp/gkbench-p3-pydeps
export GKMS_UINET_MODEL="$workspace/third_party/gkmsuinet/repo/model/gkms_uinet.onnx"
case "$1" in
 prepare.py|select_extension.py) kernel="$workspace/gkbench-draw-value-20261202/labels/libgkmscore-draw.dylib" ;;
 inverse_check.py) kernel="$workspace/gkbench-draw-value-20261202/labels/libgkmscore-inverse.dylib" ;;
 *) kernel="$GKMS_ROOT/GakumasCLI/native/build/libgkmscore.dylib" ;;
esac
export GKMSCLIGPU_LIB="$kernel" UINET_NATIVE_LIB="$kernel"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
exec "$workspace/third_party/gkmsuinet/venv/bin/python" -u "$here/$1" "${@:2}"

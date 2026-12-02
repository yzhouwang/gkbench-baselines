#!/usr/bin/env bash
# All scored challenger arms share the exact same compiled engine. The separately
# frozen release FanBudget uses its parity-tested accelerated binary via env.sh.
set -eu
here=$(cd "$(dirname "$0")" && pwd -P)
root=$(cd "$here/../.." && pwd -P)
export GKMS_ROOT=/private/tmp/gkbench-p3-rules67
export PYTHONPATH=/private/tmp/gkbench-p3-sdk-20261201:/private/tmp/gkbench-p3-pydeps
export GKMSCLIGPU_LIB="$here/../native/libgkmscore-info.dylib" UINET_NATIVE_LIB="$here/../native/libgkmscore-info.dylib"
export GKMS_UINET_MODEL="$root/third_party/gkmsuinet/repo/model/gkms_uinet.onnx"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
script=$1;shift
exec "$root/third_party/gkmsuinet/venv/bin/python" -u "$here/$script" "$@"

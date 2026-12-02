#!/usr/bin/env bash
set -eu
here=$(cd "$(dirname "$0")" && pwd -P)
root=$(cd "$here/../.." && pwd -P)
if [[ $(uname -s) == Darwin ]]; then
  export GKMS_ROOT=/private/tmp/gkbench-p3-rules67
  export PYTHONPATH=/private/tmp/gkbench-p3-sdk-20261201:/private/tmp/gkbench-p3-pydeps
  export GKMSCLIGPU_LIB="$root/gkbench-p3-research-20261201/exact/libgkmscore-memo.dylib"
  export GKMS_UINET_MODEL="$root/third_party/gkmsuinet/repo/model/gkms_uinet.onnx"
  interpreter="$root/third_party/gkmsuinet/venv/bin/python"
  if [[ "$1" == 'report.py' || "$1" == audit*.py ]]; then export GKMSCLIGPU_LIB="$GKMS_ROOT/GakumasCLI/native/build/libgkmscore.dylib"; fi
else
  full="$HOME/ghl/gkbench-full-20261201"
  previous="$HOME/ghl/fairjudge-20261202"
  export GKMS_ROOT="$full/engine" PYTHONPATH="$full/sdk"
  export GKMSCLIGPU_LIB="$full/gkbench-p3-research-20261201/exact/libgkmscore-cached.so"
  export GKMS_UINET_MODEL="$previous/third_party/gkmsuinet/repo/model/gkms_uinet.onnx"
  interpreter="$previous/venv/bin/python"
fi
export UINET_NATIVE_LIB="$GKMSCLIGPU_LIB" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
script="$1"; shift
exec "$interpreter" -u "$here/$script" "$@"

#!/usr/bin/env bash
set -eu
here=$(cd "$(dirname "$0")" && pwd -P)
root=$(cd "$here/../.." && pwd -P)
if [[ $(uname -s) == Darwin ]]; then
 export GKMS_ROOT=/private/tmp/gkbench-p3-rules67 PYTHONPATH=/private/tmp/gkbench-p3-sdk-20261201:/private/tmp/gkbench-p3-pydeps
 export GKMS_UINET_MODEL="$root/third_party/gkmsuinet/repo/model/gkms_uinet.onnx"
 interpreter="$root/third_party/gkmsuinet/venv/bin/python";ext=dylib
else
 full="$HOME/ghl/gkbench-full-20261201";prev="$HOME/ghl/fairjudge-20261202"
 export GKMS_ROOT="$full/engine" PYTHONPATH="$full/sdk"
 export GKMS_UINET_MODEL="$prev/third_party/gkmsuinet/repo/model/gkms_uinet.onnx"
 interpreter="$prev/venv/bin/python";ext=so
fi
export GKMSCLIGPU_LIB="$root/gkbench-information-penalty-20261202/native/libgkmscore-info.$ext" UINET_NATIVE_LIB="$root/gkbench-information-penalty-20261202/native/libgkmscore-info.$ext"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
exec "$interpreter" -u "$here/$1" "${@:2}"

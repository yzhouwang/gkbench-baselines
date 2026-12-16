#!/bin/bash
set -eu
cd "$(dirname "$0")"
if [ ! -d zstandard ]; then ln -s "$HOME/ghl/mainwheel/venv/lib/python3.12/site-packages/zstandard" zstandard; fi
full="$HOME/ghl/gkbench-full-20261201"
old="$HOME/ghl/gkbench-s2-official-hif-pro-20261205"
export GKMS_ROOT="$full/engine" GKMSCLIGPU_LIB="$HOME/ghl/gkbench-starmine-x-prism-20261211/routed/native/linux-x86_64/candidate.so"
export UINET_NATIVE_LIB="$GKMSCLIGPU_LIB" PRL_QUESTIONS="$PWD/questions"
export RLS_REPO="$PWD/vendor" PRL_REPO="$PWD/vendor" PRL_S2_RELEASE="$PWD/vendor"
export PYTHONPATH="$PWD/../hosted-helper:$PWD:$PWD/vendor:$full/sdk:$old/hosted-deps:$old:$HOME/ghl/fairjudge-20261202/venv/lib/python3.12/site-packages"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 BLIS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONHASHSEED=0
export GLIBC_TUNABLES=glibc.malloc.mmap_threshold=262144
exec "$HOME/strands-decider/venv/bin/python" -Bu "$@"

#!/usr/bin/env bash
# Mac training environment: anaconda Python (torch 2.6 with MPS, onnx, onnxruntime, zstandard).
# The uinet package is the group's private tree's (pinned commit: its train.py has --gate; its uinet/ differs from the rules-67 copy only
# in train.py and evaluate.py); engine, native core and master tables come from the rules-67 tree (UINET_PROJECT),
# the tree GKBench's referee and the public encoder read. Neither tree is edited.
set -eu
L=<workspace>/gkbench-p3-research-20261201/exact/libgkmscore-memo.dylib
export GKMSCLIGPU_LIB=$L UINET_NATIVE_LIB=$L GKMS_ROOT=<rules-67 GKMS_ROOT>
export UINET_PROJECT=<rules-67 GKMS_ROOT>
export PYTHONPATH=<group tree>/<net package>:<rules-67 GKMS_ROOT>:<GKBench SDK>:<python deps>
export PYTORCH_ENABLE_MPS_FALLBACK=0
exec /opt/anaconda3/bin/python3 -B "$@"

"""Run the group's trainer (python -m uinet.train ARGS) with this process's CUDA memory capped, so a training run on
the workstation's GPU can never take memory the resident TTS needs. The trainer itself is not edited.

    env/ws_train.sh train/cuda_cap.py GIB ARGS...      (the trainer's own arguments, --device cuda)
"""
import runpy
import sys

import torch

gib = float(sys.argv[1])
total = torch.cuda.get_device_properties(0).total_memory
torch.cuda.set_per_process_memory_fraction(min(1.0, gib * 2**30 / total), 0)
sys.argv = ["uinet.train"] + sys.argv[2:]
runpy.run_module("uinet.train", run_name="__main__", alter_sys=True)

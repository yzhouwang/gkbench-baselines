"""Task-local CPU launch shim; does not change installed files or weights.

The installed Transformers decorator prefers imported GPU-only FLA kernels even
for CPU tensors. Select its own reference PyTorch implementation in this process.
"""
import inspect
import os
import runpy

if os.environ.get('CUDA_VISIBLE_DEVICES') != '':
    raise RuntimeError('This task server requires CUDA_VISIBLE_DEVICES to be empty')

import torch
from transformers.models.qwen3_5 import modeling_qwen3_5 as qwen

torch.set_num_threads(int(os.environ.get('OMP_NUM_THREADS', '4')))
torch.set_num_interop_threads(1)
for name in ('torch_chunk_gated_delta_rule', 'torch_recurrent_gated_delta_rule',
             'causal_conv1d_update'):
    wrapped = getattr(qwen, name)
    reference = inspect.unwrap(wrapped)
    if reference is wrapped:
        raise RuntimeError(f'Expected original wrapped PyTorch implementation: {name}')
    setattr(qwen, name, reference)

runpy.run_module('strands_decider.cli', run_name='__main__')

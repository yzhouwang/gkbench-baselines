"""Run the archived CPU reference server with at most one concurrent forward.

Parallel HTTP requests otherwise launch multiple OpenMP pools within one model's
eight pinned cores. This wrapper changes scheduling only; the CPU kernel shim
and model are unchanged.
"""
from pathlib import Path
import runpy
from strands_decider import server

original_guard = server._needs_serialisation
server._needs_serialisation = lambda device: device == "cpu" or original_guard(device)
runpy.run_path(str(Path(__file__).with_name("serve_cpu.py")), run_name="__main__")

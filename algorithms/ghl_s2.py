"""GKBench entry for S2's UINet 2.2 public-observation search."""
from pathlib import Path
import sys

# GKBench's file:Class loader adds the algorithms directory, even when launched
# from a different working directory. Resolve our runtime relative to this file.
_REPOSITORY = str(Path(__file__).resolve().parents[1])
if _REPOSITORY not in sys.path:
    sys.path.insert(0, _REPOSITORY)

from runtime.s2.policy import S2

__all__ = ["S2"]

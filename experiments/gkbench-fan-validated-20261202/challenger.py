"""Frozen four-turn public endgame challenger."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"gkbench-fan-challenge-20261202"))
from endgame.validated_guarded import Challenger

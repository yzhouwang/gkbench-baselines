"""Iris-only entry point. Bypass unrelated sweep launchers and their local schedules."""
from pathlib import Path
import sys
import types

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'gkbench-racing-gate-20261214'))
import agent
from agent import C, W, HASHES, D, init, warm, torch, read, save, run_one, Referee, PREV

GATE = read(D / 'model.json')


def dynamic(self, b, legal, obs, tl):
    assert self.strategy == 'iris' and tl in (4, 5, 6)
    self.race.z = 1.0
    action, meta = agent.propose(self, b, legal, obs, tl)
    self.burst.first.update(applied_z=1., incumbent_z=1.)
    return action, meta


class Player(agent.Player):
    experiment = 'iris'

    def begin(self, ctx):
        super().begin(ctx)
        early = self.phase.early
        assert self.arm == 'gate' and self.experiment == 'iris'
        assert early.race.z == 1 and early.race.block == 8 and early.cfg.soft == 8
        early.strategy = self.experiment
        early.race_decide = types.MethodType(dynamic, early)

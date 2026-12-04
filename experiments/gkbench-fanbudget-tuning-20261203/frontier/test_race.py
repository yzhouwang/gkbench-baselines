"""test_race.py: policy.race_look (the player's race) against sim.mrace (the simulator's), on random states.

The player works on tuples of world scores and move tuples; the simulator on arrays and move indices. Both must pick
the same move and spend the same world-actions."""
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import sim                                  # noqa: E402
from fbtune import policy as P              # noqa: E402


class FakeDraw:
    def __init__(self, x):
        self.x, self.wa = x, 0

    def vals(self, move, lo, hi):
        return self.x[move, lo:hi].astype(np.float64)

    def spend(self, n):
        self.wa += n


def player(x, probs, moves, q):
    """The race path of policy.make_policy's decide(), on stored scores."""
    logits = {m: math.log(max(p, 1e-30)) for m, p in zip(moves, probs)}
    alive = list(moves[:q["race_width"]])
    totals, wa, choice = {}, 0, moves[0]
    for b in range(q["race_blocks"]):
        lo, hi = b * q["race_block"], (b + 1) * q["race_block"]
        for a in alive:
            totals[a] = totals.get(a, ()) + tuple(int(v) for v in x[moves.index(a), lo:hi])
        wa += len(alive) * q["race_block"]
        choice, alive, _p, _v = P.race_look(alive, totals, logits, q)
        if len(alive) == 1:
            break
    return moves.index(choice), wa


def main():
    rng = np.random.default_rng(5)
    bad = n = stops = third = 0
    for trial in range(20000):
        k = int(rng.integers(2, 7))
        width = int(rng.integers(2, 5))
        block, blocks = [(16, 2), (8, 3), (8, 4), (8, 2), (16, 3)][int(rng.integers(0, 5))]
        z = float(rng.choice([0.5, 1.0, 1.5, 2.0]))
        probs = np.sort(rng.dirichlet(np.ones(k) * rng.choice([0.3, 1.0, 3.0])))[::-1]
        kinds = [("play", i) if rng.random() < 0.75 else (("drink", i) if rng.random() < 0.8 else ("end",)) for i in range(k)]
        moves = []
        for i, m in enumerate(kinds):
            moves.append(m if m not in moves else ("play", 100 + i))
        base = rng.uniform(2e3, 2e5)
        shared = rng.normal(0, 0.15, size=64)
        x = np.maximum(base * (1 + rng.normal(0, rng.choice([0.01, 0.05, 0.2]), size=(k, 1)) + shared
                               + rng.normal(0, rng.choice([0.02, 0.1, 0.3]), size=(k, 64))), 0).round()
        par = dict(gamma=float(rng.uniform(0, 0.05)), drink_offset=float(rng.uniform(-0.04, 0.01)), w=float(rng.uniform(0.5, 0.95)),
                   tau1=float(rng.uniform(0.02, 0.08)), tau2=float(rng.uniform(0.1, 0.4)))
        q = dict(P.DEFAULTS, ord_rule="race", race_width=width, race_block=block, race_blocks=blocks, race_z=z,
                 race_gamma=par["gamma"], race_drink=par["drink_offset"], race_w=par["w"], race_tau1=par["tau1"],
                 race_tau2=par["tau2"])
        r = dict(probs=list(map(float, probs)), moves=moves, half=0)
        d = FakeDraw(x)
        looks = tuple(block * (b + 1) for b in range(blocks))
        a = sim.mrace(width, looks, z, par)(d, r, {})
        b, wa = player(x, list(map(float, probs)), moves, q)
        n += 1
        stops += wa < min(width, k) * block * blocks
        third += b >= 2
        if a != b or wa != d.wa:
            bad += 1
            if bad <= 5:
                print("MISMATCH", trial, a, b, d.wa, wa)
    print(f"states {n}; mismatches {bad}; races that dropped a move {stops}; picks beyond the second {third}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

"""Describe held-out draw predictions, clustering all events from the same natural game."""
from collections import defaultdict

import numpy as np


def heldout_intervals(rows, truth, prediction, reference):
    by_game = defaultdict(lambda: np.zeros(3))
    for row, y, p, r in zip(rows, truth, prediction, reference, strict=True):
        by_game[row["family"], row["seed"]] += np.array([y*y, (y-p)**2, (y-r)**2])
    families = sorted({f for f, _ in by_game})
    games = {f: np.stack([totals for (family, seed), totals in by_game.items() if f == family])
             for f in families}
    rng = np.random.default_rng(2026120219)
    repeats = 20000
    family_sample = rng.integers(len(families), size=(repeats, len(families)))
    improvement = np.zeros((repeats, 2))
    counts = np.zeros(repeats, dtype=int)
    for index, family in enumerate(families):
        game_values = games[family]
        rep, _ = np.where(family_sample == index)
        sampled = rng.integers(len(game_values), size=(len(rep), len(game_values)))
        null, learned, old = game_values[sampled].sum(axis=1).T
        valid = null > 0
        np.add.at(improvement[:, 0], rep[valid], (null[valid]-learned[valid])/null[valid])
        np.add.at(improvement[:, 1], rep[valid], (old[valid]-learned[valid])/null[valid])
        np.add.at(counts, rep[valid], 1)
    accepted = improvement[counts > 0] / counts[counts > 0, None]
    bounds = 100 * np.quantile(accepted, [.025, .975], axis=0)
    return {"bootstrap": "Resample families, then whole natural-game seeds within each sampled family. "
                         "Keep all swap observations on an included natural game together.",
            "replicates": len(accepted),
            "zero_minus_learned_ci_pct_of_zero": bounds[:, 0].tolist(),
            "old_calibrated_minus_learned_ci_pct_of_zero": bounds[:, 1].tolist()}

"""Check whether the frozen price explains outcome variation under a fixed public player."""
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def main():
    design = json.loads((HERE / "drift-design.json").read_bytes())
    questions = json.loads((HERE.parents[1] / design["source"]).read_bytes())["questions"]
    collection = {q["family"]: q["collection"] for q in questions}
    by_player = defaultdict(lambda: defaultdict(list))
    for name in ("drift-games.jsonl", "drift-extra-games.jsonl"):
        for line in (HERE / name).read_text().splitlines():
            game = json.loads(line)
            by_player[game["policy"]][game["family"]].append(game)

    result = {}
    for player, families in by_player.items():
        groups = defaultdict(list)
        for family in families:
            groups[collection[family]].append(family)
        rows = {}
        rng = np.random.default_rng(684218)
        bootstrap = np.zeros(10000)
        for names in groups.values():
            draws = rng.integers(len(names), size=(len(bootstrap), len(names)))
            for index, family in enumerate(names):
                games = families[family]
                assert len(games) == len({g["seed"] for g in games}) == 96
                raw = np.array([g["score"] for g in games], dtype=float)
                # An opening's native search holds this public scale fixed throughout a route.
                price = np.array([g["unit"] * g["scale0"] for g in games])
                corrected = raw - price
                variance_ratio = corrected.var() / raw.var()
                slots = np.where(draws == index)[0]
                selected = rng.integers(len(raw), size=(len(slots), len(raw)))
                ratios = corrected[selected].var(axis=1) / raw[selected].var(axis=1)
                np.add.at(bootstrap, slots, np.log(ratios) / len(families))
                rows[family] = {"raw_variance": float(raw.var(ddof=1)),
                                "corrected_variance": float(corrected.var(ddof=1)),
                                "price_score_correlation": float(np.corrcoef(price, raw)[0, 1]),
                                "relative_covariance": float(np.cov(price, raw)[0, 1] / raw.var(ddof=1)),
                                "relative_price_variance": float(price.var(ddof=1) / raw.var(ddof=1)),
                                "variance_ratio": float(variance_ratio)}
        effects = np.array([row["variance_ratio"] for row in rows.values()])
        covariance = np.array([row["relative_covariance"] for row in rows.values()])
        variance = np.array([row["relative_price_variance"] for row in rows.values()])
        fitted = float(covariance.sum() / variance.sum())
        heldout = (covariance.sum() - covariance) / (variance.sum() - variance)
        heldout_ratios = 1 - 2 * heldout * covariance + heldout**2 * variance
        result[player] = {
            "games": sum(len(games) for games in families.values()),
            "families": len(families),
            "families_with_less_variance": int((effects < 1).sum()),
            "variance_change_pct": float(100 * np.expm1(np.log(effects).mean())),
            "ci_pct": (100 * np.expm1(np.quantile(bootstrap, [.025, .975]))).tolist(),
            "unit_variance_least_squares_coefficient": fitted,
            "leave_one_family_out_geometric_variance_change_pct":
                float(100 * np.expm1(np.log(heldout_ratios).mean())),
            "by_family": rows,
        }
    (HERE / "predictiveness.json").write_text(json.dumps(result, indent=2) + "\n")
    for player, stats in result.items():
        print(player, {k: v for k, v in stats.items() if k != "by_family"})


if __name__ == "__main__":
    main()

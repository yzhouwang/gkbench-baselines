"""Price a draw under FanBudget using seven other suffix labels from either player."""
from collections import defaultdict
import csv
import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
PANEL = HERE.parent / "tail/extension"


def predict_others(values):
    return (values.sum() - values) / (len(values) - 1)


def main():
    forecasts = {r["id"]: r for r in json.loads((PANEL / "frozen-predictions.json").read_bytes())["rows"]}
    by_question = defaultdict(list)
    with (PANEL / "scores.csv").open() as fp:
        for row in csv.DictReader(fp):
            by_question[row["id"]].append(row)
    assert set(forecasts) == set(by_question) and len(by_question) == 8
    curves = {}
    for q, rows in by_question.items():
        assert len({r["rng"] for r in rows}) == len(rows) == 8
        scale = forecasts[q]["scale"]
        greedy, fan = (np.array([float(r[n+"_difference"])/scale for r in rows]) for n in ("uinet","fan"))
        costs = {}
        for name, values in {"zero":np.zeros(8), "UINet7":predict_others(greedy),
                         "Fan7":predict_others(fan), "V1":forecasts[q]["v1"]/scale,
                         "V2":forecasts[q]["v2"]/scale}.items():
            costs[name] = float(np.mean((fan-values)**2))
        d = fan-greedy
        curves[q] = dict(mean_greedy=greedy.mean(), mean_fan=fan.mean(), cost=costs,
                         controller_gap_squared=float(d.mean()**2-d.var(ddof=1)/len(d)),
                         within_greedy_var=float(greedy.var(ddof=1)), within_fan_var=float(fan.var(ddof=1)))
    loss = {key: np.array([v["cost"][key] for v in curves.values()]) for key in curves[next(iter(curves))]["cost"]}
    # Families are the resampling unit. Each family includes the complete 8-way
    # leave-one-suffix-out calculation; folds are dependent within a family.
    rng = np.random.default_rng(125260)
    fams = rng.integers(8, size=(20000,8))
    report = {"families":curves, "predictor_loss":{}, "unit":"squared (raw A minus B)/fixed public pre-draw scale"}
    for k, values in loss.items():
        boot = values[fams].mean(axis=1)
        report["predictor_loss"][k] = dict(mean=values.mean(), ci=np.quantile(boot,[.025,.975]).tolist())
    diff = loss["UINet7"]-loss["Fan7"]
    boot = diff[fams].mean(axis=1)
    report["loss_reduction_using_seven_fan_instead_of_uinet"] = dict(mean=diff.mean(), ci=np.quantile(boot,[.025,.975]).tolist())
    (HERE/"scores.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__ == "__main__":
    main()

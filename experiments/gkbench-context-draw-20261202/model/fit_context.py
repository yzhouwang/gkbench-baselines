"""Fit a low-dimensional context interaction to paired terminal draw outcomes."""
from collections import Counter
import gzip
import json
import math
from pathlib import Path
import sys

import numpy as np
from scipy import sparse

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parents[1] / "gkbench-draw-value-20261202"
sys.path.insert(0, str(PREVIOUS / "model"))
import fit as previous
from features import NAMES, hand_ids, public_features

RIDGES = (3., 30., 300.)
MASTER = Path("/private/tmp/gkbench-p3-rules67/GakumasCLI/ro/master/tables")


def inputs():
    row_file = PREVIOUS / "labels/pairs.jsonl"
    rows = [json.loads(line) for line in row_file.open()]
    with gzip.open(PREVIOUS / "labels/screens.jsonl.gz", "rt") as src:
        screens = {r["screen"]: r for line in src if (r := json.loads(line))}
    for r in rows:
        assert screens[r["screen"]]["public_hash"] == r["public_hash"]
    obs = [screens[r["screen"]]["obs"] for r in rows]
    return rows, obs


def card_index(card):
    return card["id"], card.get("u", 0)


def write_once(path, data):
    if path.exists():
        assert path.read_bytes() == data, path
    else:
        path.write_bytes(data)


def main():
    rows, obs = inputs()
    old = previous.read(PREVIOUS / "model/training.json")
    static = previous.read(PREVIOUS / "model/draw-model.json")
    assert old["selected"]["contextual"] and old["selected"]["ridge"] == 30.
    keys, printed, identity, _ = previous.card_features(MASTER)
    lookup = {k: i for i, k in enumerate(keys)}
    a, b = (np.array([lookup[card_index(r[k])] for r in rows]) for k in ("card_a", "card_b"))
    plan_ids = np.array([str(o["exam"].get("plan") or static["public_idol_plans"].get(o["exam"].get("idol"), 0))
                         for o in obs])
    known_plans = sorted(set(old["seen_plan_ids"]))
    truth, families, weights = previous.supervision(rows)
    fold_index = np.array([old["fit_folds"].get(f, -1) for f in families])
    fit = fold_index >= 0
    assert sum(fit) == 5027 and len(set(families[fit])) == 27
    assert set(families[~fit]) == set(old["diagnostic_families"])
    card_delta = printed[a] - printed[b]
    base = previous.action_design(card_delta, identity[a] - identity[b], plan_ids, known_plans, True)
    public = np.array([public_features(o) for o in obs])
    duplicates = np.array([int(r["card_a"]["id"] in h) - int(r["card_b"]["id"] in h)
                           for r, h in zip(rows, map(hand_ids, obs))])
    # Card-specific interactions with public scalars can also apply to unseen card IDs.
    dynamic = sparse.hstack([card_delta.multiply(v[:,None]) for v in public.T] +
                            [sparse.csr_matrix(duplicates[:,None])], format="csr")
    base_ridge = old["selected"]["ridge"]
    folds = sorted(set(fold_index[fit]))
    candidates = []
    for ridge in RIDGES:
        scale = math.sqrt(base_ridge / ridge)
        design = sparse.hstack([base, dynamic * scale], format="csr")
        oof = np.zeros(len(rows))
        for fold in folds:
            mask = fold_index == fold
            coefs = previous.train(design, truth, families, weights, fit & ~mask, base_ridge)
            oof[mask] = design[mask] @ coefs
        mse = previous.statistics(truth[fit], oof[fit], families[fit], weights[fit])["mse_relative_to_zero"]
        candidates.append(dict(ridge=ridge, fit_cv_rel_mse=mse))
    winner = min(candidates, key=lambda c: (c["fit_cv_rel_mse"], -c["ridge"]))
    scale = math.sqrt(base_ridge / winner["ridge"])
    design = sparse.hstack([base, dynamic * scale], format="csr")
    coefficients = previous.train(design, truth, families, weights, fit, base_ridge)
    baseline, adjusted = coefficients[:base.shape[1]], coefficients[base.shape[1]:] * scale
    beta = adjusted[:-1].reshape(len(NAMES), printed.shape[1]).T
    numeric = {p: (previous.action_design(printed, identity, np.full(len(keys), p), known_plans, True) @ baseline).tolist()
               for p in ["all", *known_plans]}
    interaction = np.asarray(printed @ beta)
    deploy = dict(schema="context-paired-recycle-v1", keys=keys, context_names=NAMES,
                  public_idol_plans=static["public_idol_plans"], base=numeric,
                  interaction=interaction.tolist(), duplicate=float(adjusted[-1]))
    data = (json.dumps(deploy, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    model_file = HERE / "context-model.json.gz"
    write_once(model_file, gzip.compress(data, compresslevel=7, mtime=0))
    predictions = design @ coefficients
    static_pred = np.array([static["tables"][p][keys[i][0]][str(keys[i][1])] -
                            static["tables"][p][keys[j][0]][str(keys[j][1])] for i,j,p in zip(a,b,plan_ids)])
    direct = np.array([numeric[p][i] - numeric[p][j] for i,j,p in zip(a,b,plan_ids)]) + np.einsum(
        "ij,ij->i", interaction[a]-interaction[b], public) + duplicates * adjusted[-1]
    assert np.max(np.abs(predictions-direct)) < 1e-9
    held = ~fit
    evaluation = {k: previous.statistics(truth[held], vals[held], families[held], weights[held])
                  for k, vals in [("zero", np.zeros(len(truth))), ("static",static_pred), ("context", predictions)]}
    cis = previous.heldout_intervals([r for r, keep in zip(rows, held) if keep],truth[held],
                                     predictions[held], static_pred[held])
    report = dict(model_sha256=previous.digest(model_file), static_model_sha256=previous.digest(PREVIOUS / "model/draw-model.json"),
                  screen_archive_sha256=previous.digest(PREVIOUS / "labels/screens.jsonl.gz"),
                  label_sha256=previous.digest(PREVIOUS / "labels/pairs.jsonl"),
                  folds=old["fit_folds"], heldout=old["diagnostic_families"], fit_pairs=int(sum(fit)), heldout_pairs=int(sum(held)),
                  cv=candidates, previous_static_cv=old["selected"]["cv_mse_ratio"], selected=winner, diagnostic=evaluation,
                  zero_minus_context_ci_pct_of_zero=cis["zero_minus_learned_ci_pct_of_zero"],
                  static_minus_context_ci_pct_of_zero=cis["old_calibrated_minus_learned_ci_pct_of_zero"],
                  matrix_deploy_max_abs_error=float(np.max(np.abs(predictions-direct))))
    (HERE / "training.json").write_text(json.dumps(report,indent=2)+"\n")
    np.savez_compressed(HERE / "diagnostic.npz", y=truth[held], stat=static_pred[held], ctx=predictions[held],
                        families=families[held], seed=np.array([r["seed"] for r,k in zip(rows,held) if k]))
    print(json.dumps({k:report[k] for k in ("model_sha256","cv","selected","zero_minus_context_ci_pct_of_zero","static_minus_context_ci_pct_of_zero")}))
    for k,v in evaluation.items():
        print(k, v["mse_relative_to_zero"], v["direction_accuracy"])


if __name__ == "__main__":
    main()

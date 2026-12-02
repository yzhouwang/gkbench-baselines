"""Fit card differences to paired, physically intervened recycle draws."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import lsqr
from diagnostics import heldout_intervals

HERE = Path(__file__).resolve().parent
LABELS = HERE.parent / "labels"
OLD = HERE.parents[1] / "gkbench-information-penalty-20261202/value/model.json"
RIDGES = (0.03, 0.3, 3.0, 30.0)
FORBIDDEN = {"AS-DDCRRSTM", "AS-ZAC8DF5R"}


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def table(master, name):
    return [decoded for line in (master / (name + ".jsonl")).open()
            if (decoded := json.loads(line).get("decoded"))]


def card_features(master):
    effects = {row["id"]: row for row in table(master, "ProduceExamEffect")}
    keys, vectors = [], []
    for card in table(master, "ProduceCard"):
        cid, tier = card["id"], card.get("upgradeCount", 0)
        keys.append((cid, tier))
        vector = {f"category-{card['category']['number']}": 1.,
                  f"rarity-{card['rarity']['number']}": .65,
                  f"move-{card['playMovePositionType']['number']}": .65,
                  "upgrade": min(3, tier) / 3,
                  "stamina": math.asinh(card.get("stamina", 0) / 4),
                  "forced-stamina": math.asinh(card.get("forceStamina", 0) / 4),
                  "idol": float(bool(card.get("originIdolCardId"))),
                  "conditional": float(bool(card.get("playProduceExamTriggerId")))}
        for link in card.get("playEffects", []):
            effect = effects.get(link.get("produceExamEffectId"), {})
            kind = (effect.get("effectType") or {}).get("number")
            if kind is None:
                continue
            p = f"effect-{kind}"
            vector[p] = vector.get(p, 0.) + .65
            vector[p + "-magnitude"] = vector.get(p + "-magnitude", 0.) + math.asinh(effect.get("effectValue1", 0) / 4) / 3
        vectors.append(vector)
    names = sorted({k for v in vectors for k in v})
    index = {k: i for i, k in enumerate(names)}
    ix, jx, vals = [], [], []
    for i, v in enumerate(vectors):
        for k, value in v.items():
            if value:
                ix.append(i)
                jx.append(index[k])
                vals.append(value)
    printed = sparse.csr_matrix((vals, (ix, jx)), shape=(len(vectors), len(names)))
    ids = {cid: i for i, cid in enumerate(sorted({k[0] for k in keys}))}
    identity = sparse.csr_matrix((np.full(len(keys), .6), (np.arange(len(keys)), [ids[k[0]] for k in keys])),
                                 shape=(len(keys), len(ids)))
    return keys, printed, identity, names


def action_design(printed, identity, plans, levels, contextual):
    components = [printed, identity]
    if contextual:
        for level in levels:
            components.append(printed.multiply(.5 * (plans == level)[:, None]))
    return sparse.hstack(components, format="csr")


def supervision(rows):
    y = np.array([(r["score_a"] - r["score_b"]) / r["root_scale"] for r in rows])
    families = np.array([r["family"] for r in rows])
    strata = defaultdict(list)
    for i, row in enumerate(rows):
        strata[(row["family"], row["screen"])].append(i)
    counts = Counter(f for f, s in strata)
    weights = np.zeros(len(rows))
    for (family, _), indices in strata.items():
        weights[indices] = 1. / (counts[family] * len(indices))
    return y, families, weights


def train(x, y, families, weights, mask, ridge):
    subset = np.flatnonzero(mask)
    yf = y[subset]
    ff = families[subset]
    wf = weights[subset].copy()
    second_moments = {f: np.average(yf[ff == f]**2, weights=wf[ff == f]) for f in np.unique(ff)}
    floor = max(1e-8, .1 * np.median(list(second_moments.values())))
    for family, moment in second_moments.items():
        wf[ff == family] /= max(moment, floor)
    wf *= len(second_moments) / wf.sum()
    sqrtw = np.sqrt(wf)
    return lsqr(x[subset].multiply(sqrtw[:, None]), sqrtw * yf, damp=math.sqrt(ridge),
                atol=1e-8, btol=1e-8, iter_lim=300)[0]


def statistics(y, pred, families, weights):
    rows = {}
    for f in sorted(set(families)):
        stay = (families == f)
        truth, p, w = y[stay], pred[stay], weights[stay]
        null = np.average(truth**2, weights=w)
        mse = np.average((truth - p)**2, weights=w)
        nz = truth != 0
        concord = np.mean((truth[nz]*p[nz] > 0) + .5*(p[nz] == 0)) if nz.any() else None
        rows[f] = dict(n=int(stay.sum()), null_mse=float(null), mse=float(mse),
                       direction_accuracy=float(concord) if concord is not None else None)
    informative = [r for r in rows.values() if r["null_mse"] > 0]
    ratio = np.mean([r["mse"] / r["null_mse"] for r in informative]) if informative else None
    return dict(pairs=len(y), families=len(rows), by_family=rows,
                mse_relative_to_zero=float(ratio) if ratio is not None else None,
                family_balanced_rmse=float(np.sqrt(np.mean([r["mse"] for r in rows.values()]))),
                direction_accuracy=float(np.mean([r["direction_accuracy"] for r in informative])) if informative else None)


def fit_model(args):
    manifest = read(args.labels.parent / "manifest.json")
    records = [json.loads(line) for line in args.labels.open() if line.strip()]
    assert not FORBIDDEN.intersection(r["family"] for r in records)
    assert records and all(r["root_scale"] > 0 for r in records)
    dev_families = set(manifest["dev_families"])
    expected = {q["family"] for q in manifest["questions"]}
    assert set(r["family"] for r in records) == expected
    assert not dev_families.intersection(FORBIDDEN)
    keys, print_matrix, id_matrix, feature_names = card_features(args.master)
    lookup = {k: i for i,k in enumerate(keys)}
    assert len(lookup) == len(keys)
    ckey = lambda c: (c["id"], int(c.get("u", 0)))
    ia, ib = (np.array([lookup[ckey(r[k])] for r in records]) for k in ("card_a","card_b"))
    idol_plans = {r["id"]:r["planType"]["number"] for r in table(args.master, "IdolCard") if r.get("planType")}
    plans = np.array([str(r["exam"].get("plan") or idol_plans.get(r["exam"].get("idol"), 0)) for r in records])
    y, families, weights = supervision(records)
    fit = ~np.isin(families, list(dev_families))
    levels = sorted(set(plans[fit]))
    folds = {}
    for plan in levels:
        members = sorted(set(families[fit & (plans == plan)]),
                         key=lambda f: hashlib.sha256(("draw-ridge-fold-v1/"+f).encode()).hexdigest())
        for i, family in enumerate(members):
            assert family not in folds
            folds[family] = i % 5
    fold_index = np.array([folds.get(f, -1) for f in families])
    dp, di = print_matrix[ia] - print_matrix[ib], id_matrix[ia] - id_matrix[ib]
    candidates = []
    for contextual in (False, True):
        x = action_design(dp, di, plans, levels, contextual)
        for ridge in RIDGES:
            predicted = np.zeros(len(records))
            for fold in sorted(set(folds.values())):
                keep = fold_index == fold
                coeff = train(x, y, families, weights, fit & ~keep, ridge)
                predicted[keep] = x[keep] @ coeff
            scores = statistics(y[fit], predicted[fit], families[fit], weights[fit])
            candidates.append(dict(contextual=contextual, ridge=ridge, cv_mse_ratio=scores["mse_relative_to_zero"]))
    winner = min(candidates, key=lambda r: (r["cv_mse_ratio"], r["contextual"], -r["ridge"]))
    contextual, ridge = winner["contextual"], winner["ridge"]
    design = action_design(dp, di, plans, levels, contextual)
    coefficient = train(design, y, families, weights, fit, ridge)
    estimate = design @ coefficient
    dev = ~fit
    old = read(OLD)["weights"]
    old_prediction = np.array([old[k[0]][str(k[1])] for k in keys])
    unscaled = old_prediction[ia] - old_prediction[ib]
    evaluation = {name:statistics(y[dev], p[dev], families[dev], weights[dev]) for name,p in
                  (("zero", np.zeros(len(y))), ("old_play_value", unscaled), ("old_play_value_012204", .12203969855314946*unscaled),
                   ("learned_draw_value", estimate))}
    intervals = heldout_intervals([r for r, is_dev in zip(records, dev) if is_dev], y[dev],
                                  estimate[dev], .12203969855314946 * unscaled[dev])
    tables = {}
    for level in (["all", *levels] if contextual else ["all"]):
        full = action_design(print_matrix, id_matrix, np.full(len(keys), level), levels, contextual)
        table_values = full @ coefficient
        assert np.isfinite(table_values).all()
        value_map = defaultdict(dict)
        for (cid, tier), val in zip(keys, table_values):
            value_map[cid][str(tier)] = float(val)
        tables[level] = dict(value_map)
    out = HERE / "draw-model.json"
    out.write_text(json.dumps(dict(schema="paired-recycle-draw-v1", tables=tables, public_idol_plans=idol_plans),
                              separators=(",", ":"), sort_keys=True)+"\n")
    fit_ids = {keys[i][0] for i in np.concatenate([ia[fit], ib[fit]])}
    report = dict(model_sha=digest(out), schema="paired-recycle-draw-v1", target="(score_a-score_b)/root_scale",
                  label_sha=digest(args.labels), split_sha=digest(args.labels.parent / "manifest.json"),
                  fit_families=sorted(set(families[fit])), diagnostic_families=sorted(dev_families), fit_pairs=int(fit.sum()),
                  diagnostic_pairs=int(dev.sum()), unique_fit_card_ids=len(fit_ids), fit_folds=folds,
                  zero_target_fit=int(((y==0) & fit).sum()), zero_target_dev=int(((y==0)&dev).sum()),
                  pairs_where_either_card_id_unseen_in_fit=sum(not({keys[i][0],keys[j][0]} <= fit_ids) for i,j in zip(ia[dev],ib[dev])),
                  seen_plan_ids=levels, features=feature_names, card_ids=len({k[0] for k in keys}), card_tiers=len(keys),
                  master_tables_sha={n:digest(args.master/(n+".jsonl")) for n in ("IdolCard","ProduceCard","ProduceExamEffect")},
                  candidate_selection=candidates, selected=winner, diagnostic=evaluation,
                  diagnostic_intervals=intervals)
    (HERE/"training.json").write_text(json.dumps(report, indent=2)+"\n")
    print("fit", report["fit_pairs"], "diagnostic", report["diagnostic_pairs"], "selected", winner, "model", report["model_sha"])
    for k,v in evaluation.items():
        print(k,{n:v[n] for n in ("families","pairs","mse_relative_to_zero","family_balanced_rmse","direction_accuracy")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--labels", type=Path, default=LABELS / "pairs.jsonl")
    parser.add_argument("--master", type=Path, default=Path("/private/tmp/gkbench-p3-rules67/GakumasCLI/ro/master/tables"))
    fit_model(parser.parse_args())

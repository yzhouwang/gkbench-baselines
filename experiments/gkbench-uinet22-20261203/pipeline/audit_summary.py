"""Summaries of the label audits A1 and A2 (PLAN.md §7; diagnostic, no bar).

    audit_summary.py A1.jsonl.gz A2.jsonl.gz VAL_LABELS.jsonl.gz TRAIN_LABELS.jsonl.gz OUT.json [V22.onnx=SHA]

A1, per audited decision: m_F = each move's mean over its 8 FanBudget-finished worlds, m_R = the label's per-move means.
  - agree: an R-best move (every move at max m_R) is also at max m_F;
  - regret_F: (max m_F - max over R-best of m_F) / max m_F, R's loss under FanBudget's own continuation (0 if max m_F <= 0);
  - recall2_F for 2.1 and, if given, 2.2: an F-best move is among the model's top two by (-p, legal tuple). 2.1's p is
    p21 as recorded in the labels; 2.2's comes from its ONNX on the same screen.
A2, per audited switch (the gate at Z = 1 replaced 2.1's choice g by the labels' best r): on 16 new worlds,
  - holds: mean(new_r) > mean(new_g);
  - holds_1se: the paired mean difference r - g exceeds one paired SE;
  - logdiff: log max(1, mean new_r) - log max(1, mean new_g);
  - zero_se: the switch's 16 label differences were all equal, so the trainer's z = mean / max(SE, 1e-9) is ~1e9 x
    the mean (a mean of z would be meaningless); z_gate_median: the median z (by collection, pooled over all switches).
Each is reported by collection, collection-equal pooled, and (A2) by legal-move count (2, 3, 4+, from the training
labels). Items the engine refused are in each audit's OUT.failed; they are counted here and have no row.
"""
import json
import math
import sys
from statistics import median
from collections import defaultdict
from pathlib import Path

import common as C


def mean(xs):
    return sum(xs) / len(xs) if xs else None


def pooled(per):
    vals = [v for v in per.values() if v is not None]
    return mean(vals)


def a1(rows, labels, v22):
    dec = {}
    for ep in labels:
        for d in ep["decisions"]:
            dec[(ep["key"], d["i"])] = d
    by = defaultdict(lambda: defaultdict(list))
    for r in rows:
        d = dec[(r["key"], r["i"])]
        legal = [tuple(x) for x in d["obs"]["legal"]]
        mF = [sum(v) / len(v) for v in r["F"]]
        mR = r["R"]
        topR, topF = max(mR), max(mF)
        bestR = [i for i, x in enumerate(mR) if x == topR]
        bestF = {i for i, x in enumerate(mF) if x == topF}
        c = by[r["collection"]]
        c["agree"].append(int(any(i in bestF for i in bestR)))
        c["regret_F"].append((topF - max(mF[i] for i in bestR)) / topF if topF > 0 else 0.0)
        p21 = d["p21"]
        top2 = sorted(range(len(legal)), key=lambda i: (-p21[i], legal[i]))[:2]
        c["recall2_F_v21"].append(int(any(i in bestF for i in top2)))
        c["recall2_R_v21"].append(int(any(i in bestR for i in top2)))
        if v22 is not None:
            p = v22.probabilities(d["obs"])
            top2 = sorted(range(len(legal)), key=lambda i: (-p[i], legal[i]))[:2]
            c["recall2_F_v22"].append(int(any(i in bestF for i in top2)))
            c["recall2_R_v22"].append(int(any(i in bestR for i in top2)))
    return summarize(by)


def a2(rows, labels):
    nlegal = {(ep["key"], d["i"]): len(d["obs"]["legal"]) for ep in labels for d in ep["decisions"]}
    by = defaultdict(lambda: defaultdict(list))
    byn = defaultdict(lambda: defaultdict(list))
    zs = defaultdict(list)
    for r in rows:
        nr, ng = r["new_r"], r["new_g"]
        diff = [a - b for a, b in zip(nr, ng)]
        md = mean(diff)
        sd = math.sqrt(sum((x - md) ** 2 for x in diff) / (len(diff) - 1)) if len(diff) > 1 else 0.0
        se = sd / math.sqrt(len(diff))
        vals = dict(holds=int(mean(nr) > mean(ng)), holds_1se=int(md > se),
                    logdiff=math.log(max(1.0, mean(nr))) - math.log(max(1.0, mean(ng))), zero_se=int(r["z"] >= 1e6))
        zs[r["collection"]].append(r["z"])
        n = nlegal[(r["key"], r["i"])]
        for k, v in vals.items():
            by[r["collection"]][k].append(v)
            byn["4+" if n >= 4 else str(n)][k].append(v)
    out = summarize(by)
    out["z_gate_median"] = {c: round(median(v), 3) for c, v in sorted(zs.items())} | {
        "all": round(median([z for v in zs.values() for z in v]), 3)}
    out["by_legal_moves"] = {n: {k: round(mean(v), 4) for k, v in m.items()} | {"n": len(m["holds"])}
                                for n, m in sorted(byn.items())}
    return out


def summarize(by):
    keys = sorted({k for c in by.values() for k in c})
    per = {c: {k: round(mean(m[k]), 4) for k in keys if m[k]} | {"n": len(next(iter(m.values())))}
           for c, m in sorted(by.items())}
    pool = {k: round(pooled({c: mean(m[k]) for c, m in by.items() if m[k]}), 4) for k in keys}
    return dict(n=sum(p["n"] for p in per.values()), pooled_collection_equal=pool, by_collection=per)


def main():
    a1_path, a2_path, val_path, train_path, out = sys.argv[1:6]
    v22 = None
    if len(sys.argv) > 6:
        model, sha = sys.argv[6].split("=")
        v22 = C.ProposerNet(model, sha, threads=1)
    rows1 = C.read_jsonl_gz(a1_path)
    rows2 = C.read_jsonl_gz(a2_path)
    refused = {}
    for name, path in (("a1", a1_path), ("a2", a2_path)):
        f = Path(path + ".failed")
        refused[name] = len(f.read_text().splitlines()) if f.exists() else 0
    res = dict(a1=a1(rows1, C.read_jsonl_gz(val_path), v22),
               a2=a2(rows2, C.read_jsonl_gz(train_path)),
               refused=refused,
               inputs={p: C.sha(p) for p in (a1_path, a2_path, val_path, train_path)},
               v22=None if v22 is None else str(v22.model))
    with open(out, "w") as fh:
        json.dump(res, fh, indent=1)
        fh.write("\n")
    print(json.dumps(dict(a1=res["a1"]["pooled_collection_equal"], a2=res["a2"]["pooled_collection_equal"],
                          refused=res["refused"])))


if __name__ == "__main__":
    main()

"""PLAN.md §5 steps 1-3: candidate choice on validation families and the temperature.

    train/env.sh train/choose.py VAL.jsonl.gz OUT.json REF_DIR CAND_DIR

REF_DIR holds 2.1's recovered members (m0-G3a.pt, m1-G3b.pt, m2-G2.pt). CAND_DIR holds the fine-tuned members as
z{Z}-m{i}.e{E}.pt for Z in (1, 2), i in (0, 1, 2), E in (1..4). For every validation decision with two or more legal
moves and a positive best mean, an ensemble's probabilities are softmax over the legal moves of the mean of its
members' log-softmax (the release's rule). recall2: a move at the best mean R value is among the top two by
(-p, legal tuple). Statistic: mean per collection, then the mean of the collections. Choice: the highest recall2;
ties to the earlier epoch, then Z = 1; none above 2.1 -> "stop". Temperature: T in [0.25, 4] by bisection so that
the chosen ensemble's mean entropy over the same screens equals 2.1's; the band shares of neff (< 1.25, 1.25-2.5,
> 2.5) are reported for 2.1, the chosen candidate at T = 1 and at T.
"""
import gzip
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch

from uinet import engine
from uinet.encode2 import collate
from uinet.model import from_checkpoint, table_tensors, to_torch_compact
from uinet.spec import encoder


def episodes(path):
    with gzip.open(path, "rt") as fh:
        for line in fh:
            if line.strip():
                yield json.loads(line)


def load(path):
    return from_checkpoint(torch.load(path, map_location="cpu", weights_only=False)).eval()


def main():
    val, out, ref, cand = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
    engine.setup()
    enc = encoder("v2")
    rows, meta = [], []
    for ep in episodes(val):
        if ep["split"] != "val":
            raise SystemExit(f"not a validation unit: {ep['key']}")
        for d in ep["decisions"]:
            m = [sum(v) / len(v) for v in d["q"]]
            if len(m) < 2 or max(m) <= 0:
                continue
            rows.append(enc.compact(d["obs"]))
            meta.append(dict(c=ep["collection"], legal=[tuple(a) for a in d["obs"]["legal"]],
                             best={i for i, x in enumerate(m) if x == max(m)}))
    table_t = table_tensors(enc.table, "cpu")
    batches = []
    for i in range(0, len(rows), 128):
        batches.append(to_torch_compact(collate(rows[i:i + 128], None, gather=False)))

    def logp(paths):
        nets = [load(p) for p in paths]
        res = []
        with torch.no_grad():
            for x in batches:
                lp = sum(torch.log_softmax(n.forward_table(table_t, *x)[0].float(), -1) for n in nets) / len(nets)
                res.extend(lp.numpy())
        return [r[:len(mt["legal"])] for r, mt in zip(res, meta)]

    def probs(lp, T=1.0):
        s = lp / T
        w = np.exp(s - s.max())
        return w / w.sum()

    def recall2(lps):
        per = defaultdict(list)
        for lp, mt in zip(lps, meta):
            p = probs(lp)
            top = sorted(range(len(p)), key=lambda i: (-p[i], mt["legal"][i]))[:2]
            per[mt["c"]].append(int(any(i in mt["best"] for i in top)))
        coll = {c: float(np.mean(v)) for c, v in sorted(per.items())}
        return float(np.mean(list(coll.values()))), coll

    def entropy(lps, T):
        return float(np.mean([-(p * np.log(np.maximum(p, 1e-30))).sum() for p in (probs(lp, T) for lp in lps)]))

    def bands(lps, T):
        neff = np.asarray([np.exp(-(p * np.log(np.maximum(p, 1e-30))).sum()) for p in (probs(lp, T) for lp in lps)])
        return dict(lt_1_25=round(float(np.mean(neff < 1.25)), 4), mid=round(float(np.mean((neff >= 1.25) & (neff <= 2.5))), 4),
                    gt_2_5=round(float(np.mean(neff > 2.5)), 4))

    lp21 = logp([ref / n for n in ("m0-G3a.pt", "m1-G3b.pt", "m2-G2.pt")])
    r21, c21 = recall2(lp21)
    res = dict(decisions=len(meta), per_collection_decisions={c: sum(m["c"] == c for m in meta) for c in sorted({m["c"] for m in meta})},
               ref=dict(recall2=r21, collections=c21), candidates={})
    print(f"2.1 recall2 {r21:.4f} {c21}", flush=True)
    lps = {}
    for z in (1, 2):
        for e in (1, 2, 3, 4):
            name = f"z{z}-e{e}"
            paths = [cand / f"z{z}-m{i}.e{e}.pt" for i in range(3)]
            lps[name] = logp(paths)
            r, c = recall2(lps[name])
            res["candidates"][name] = dict(recall2=r, collections=c, members=[str(p) for p in paths])
            print(f"{name} recall2 {r:.4f} {c}", flush=True)
    order = sorted(res["candidates"], key=lambda k: (-res["candidates"][k]["recall2"], int(k.split("-e")[1]), int(k[1])))
    best = order[0]
    res["chosen"] = best
    if res["candidates"][best]["recall2"] <= r21:
        res["decision"] = "stop: no candidate beats 2.1 on validation recall2"
        out.write_text(json.dumps(res, indent=1) + "\n")
        print(res["decision"])
        return
    target = entropy(lp21, 1.0)
    lo, hi = 0.25, 4.0
    if not (entropy(lps[best], lo) <= target <= entropy(lps[best], hi)):
        raise SystemExit("temperature outside [0.25, 4]")
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if entropy(lps[best], mid) < target else (lo, mid)
    T = (lo + hi) / 2
    res.update(decision="go", T=T, entropy_21=target, entropy_chosen_T1=entropy(lps[best], 1.0),
               entropy_chosen_T=entropy(lps[best], T), bands_21=bands(lp21, 1.0), bands_chosen_T1=bands(lps[best], 1.0),
               bands_chosen_T=bands(lps[best], T))
    out.write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({k: res[k] for k in ("chosen", "T", "entropy_21", "entropy_chosen_T1", "bands_21", "bands_chosen_T1", "bands_chosen_T")}))


if __name__ == "__main__":
    main()

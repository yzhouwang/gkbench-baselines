"""PILOT.md §4: each arm's epoch, the proposer pick and its temperature, on the validation families only.

    env/ws_train.sh train/choose_d.py OUT.json REF_DIR CK_DIR VAL.jsonl.gz [VAL2.jsonl.gz ...]

VAL files: gen_d.py rows; units of split "val", the first file's row kept for a key in several. REF_DIR holds 2.1's
recovered members (m0-G3a.pt, m1-G3b.pt, m2-G2.pt). CK_DIR holds ARM.e{E}.pt for the arms of PILOT.md §3.
Metric: top-1 agreement with FanBudget's move, the network's top move taken as ProposerNet.greedy does (highest
probability, ties to the lower legal tuple); the statistic is the mean over the five collections of each collection's
agreement. Per arm: the epoch with the highest agreement, ties to the earlier epoch. Pick: the full-data arm (S0-f100
both seeds, M0-f100 both seeds, S21) with the highest agreement at its chosen epoch (ties: the listed order).
Temperature: T in [0.05, 50] by bisection (on log T) so that the pick's mean entropy over the same screens equals 2.1's ensemble's.
No game score is read.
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

ARMS = {"S0-f25": 10, "S0-f50": 10, "S0-f100": 10, "S0-f100-s2": 10, "M0-f25": 10, "M0-f50": 10, "M0-f100": 10,
        "M0-f100-s2": 10, "S21": 4}
FULL = ["S0-f100", "S0-f100-s2", "M0-f100", "M0-f100-s2", "S21"]


def rows(paths):
    seen = set()
    for path in paths:
        with gzip.open(path, "rt") as fh:
            for line in fh:
                try:
                    ep = json.loads(line)
                except json.JSONDecodeError:
                    break
                if ep.get("split") == "val" and ep["key"] not in seen:
                    seen.add(ep["key"])
                    yield ep


def load(path):
    return from_checkpoint(torch.load(path, map_location="cpu", weights_only=False)).eval()


def main():
    out, ref, ck = (Path(x).resolve() for x in sys.argv[1:4])
    vals = [str(Path(x).resolve()) for x in sys.argv[4:]]           # the engine changes the cwd
    engine.setup()
    enc = encoder("v2")
    obs_rows, meta = [], []
    units = 0
    for ep in rows(vals):
        units += 1
        for d in ep["decisions"]:
            if len(d["obs"]["legal"]) < 2:
                continue
            obs_rows.append(enc.compact(d["obs"]))
            meta.append(dict(c=ep["collection"], legal=[tuple(a) for a in d["obs"]["legal"]], a=d["a"]))
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    table_t = table_tensors(enc.table, dev)
    batches = [to_torch_compact(collate(obs_rows[i:i + 256], None, gather=False)) for i in range(0, len(obs_rows), 256)]

    def logp(paths):
        nets = [load(p).to(dev) for p in paths]
        res = []
        with torch.no_grad():
            for x in batches:
                x = [t.to(dev) for t in x]
                lp = sum(torch.log_softmax(n.forward_table(table_t, *x)[0].float(), -1) for n in nets) / len(nets)
                res.extend(lp.cpu().numpy())
        return [r[:len(mt["legal"])] for r, mt in zip(res, meta)]

    def probs(lp, T=1.0):
        s = lp / T
        w = np.exp(s - s.max())
        return w / w.sum()

    def agreement(lps):
        per = defaultdict(list)
        for lp, mt in zip(lps, meta):
            top = min(range(len(lp)), key=lambda i: (-lp[i], mt["legal"][i]))
            per[mt["c"]].append(int(top == mt["a"]))
        coll = {c: round(float(np.mean(v)), 5) for c, v in sorted(per.items())}
        return float(np.mean(list(coll.values()))), coll

    def entropy(lps, T):
        return float(np.mean([-(p * np.log(np.maximum(p, 1e-30))).sum() for p in (probs(lp, T) for lp in lps)]))

    res = dict(units=units, decisions=len(meta),
               per_collection_decisions={c: sum(m["c"] == c for m in meta) for c in sorted({m["c"] for m in meta})},
               refs={}, arms={})
    lp21 = logp([ref / n for n in ("m0-G3a.pt", "m1-G3b.pt", "m2-G2.pt")])
    for name, lps in (("2.1 ensemble", lp21), ("2.1 G3a", logp([ref / "m0-G3a.pt"]))):
        a, c = agreement(lps)
        res["refs"][name] = dict(agreement=a, collections=c)
        print(f"{name}: {a:.4f} {c}", flush=True)
    best_lp = {}
    for arm, n_ep in ARMS.items():
        eps = {}
        for e in range(1, n_ep + 1):
            p = ck / f"{arm}.e{e}.pt"
            if not p.exists():
                raise SystemExit(f"missing {p}")
            lps = logp([p])
            a, c = agreement(lps)
            eps[e] = dict(agreement=a, collections=c)
            if e == 1 or a > max(v["agreement"] for k, v in eps.items() if k < e):
                best_lp[arm] = lps
            print(f"{arm} e{e}: {a:.4f}", flush=True)
        chosen = min(eps, key=lambda e: (-eps[e]["agreement"], e))
        res["arms"][arm] = dict(epochs=eps, chosen_epoch=chosen, agreement=eps[chosen]["agreement"],
                                checkpoint=f"{arm}.e{chosen}.pt")
    pick = min(FULL, key=lambda k: (-res["arms"][k]["agreement"], FULL.index(k)))
    lpp = best_lp[pick]
    target = entropy(lp21, 1.0)
    lo, hi = np.log(0.05), np.log(50.0)
    if not (entropy(lpp, np.exp(lo)) <= target <= entropy(lpp, np.exp(hi))):
        raise SystemExit("temperature outside [0.05, 50]")
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if entropy(lpp, np.exp(mid)) < target else (lo, mid)
    T = float(np.exp((lo + hi) / 2))
    res.update(pick=pick, pick_checkpoint=res["arms"][pick]["checkpoint"], T=T, entropy_21=target,
               entropy_pick_T1=entropy(lpp, 1.0), entropy_pick_T=entropy(lpp, T))
    out.write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({k: res[k] for k in ("pick", "pick_checkpoint", "T", "entropy_21", "entropy_pick_T1")}))
    print({k: (v["chosen_epoch"], round(v["agreement"], 4)) for k, v in res["arms"].items()})


if __name__ == "__main__":
    main()

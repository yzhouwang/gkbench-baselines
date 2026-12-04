"""bank.py: gather the headroom study's stored oracle decisions into one file (read-only on that study).

Source: gkbench-six-20261201/headroom/receipts/{primary,confirm}/oracle/{B,C,D}-*/<question>/<deal>.json. Each
non-forced decision of arms B and D stores, for every legal move, the per-world terminal scores of the oracle's
evaluator (128 or more worlds, FanBudget's own world generator and reconciliation on a disjoint seed domain), with
UINet's ranking and probabilities and what FanBudget would have done at that state (its roots, path and move). Arm C
stores the same for FanBudget's roots only.

Writes out/frontier/bank.pkl: a list of dicts (one a decision), vectors as int32 arrays in UINet's ranking order.
"""
import glob
import json
import math
import pickle
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
SRC = REPO.parent / "gkbench-six-20261201/headroom/receipts"


def main():
    out = []
    for f in sorted(glob.glob(str(SRC / "*/oracle/*/*/*.json"))):
        d = json.load(open(f))
        arm = d["arm"][0]
        for step, m in enumerate(d["moves"]):
            me = m.get("metrics") or {}
            if "oracle_vectors" not in me:
                continue
            st = me["oracle_stats"]
            vec = {tuple(a): np.asarray(v, dtype=np.int32) for a, v in me["oracle_vectors"]}
            rank = [tuple(a) for a in me["uinet_ranking"]]
            probs = list(map(float, me["uinet_probs"]))
            neff = math.exp(-sum(p * math.log(p) for p in probs if p > 0))
            moves = [a for a in rank if a in vec]
            out.append(dict(
                arm=arm, panel=f.split("/")[-5], set=d["set"], q=d["id"], deal=d["deal"], step=step, n_steps=len(d["moves"]),
                game_score=d["score"], action=tuple(m["action"]), rank=rank, probs=probs, neff=neff,
                moves=moves, x=np.stack([vec[a] for a in moves]), all_moves=len(moves) == len(rank),
                mode=st["world_mode"], orders=st.get("orderings"), n=st["oracle_worlds"], pile=st["pile"],
                turns_left=st["turns_left"], tier=st["tiers"][0][0], methods=dict((tuple(a), t) for a, t in me["oracle_methods"]),
                oracle_native=st["native_searches"], oracle_cpu=me.get("oracle_cpu", me.get("policy_cpu_seconds")),
                policy_cpu=me["policy_cpu_seconds"], legal=me["legal_count"],
                a_roots=[tuple(a) for a in me.get("shadow_a_roots") or me.get("a_roots") or []],
                a_alloc=me.get("shadow_a_allocation") or me.get("allocation"),
                a_action=tuple(me["shadow_a_action"]) if me.get("shadow_a_action") else None,
                a_cpu=me.get("shadow_a_cpu"), fb=dict((k, me[k]) for k in ("neff", "initial_credit", "allocation", "sampled_worlds",
                                                                      "root_values", "evaluator_native_searches", "early_stop",
                                                                      "oracle_move", "oracle_in_top2") if k in me)))
    Path(REPO / "out/frontier").mkdir(parents=True, exist_ok=True)
    with open(REPO / "out/frontier/bank.pkl", "wb") as fh:
        pickle.dump(out, fh, protocol=4)
    import collections
    print(len(out), "decisions;", dict(collections.Counter(r["arm"] for r in out)),
          "; all-move:", sum(r["all_moves"] for r in out),
          "; modes:", dict(collections.Counter(r["mode"] for r in out)),
          "; tiers:", dict(collections.Counter(r["tier"] for r in out)))


if __name__ == "__main__":
    sys.exit(main())

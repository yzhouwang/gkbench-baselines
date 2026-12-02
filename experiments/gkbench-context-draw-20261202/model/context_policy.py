"""Frozen public-context draw correction for full FanBudget decisions."""
from functools import lru_cache
import gzip
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
STATIC = HERE.parents[1] / "gkbench-draw-value-20261202/model"
sys.path.insert(0, str(STATIC))
from draw_policy import backend, current_table
from features import NAMES, hand_ids, public_features


@lru_cache(maxsize=1)
def load_model():
    with gzip.open(HERE / "context-model.json.gz", "rt") as source:
        doc = json.load(source)
    if doc["schema"] != "context-paired-recycle-v1" or tuple(doc["context_names"]) != NAMES:
        raise ValueError("Invalid context draw model")
    keys = [(cid, int(tier)) for cid, tier in doc["keys"]]
    return ({key: i for i, key in enumerate(keys)}, doc["public_idol_plans"],
            {plan: np.array(vals, dtype=np.float64) for plan, vals in doc["base"].items()},
            np.array(doc["interaction"], dtype=np.float64), float(doc["duplicate"]))


class RootTable:
    def __init__(self, lookup, prices, in_hand, duplicate):
        self.lookup, self.prices = lookup, prices
        self.in_hand, self.duplicate = in_hand, duplicate

    def get(self, key, default=0.):
        i = self.lookup.get(key)
        if i is None:
            return default
        return self.prices[i] + (self.duplicate if key[0] in self.in_hand else 0.)


def prices_for(obs):
    lookup, idols, base, interaction, duplicate = load_model()
    ex = obs["exam"]
    plan = str(ex.get("plan") or idols.get(ex.get("idol"), 0))
    context = np.asarray(public_features(obs), dtype=np.float64)
    # Small matrix. einsum stays single threaded independently of BLAS defaults.
    prices = base.get(plan, base["all"]) + np.einsum("ij,j->i", interaction, context)
    return RootTable(lookup, prices, hand_ids(obs), duplicate)


class ContextDrawFanBudget(backend.FanPriceOn):
    name = "fan-public-context-draw"
    title = "局面抽牌估值搜索 / Public-Context Draw FanBudget"

    def __init__(self, threads=2):
        super().__init__(threads=threads)
        load_model()

    def decide(self, ctx):
        token = current_table.set(prices_for(ctx.obs))
        try:
            return super().decide(ctx)
        finally:
            current_table.reset(token)

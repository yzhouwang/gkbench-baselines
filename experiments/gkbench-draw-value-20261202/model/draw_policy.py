"""FanBudget with prices learned from paired recycle draws under a public player."""
from contextvars import ContextVar
from functools import lru_cache
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
STUDIES = HERE.parents[1]
SOURCE = STUDIES / "gkbench-information-penalty-20261202/fan/fan_price.py"
spec = importlib.util.spec_from_file_location("_paired_draw_fan", SOURCE)
backend = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = backend
spec.loader.exec_module(backend)


@lru_cache(maxsize=1)
def read_model():
    document = json.loads((HERE / "draw-model.json").read_bytes())
    if document["schema"] != "paired-recycle-draw-v1":
        raise ValueError("Unrecognized paired draw model")
    tables = {
        plan: {(cid, int(upgrade)): weight for cid, tiers in cards.items()
               for upgrade, weight in tiers.items()}
        for plan, cards in document["tables"].items()
    }
    return tables, document["public_idol_plans"]


current_table = ContextVar("paired_draw_current_price_table")
backend.weights = current_table.get


class DrawValueFanBudget(backend.FanPriceOn):
    name = "fan-paired-draw-value"
    title = "配对抽牌估值搜索 / Paired Draw Value FanBudget"

    def __init__(self, threads=2):
        super().__init__(threads=threads)
        self.tables, self.idol_plans = read_model()

    def decide(self, ctx):
        exam = ctx.obs["exam"]
        key = str(exam.get("plan") or self.idol_plans.get(exam.get("idol"), 0))
        token = current_table.set(self.tables.get(key, self.tables["all"]))
        try:
            return super().decide(ctx)
        finally:
            current_table.reset(token)

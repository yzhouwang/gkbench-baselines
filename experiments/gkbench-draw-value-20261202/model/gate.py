"""Compare the released FanBudget with a zero draw table, and replay learned-price paths."""
import hashlib
import json
from pathlib import Path
import random
from types import SimpleNamespace
import sys
import time

from draw_policy import DrawValueFanBudget, HERE, STUDIES, backend

sys.path.insert(0, str(STUDIES / "gkbench-p3-full-20261201"))
from gkbench import engine
from gkbench.referee import Referee
from ghl_fan_budget import FanBudget
from npc_runtime import install


def read(path):
    return json.loads(path.read_bytes())


def select_screens():
    labels = HERE.parent / "labels"
    manifest = read(labels / "manifest.json")
    plans = set()
    for q in sorted(manifest["questions"], key=lambda q: q["family"]):
        if q["split"] != "fit" or q["plan"] in plans:
            continue
        config = read(STUDIES / "gkbench-p3-full-20261201/questions" / (q["id"] + ".json"))
        sample = None
        for slot, seed in enumerate(q["seeds"]):
            opening = read(labels / "games" / q["family"] / (str(slot) + ".json"))
            ref = Referee(config, seed)
            events = {r["decision"]:r for r in opening["rows"]}
            for i, move in enumerate(opening["moves_a"]):
                if i in events and len(ref.legal()) > 1:
                    sample = (q, ref, i, seed)
                    break
                ref.step(tuple(move))
            if sample:
                break
        if sample:
            plans.add(q["plan"])
            yield sample
    assert len(plans) == 3


def main():
    engine.setup()
    install()
    assert engine.provenance()["rules_version"] == 67
    results = []
    stock = FanBudget(threads=2)
    zero = DrawValueFanBudget(threads=2)
    zero.tables = {"all":{key:0. for key in zero.tables["all"]}}
    learned = DrawValueFanBudget(threads=2)
    learned.audit = []
    for q, ref, index, seed in select_screens():
        obs = ref.obs()
        world = ref.sample_world(random.Random("paired-draw-judge-gate/" + q["id"]))
        def context():
            return SimpleNamespace(obs=obs, worlds=lambda n:[world.clone()] if n==1 else [],
                                   record_incumbent=lambda act:None, deadline=None, budget=0.)
        stock.bank = zero.bank = learned.bank = 0
        base, null = stock.decide(context()), zero.decide(context())
        assert base.action == null.action
        assert base.meta == {k:v for k,v in null.meta.items() if k != "info_price"}
        learned.audit.clear()
        action = learned.decide(context())
        assert tuple(action.action) in ref.legal()
        records = learned.audit
        results.append(dict(family=q["family"], question=q["id"], plan=q["plan"], seed=seed, decision=index,
                            public_plan_key=str(obs["exam"]["plan"]), zero_matches_released=True,
                            stock_move=list(base.action), model_move=list(action.action),
                            audited_paths=len(records), nonzero_prices=sum(abs(p)>1e-8 for _,p,_ in records),
                            max_abs_price=max((abs(p) for _,p,_ in records),default=0.),
                            reuse_and_repair=action.meta["info_price"]))
    assert all(r["audited_paths"]>0 for r in results)
    assert any(r["nonzero_prices"] for r in results)
    summary = dict(rules=67,model_sha=hashlib.sha256((HERE/"draw-model.json").read_bytes()).hexdigest(),
                   screens=results,total_audited_paths=sum(r["audited_paths"] for r in results),
                   nonzero_prices=sum(r["nonzero_prices"] for r in results),
                   zero_parity_screens=sum(r["zero_matches_released"] for r in results))
    (HERE/"gate.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(summary)


if __name__ == "__main__":
    main()

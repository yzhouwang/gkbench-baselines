"""Replay searched public moves and compare the zero-price path against released FanBudget."""
import hashlib
import json
import random
from types import SimpleNamespace
import time

import context_policy
from context_policy import ContextDrawFanBudget, HERE, STATIC
import gate as previous_gate
from ghl_fan_budget import FanBudget

def main():
    previous_gate.engine.setup()
    previous_gate.install()
    assert previous_gate.engine.provenance()["rules_version"] == 67
    stock, model = FanBudget(threads=2), ContextDrawFanBudget(threads=2)
    model.audit = []
    max_table_ms, results = 0., []
    honest_prices = context_policy.prices_for
    for q, ref, index, seed in previous_gate.select_screens():
        obs = ref.obs()
        world = ref.sample_world(random.Random("context-draw-gate-v1/" + q["id"]))
        def args():
            return SimpleNamespace(obs=obs, worlds=lambda n: [world.clone()] if n == 1 else [],
                                   record_incumbent=lambda a:None, deadline=None, budget=0.)
        stock.bank = model.bank = 0
        reference = stock.decide(args())
        try:
            context_policy.prices_for = lambda _: {}
            zero = model.decide(args())
        finally:
            context_policy.prices_for = honest_prices
        assert zero.action == reference.action and {k:v for k,v in zero.meta.items() if k != "info_price"} == reference.meta
        model.bank = 0
        model.audit.clear()
        t0 = time.process_time()
        for _ in range(30):
            weights = honest_prices(obs)
        table_ms = (time.process_time() - t0) * 1000 / 30
        max_table_ms = max(max_table_ms, table_ms)
        decision = model.decide(args())
        assert decision.action in ref.legal()
        results.append(dict(id=q["id"],family=q["family"],plan=q["plan"],decision=index,
                            seed=seed,action=decision.action,zero_parity=True,paths=len(model.audit),
                            priced_paths=sum(abs(v)>1e-8 for _,v,_ in model.audit),public_table_ms=table_ms))
    assert all(row["paths"] and row["priced_paths"] for row in results)
    out={"model_sha":hashlib.sha256((HERE/"context-model.json.gz").read_bytes()).hexdigest(),
         "rows":results,"max_table_ms":max_table_ms}
    (HERE/"gate.json").write_text(json.dumps(out,indent=2)+"\n")
    print(out)


if __name__=="__main__":
    main()

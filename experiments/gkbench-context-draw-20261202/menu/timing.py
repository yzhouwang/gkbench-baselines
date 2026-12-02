"""Measure public neural nomination as a share of complete release decisions."""
import json
import random
import time
from types import SimpleNamespace

from study import HERE, WS, hash_text, read, rebuild, setup, write


def main():
    setup()
    from gkbench.worlds import export_world, import_world
    from ghl_fan_budget import FanBudget
    fan = FanBudget(threads=2)
    original = fan.net.probabilities
    calls = []

    def measured(obs):
        start = time.process_time()
        result = original(obs)
        calls.append(time.process_time() - start)
        return result

    fan.net.probabilities = measured
    samples = {}
    for s in read(HERE/"panel.json")["screens"]:
        samples.setdefault(s["family"], s)
    rows = []
    ordered = list(samples.values())
    for i, s in enumerate(ordered[:2] + ordered):
        ref = rebuild(s)
        obs = ref.obs()
        seed = f"p4:scrub:{s['id']}:{s['seed']}:{s['index']}"
        blob = export_world(ref.sample_world(random.Random(seed)))
        ctx = SimpleNamespace(obs=obs, public_meta=ref.public_meta(), meta=ref.public_meta(),
                              loadout=ref.loadout_public, rng=random.Random(hash_text(json.dumps(obs,sort_keys=True))),
                              worlds=lambda n: [import_world(blob)] if n == 1 else [],
                              deadline=time.monotonic()+10., logical_limit=0, budget=10.)
        fan.begin(ctx)
        fan.bank = s["bank"]
        calls.clear()
        start = time.process_time()
        result = fan.decide(ctx)
        used = time.process_time() - start
        assert len(calls) == 1 and not result.meta["cutoff"]
        assert list(result.action) == s["current"], (s["id"], result.action, s["current"])
        if i >= 2:
            rows.append(dict(id=s["id"], family=s["family"], cpu=used, net_cpu=sum(calls)))
    total = sum(row["cpu"] for row in rows)
    net = sum(row["net_cpu"] for row in rows)
    write(HERE / "timing.json", dict(rows=rows, decisions=len(rows), total_cpu=total, neural_cpu=net,
                                    neural_share_pct=100*net/total, mean_neural_ms=1000*net/len(rows)))
    print(len(rows), total, net)


if __name__ == "__main__":
    main()

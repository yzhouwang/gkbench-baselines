"""Cross-check batched returns with single-screen release UINet and stock referee."""
from concurrent.futures import ProcessPoolExecutor
import copy
import random

from study import HERE, read, rebuild, setup, write


def check(s):
    policy = setup().prior
    ref = rebuild(s)
    row = read(HERE/"rows"/f"{s['public_sha']}.json")
    total, decisions = 0, 0
    cache = {}
    for domain in ("natural", "select", "test"):
        base = ref.battle.clone()
        if domain != "natural":
            base.session = ref.sample_world(random.Random(f"draw-menu-fresh/{domain}/{s['public_sha']}/0"))
        assert base.obs() == ref.battle.obs()
        for root_i, root in enumerate(row["actions"]):
            replica = copy.copy(ref)
            replica.battle = base.clone()
            replica._log_len = len(replica._log())
            replica.step(tuple(root))
            decisions += 1
            while not replica.finished:
                obs = replica.obs()
                legal = list(map(tuple, obs["legal"]))
                if len(legal) > 1:
                    import json
                    key = json.dumps(obs, sort_keys=True, separators=(",",":"))
                    if key not in cache:
                        prob = policy.probabilities(obs)
                        cache[key] = legal[max(range(len(legal)),key=prob.__getitem__)]
                    move = cache[key]
                else:
                    move = legal[0]
                replica.step(move)
                decisions += 1
            assert replica.score == row["scores"][domain][root_i][0]
            total += 1
    return total, decisions


if __name__ == "__main__":
    screens = read(HERE/"panel.json")["screens"]
    with ProcessPoolExecutor(2) as pool:
        stats = list(pool.map(check, screens))
    write(HERE/"rerun.json", dict(screens=len(screens), whole_trajectories=sum(s[0] for s in stats),
          legal_steps=sum(s[1] for s in stats), scope="every eligible action, original and first select/test suffix"))

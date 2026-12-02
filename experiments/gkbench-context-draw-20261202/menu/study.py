from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import lru_cache
import argparse
import hashlib
import json
import math
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
WS = HERE.parents[1]
PREV = WS / "gkbench-draw-value-20261202/bench"
sys.path[:0] = [str(WS / "gkbench-public-continuation-20261202" / area) for area in ("planner", "learn")]
sys.path.insert(0, str(WS / "gkbench-p3-full-20261201"))
from gkbench import engine
from gkbench.referee import Referee


def read(path):
    return json.loads(path.read_bytes())


def write(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def hash_text(value):
    return hashlib.sha256(value.encode()).hexdigest()


@lru_cache(maxsize=1)
def setup():
    from npc_runtime import install
    from public_policy import PublicPolicy
    engine.setup()
    assert engine.provenance()["rules_version"] == 67
    install()
    return PublicPolicy(mode="old", threads=1)


def config(qid):
    return read(WS / "gkbench-p3-full-20261201/questions" / f"{qid}.json")


def receipt(qid, slot):
    return PREV / "receipts/wall/fan" / qid / f"{slot}.json"


def choose_family(q):
    setup()
    selected = []
    for slot, seed in enumerate(q["seeds"]):
        game = read(receipt(q["id"], slot))
        ref = Referee(config(q["id"]), seed)
        choices = []
        for idx, m in enumerate(game["moves"]):
            obs = ref.obs()
            metrics = m["metrics"]
            menu = [a for a, v in metrics.get("root_values", [])]
            if len(obs["deck"]) <= 1 and len(obs["legal"]) >= 3 and len(menu) >= 2 and not metrics.get("cutoff"):
                key = f"draw-menu-audit-v1/{q['id']}/{seed}/{idx}"
                choices.append(dict(rank=hash_text(key), id=q["id"], plan=q["plan"], family=q["family"],
                    collection=q["collection"], seed=seed, slot=slot, index=idx, deck=len(obs["deck"]),
                    turn=obs["exam"]["turn"], limit=obs["exam"]["limit"], menu=menu, current=m["action"],
                    bank=metrics["initial_credit"], public_sha=hash_text(json.dumps(obs, sort_keys=True))))
            ref.step(tuple(m["action"]))
        if choices:
            selected.append(min(choices, key=lambda d: d["rank"]))
    return sorted(selected, key=lambda d: d["rank"])[:2]


def rebuild(s):
    ref = Referee(config(s["id"]), s["seed"])
    for m in read(receipt(s["id"], s["slot"]))["moves"][:s["index"]]:
        ref.step(tuple(m["action"]))
    assert hash_text(json.dumps(ref.obs(), sort_keys=True)) == s["public_sha"]
    assert len(ref.battle.session.deck.deck) == s["deck"] <= 1
    return ref


def measure(s):
    policy = setup()
    from batch_rollout import many
    from conditional import Plain, battle_view, view
    ref = rebuild(s)
    obs = ref.obs()
    rank = list(map(tuple, policy.rank(obs)))
    assert len(rank) == len(set(rank))
    menu = list(map(tuple, s["menu"]))
    assert set(menu) == set(rank[:len(menu)])
    plans = [Plain(a) for a in rank]
    scores, work = {}, Counter()
    for domain, count in (("select", 12), ("test", 16), ("natural", 1)):
        if domain == "natural":
            worlds = [ref.battle.session.clone()]
        else:
            worlds = [ref.sample_world(random.Random(f"draw-menu-fresh/{domain}/{s['public_sha']}/{i}")) for i in range(count)]
        assert all(view(battle_view(w, obs)) == obs for w in worlds)
        scores[domain] = many(worlds, obs, plans, policy, stats=work)
    means = [sum(math.log1p(v) for v in a) / len(a) for a in scores["select"]]
    def best(positions):
        return max(positions, key=lambda i: (means[i], -i))
    answer = dict(screen=s, actions=rank, scores=scores, counts=work, top=0,
                  fan=rank.index(tuple(s["current"])), menu=best([rank.index(a) for a in menu]),
                  all=best(list(range(len(rank)))))
    write(HERE / "rows" / f"{s['public_sha']}.json", answer)
    return s["id"]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("stage", choices=("seal", "run"))
    p.add_argument("--workers", type=int, default=3)
    args = p.parse_args()
    if args.stage == "seal":
        tasks = read(PREV / "panel.json")["questions"]
        with ProcessPoolExecutor(args.workers) as pool:
            by_family = list(pool.map(choose_family, tasks))
        data = dict(families_attempted=len(tasks), screens=[s for group in by_family for s in group],
                    no_qualifying_family=[q["family"] for q, g in zip(tasks, by_family) if not g],
                    design_sha=hash_text((HERE/"design.md").read_text()))
        if (HERE/"panel.json").exists():
            assert read(HERE/"panel.json") == data
        else:
            write(HERE / "panel.json", data)
        print("sealed", len(data["screens"]), flush=True)
        return
    screens = read(HERE / "panel.json")["screens"]
    with ProcessPoolExecutor(args.workers) as pool:
        futures = [pool.submit(measure, s) for s in screens if not (HERE / "rows" / f"{s['public_sha']}.json").exists()]
        for i, f in enumerate(as_completed(futures), 1):
            print(i, len(futures), f.result(), flush=True)


if __name__ == "__main__":
    main()

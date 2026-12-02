"""For each off-menu decision, cross both root choices with the same search continuation."""
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import lru_cache
import random
import sys

from study import HERE, WS, read, rebuild, receipt, setup, write
sys.path.insert(0, str(WS/"gkbench-six-20261201/fairjudge"))
import fairjudge as fj


@lru_cache(maxsize=1)
def controller():
    setup()
    from ghl_fan_budget import FanBudget
    return FanBudget(threads=2)


def run(task):
    row, domain, j = task
    s = row["screen"]
    fj._G["fan"] = controller()
    ref = rebuild(s)
    if domain == "test":
        seed = f"draw-menu-fresh/test/{s['public_sha']}/{j}"
        source = ref.sample_world(random.Random(seed))
    else:
        source = ref.battle.session.clone()
    bank = read(receipt(s["id"], s["slot"]))["moves"][s["index"]]["metrics"]["final_credit"]
    out = {"public_sha":s["public_sha"], "domain":domain, "suffix":j, "bank":bank}
    public_scrub = {"id":s["id"], "seed":"paired-menu-crossover-r67"}
    for key in ("all","menu"):
        root = tuple(row["actions"][row[key]])
        child = fj.as_true_game(ref, source.clone())
        policy_run = fj.continue_game(child, public_scrub, root, bank)
        replicate = fj.as_true_game(ref, source.clone())
        for a in [root, *policy_run["moves"]]:
            replicate.step(tuple(a))
        assert replicate.finished and replicate.score == policy_run["score"]
        out[key] = dict(root=root, score=replicate.score, moves=policy_run["moves"], cpu=policy_run["cpu"])
    write(HERE/"cross-rows"/f"{s['public_sha']}-{domain}-{j}.json", out)
    return s["id"],domain,j


def report(rows):
    sys.path.insert(0, str(HERE))
    from report import comparison
    results = {}
    for domain,n in (("natural",1), ("test",4)):
        paired=[]
        present=[]
        for row in rows:
            s=row["screen"]
            if row["all"] != row["menu"]:
                records=[read(HERE/"cross-rows"/f"{s['public_sha']}-{domain}-{j}.json") for j in range(n)]
                scores=[[r[key]["score"] for r in records] for key in ("all","menu")]
                present.append(dict(screen=s, all=0, menu=1, scores={domain:scores}))
                paired.append(present[-1])
            else:
                # Same action, same public controller, same starting bank and suffix.
                paired.append(dict(screen=s, all=0, menu=0, scores={domain:[[0]*n]}))
        results[domain] = comparison(paired,"all","menu",domain)
        results[domain]["disputed_scores"] = [p["scores"][domain] for p in present]
    write(HERE/"cross-tail.json",results)


if __name__ == "__main__":
    rows=[read(HERE/"rows"/f"{s['public_sha']}.json") for s in read(HERE/"panel.json")["screens"]]
    cross=[r for r in rows if r["all"]!=r["menu"]]
    assert len(cross)==6
    tasks=[(r,domain,j) for r in cross for domain,n in (("natural",1),("test",4)) for j in range(n)]
    with ProcessPoolExecutor(2) as pool:
        pending=[pool.submit(run,t) for t in tasks if not (HERE/"cross-rows"/f"{t[0]['screen']['public_sha']}-{t[1]}-{t[2]}.json").exists()]
        for i,f in enumerate(as_completed(pending),1):
            print(i, f.result(), flush=True)
    report(rows)

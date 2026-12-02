"""Select held-out natural deals using metadata before releasing any game outcomes."""
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "gkbench-p4-20261201/reveal/bench"))
from prepare import CATALOG, COLLECTIONS, digest, families, read, write, old_panels


def select():
    catalog = [q for q in read(CATALOG / "plan.json")["questions"] if q["kind"] != "lesson"]
    by_id = families(catalog)
    prev = read(ROOT / "gkbench-replan-ablation-20261202/games/panel.json")
    excluded = set(prev["excluded_families"]) | {r["family"] for r in prev["questions"]}
    excluded.update(by_id[q] for q in old_panels() if q in by_id)
    strict = {q["family"] for q in prev["questions"]} | {q["family"] for q in read(ROOT/"gkbench-replan-ablation-20261202/panel.json")["questions"]}
    strict.add(by_id["AS-FQ4W53WN"])
    exposure=Counter()
    excluded.add(by_id["AS-FQ4W53WN"])
    used_seeds = {q["seed"] for q in catalog}
    prior = sorted(ROOT.glob("gkbench-*/**/panel.json"))
    for path in prior:
        if path == HERE / "panel.json":
            continue
        panel = read(path)
        if not isinstance(panel,dict):
            continue
        parts = [panel.get("questions",[])] + list(panel.get("split",{}).values())
        for group in parts:
            if not isinstance(group,list):
                continue
            for q in group:
                if isinstance(q,dict) and q.get("id") in by_id:
                    excluded.add(by_id[q["id"]])
                    exposure[by_id[q["id"]]]+=1
                    used_seeds.update(q.get("seeds",[]))
                    if "seed" in q:
                        used_seeds.add(q["seed"])
    select_keys = ("id","kind","round","collection","plan","sha256")
    picks, used, plan_counts = [], set(), Counter()
    for group in COLLECTIONS:
        local = set()
        for slot in range(2):
            pool=[q for q in catalog if q["collection"]==group and by_id[q["id"]] not in (strict | used)]
            if not pool:
                raise RuntimeError(f"Insufficient unseen families in {group} after choosing {slot}")
            q=min(pool, key=lambda q:(by_id[q["id"]] in excluded, exposure[by_id[q["id"]]],q["plan"] in local,plan_counts[q["plan"]],digest(f"info-penalty-search-v1/{group}/{slot}/{q['id']}")))
            family=by_id[q["id"]]
            seeds=[1+int(digest(f"info-penalty-natural-v1/{q['id']}/{k}")[:16],16)%(2**31-2) for k in range(2)]
            assert not set(seeds) & used_seeds
            used_seeds.update(seeds)
            picks.append({key:q[key] for key in select_keys}|{"family":family,"seeds":seeds,"older_targeted_family":family in excluded})
            used.add(family); local.add(q["plan"]); plan_counts[q["plan"]]+=1
    assert len(used)==10 and len(plan_counts)==3
    return {"questions":picks,"threads":2,"wall_seconds_per_move":10.,"logical_limit_per_move":0,"rules":67,
            "hard_excluded_families":sorted(strict),"older_panel_families":sorted(excluded),"contrast":["on/off","on/fan","off/fan"],
            "protocol":"All five collections, two distinct families and two complete natural starting deals per family. Excludes families in both immediately preceding replanning panels. Prefer unexposed historical families, then fewest earlier panel appearances. Hajime had zero never-used families. Previous full-catalog surveys may have seen these loadouts. No scoring files used for selection."}


if __name__ == "__main__":
    p=select()
    write(HERE / "panel.json",p)
    print([(q["collection"],q["id"],q["plan"]) for q in p["questions"]])

"""Show frequent held-out within-family swaps, selected without sorting on outcome."""
from collections import defaultdict
import json
from pathlib import Path
import statistics

HERE = Path(__file__).resolve().parent
MASTER = Path("/private/tmp/gkbench-p3-rules67/GakumasCLI/ro/master/tables/ProduceCard.jsonl")


def main():
    model = json.loads((HERE/"draw-model.json").read_bytes())
    card_names = {(r["id"],r.get("upgradeCount", 0)):r["name"] for l in MASTER.open()
                  if (r := json.loads(l).get("decoded"))}
    by_type = defaultdict(lambda: defaultdict(list))
    with (HERE.parent/"labels/pairs.jsonl").open() as src:
        for line in src:
            r = json.loads(line)
            if r["split"] != "dev":
                continue
            a,b = ((r[tag]["id"], r[tag].get("u",0)) for tag in ("card_a","card_b"))
            if a == b:
                continue
            ordered = tuple(sorted([a,b]))
            plan = str(r["exam"].get("plan") or model["public_idol_plans"].get(r["exam"].get("idol"),0))
            prices = model["tables"].get(plan,model["tables"]["all"])
            lo,hi = ordered
            value = prices[lo[0]][str(lo[1])] - prices[hi[0]][str(hi[1])]
            scores = [r["score_a"],r["score_b"]] if a == lo else [r["score_b"],r["score_a"]]
            by_type[r["plan"]][r["family"],ordered].append(dict(question=r["id"],seed=r["seed"],
                    decision=r["decision"], turn=r["turn"], n=r["n"], k=r["k"], scores=scores,
                    observed_raw=scores[0]-scores[1], predicted_raw=r["root_scale"]*value))
    out = {}
    for plan, groups in by_type.items():
        (family,(lo,hi)), rows = min(groups.items(), key=lambda x:(-len(x[1]),x[0]))
        row0 = min(rows,key=lambda r:(r["seed"],r["decision"]))
        out[plan]=dict(family=family,card_a=lo,card_b=hi,name_a=card_names[lo],name_b=card_names[hi],
                       pairs=len(rows),natural_games=len({r["seed"] for r in rows}),
                       observed_mean_difference=statistics.mean(r["observed_raw"] for r in rows),
                       predicted_mean_difference=statistics.mean(r["predicted_raw"] for r in rows),
                       first_by_seed=row0)
    (HERE/"examples.json").write_text(json.dumps(out,indent=2,ensure_ascii=False)+"\n")


if __name__ == "__main__":
    main()

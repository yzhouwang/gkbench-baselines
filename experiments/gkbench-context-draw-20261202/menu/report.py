"""Cross-fit menu expansion and re-ranking on fixed, publicly indistinguishable roots."""
from collections import Counter, defaultdict
import csv
from pathlib import Path
import json
import numpy as np

HERE = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_bytes())


def ratio(v):
    return float(100 * np.expm1(v))


def comparison(rows, a, b, domain):
    groups = defaultdict(lambda: defaultdict(list))
    results = Counter()
    missed = 0
    for row in rows:
        s = row["screen"]
        left, right = (np.asarray(row["scores"][domain][row[index]]) for index in (a,b))
        results.update(wins=int((left>right).sum()), losses=int((left<right).sum()), ties=int((left==right).sum()))
        missed += row[a] != row[b]
        groups[s["collection"]][s["family"]].append(np.log1p(left)-np.log1p(right))
    rng = np.random.default_rng(320176)
    repetitions = 20000
    groups_point, groups_draws = [], []
    for families in groups.values():
        vectors = list(families.values())
        groups_point.append(np.mean([np.mean([v.mean() for v in screens]) for screens in vectors]))
        family_index = rng.integers(len(vectors),size=(repetitions,len(vectors)))
        draws = np.empty_like(family_index,dtype=float)
        for i,screens in enumerate(vectors):
            members = family_index == i
            count = int(members.sum())
            local_screen = rng.integers(len(screens),size=(count,len(screens)))
            sample = np.empty_like(local_screen,dtype=float)
            for j,vec in enumerate(screens):
                mask = local_screen == j
                sample[mask] = vec[rng.integers(len(vec),size=(int(mask.sum()),len(vec)))].mean(axis=1)
            draws[members] = sample.mean(axis=1)
        groups_draws.append(draws.mean(axis=1))
    lo, hi = np.quantile(np.mean(groups_draws,axis=0), [.025,.975])
    return dict(score_pct=ratio(np.mean(groups_point)), ci_pct=[ratio(lo),ratio(hi)], disagreements=missed,
                win_tie_loss=results)


def main():
    screens = read(HERE/"panel.json")["screens"]
    rows = [read(HERE/"rows"/f"{s['public_sha']}.json") for s in screens]
    assert all(q["screen"] == s for q,s in zip(rows,screens))
    result = dict(screens=len(rows), families=len({s["family"] for s in screens}),
                  total_actions=sum(len(r["actions"]) for r in rows),
                  actual_width=dict(Counter(len(r["screen"]["menu"]) for r in rows)),
                  independent_model_suffixes=len(rows)*16, untouched_natural_suffixes=len(rows))
    result["comparisons"] = {f"{a}_vs_{b}":{d:comparison(rows,a,b,d) for d in ("test","natural")}
                             for a,b in [("all","menu"),("menu","top"),("fan","top"),("all","fan")]}
    result["apparent_select"] = comparison(rows,"all","menu","select")
    result["total_rollouts"] = sum(sum(len(v) for vals in r["scores"].values() for v in vals) for r in rows)
    (HERE/"summary.json").write_text(json.dumps(result, indent=2)+"\n")
    with (HERE/"screens.csv").open("w") as fp:
        columns = ("id","family","collection","seed","index","deck","turn","legal","actual_menu","root_outside",
                   "natural_menu","natural_all","natural_released","natural_greedy")
        writer = csv.DictWriter(fp,fieldnames=columns)
        writer.writeheader()
        for r in rows:
            s = r["screen"]
            d = {k:s[k] for k in columns[:7]}
            d.update(legal=len(r["actions"]),actual_menu=len(s["menu"]),root_outside=r["all"]!=r["menu"])
            for key, column in [("menu","menu"),("all","all"),("fan","released"),("top","greedy")]:
                d["natural_"+column]=r["scores"]["natural"][r[key]][0]
            writer.writerow(d)
    print(json.dumps(result, ensure_ascii=False))


if __name__=="__main__":
    main()

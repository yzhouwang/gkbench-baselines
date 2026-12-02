"""Report only completed stock-replayed matched deals; keep failed games separately."""
import argparse
from collections import Counter,defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np

HERE=Path(__file__).resolve().parent
PAIR_LABELS=[("on","off"),("on","fan"),("off","fan"),("on","matched"),("matched","off")]


def read(p):
    return json.loads(p.read_bytes())


def summarize_scores(cells):
    raw=[];positive=[];structure=defaultdict(lambda:defaultdict(list))
    for q,slot,left,right in cells:
        a,b=left["score"],right["score"]
        raw.append(a-b)
        if a>0 and b>0:
            val=math.log(a)-math.log(b)
            positive.append(val);structure[q["collection"]][q["family"]].append(val)
    if not cells:return {"complete_pairs":0}
    wins,ties,losses=sum(x>0 for x in raw),sum(x==0 for x in raw),sum(x<0 for x in raw)
    result=dict(complete_pairs=len(raw),positive_pairs=len(positive),nonpositive_pairs=len(raw)-len(positive),
                wins=wins,ties=ties,losses=losses,raw_mean_delta=float(np.mean(raw)),families=sum(len(d) for d in structure.values()))
    if not positive:return result
    rng=np.random.default_rng(18021112)
    all_boot=[];all_means=[];by_collection={}
    for name,group in structure.items():
        pairs=list(group.values())
        means=[np.mean(ds) for ds in pairs]
        all_means.extend(means);by_collection[name]=float(100*np.expm1(np.mean(means)))
        draws=rng.integers(len(pairs),size=(20000,len(pairs)))
        out=np.zeros(draws.shape)
        for j,v in enumerate(pairs):
            ids=rng.integers(len(v),size=(draws.shape[0],draws.shape[1],len(v)))
            cbs=np.asarray(v)[ids].mean(axis=2)
            out[draws==j]=cbs[draws==j]
        all_boot.append(out)
    boot=np.concatenate(all_boot,axis=1).mean(axis=1)
    result.update(pct=float(100*np.expm1(np.mean(all_means))),
                  ci_pct=(100*np.expm1(np.quantile(boot,[.025,.975]))).tolist(),by_collection_pct=by_collection)
    return result


def policy_times(docs):
    moves=[m for d in docs for m in d["moves"]]
    free=[m for m in moves if m["metrics"].get("legal_count",2)>1]
    cpu=sum(m["metrics"].get("policy_cpu_seconds",0) for m in moves)
    return dict(games=len(docs),moves=len(moves),free=len(free),decision_cpu_s=cpu,
                scorer_lifetime_cpu_s=sum(d["child_process_cpu"] for d in docs),
                decision_wall_s=sum(m["seconds"] for m in moves),game_wall_s=sum(d["total_game_wall"] for d in docs),
                per_free_wall_p50_p95_max_s=np.quantile([m["seconds"] for m in free],[.5,.95,1.]).tolist() if free else None,
                mean_decision_cpu_per_game_s=cpu/len(docs) if docs else None,
                soft=sum(bool(m["metrics"].get("cutoff")) for m in moves),
                hard=sum(bool(m["metrics"].get("hard_timeout")) for m in moves))


def first_diff(left,right):
    a=[m["action"] for m in left["moves"]];b=[m["action"] for m in right["moves"]]
    index=next((i for i,(x,y) in enumerate(zip(a,b)) if x!=y),None)
    assert index is not None or a==b
    return index


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--arms",nargs="+",required=True,choices=["fan","on","off","matched"])
    args=ap.parse_args()
    data=read(HERE/("stock-replay-"+"-".join(args.arms)+".json"))
    valid={(r["arm"],r["qid"],r["slot"]):r for r in data["verified"]}
    panel=read(HERE/"panel.json")["questions"]
    all_games={};table=[]
    for q in panel:
        for slot,seed in enumerate(q["seeds"]):
            row=dict(id=q["id"],family=q["family"],collection=q["collection"],plan=q["plan"],slot=slot,seed=seed,
                     older_targeted_family=q["older_targeted_family"])
            for arm in args.arms:
                key=(arm,q["id"],slot)
                if key not in valid:
                    row[arm+"_score"]=None
                    continue
                p=HERE/"receipts/wall"/arm/q["id"]/f"{slot}.json"
                d=read(p);assert hashlib.sha256(p.read_bytes()).hexdigest()==valid[key]["receipt_sha"]
                all_games[key]=d
                row[arm+"_score"]=d["score"]
                row[arm+"_cpu"]=sum(m["metrics"].get("policy_cpu_seconds",0) for m in d["moves"])
            for a,b in PAIR_LABELS:
                k1,k2=(a,q["id"],slot),(b,q["id"],slot)
                if k1 in all_games and k2 in all_games:row[f"{a}_{b}_first_diff"]=first_diff(all_games[k1],all_games[k2])
            table.append(row)
    names=list(dict.fromkeys(k for row in table for k in row))
    with (HERE/"scores.csv").open("w") as f:
        writer=csv.DictWriter(f,fieldnames=names);writer.writeheader();writer.writerows(table)
    contrasts={}
    for a,b in PAIR_LABELS:
        if a not in args.arms or b not in args.arms:continue
        cells=[]
        for q in panel:
            for slot in range(2):
                ka,kb=(a,q["id"],slot),(b,q["id"],slot)
                if ka in all_games and kb in all_games:cells.append((q,slot,all_games[ka],all_games[kb]))
        r=summarize_scores(cells)
        if cells:
            da,db=([cell[j] for cell in cells] for j in (2,3))
            ca,cb=policy_times(da),policy_times(db)
            lower=bool(ca["hard"] or cb["hard"])
            cost="scorer_lifetime_cpu_s" if lower else "decision_cpu_s"
            r.update(cpu_pct=100*(ca[cost]/cb[cost]-1),cpu_metric=cost,
                     divergence_games=sum(first_diff(aa,bb) is not None for aa,bb in zip(da,db)))
        contrasts[a+"/"+b]=r
    costs={arm:policy_times([d for (a,_,_),d in all_games.items() if a==arm]) for arm in args.arms}
    summary=dict(study="information-penalty-v1",score="equal-family log ratios in positive completed pairs",
                 paired_deals=20,families=10,bootstrap=20000,contrasts=contrasts,costs=costs,failed=data["failed"],
                 verified_games=len(valid),verified_moves=sum(r["moves"] for r in valid.values()),stock_kernel_sha=data["stock_kernel_sha"])
    (HERE/"summary.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps(contrasts,indent=2))


if __name__=="__main__":main()

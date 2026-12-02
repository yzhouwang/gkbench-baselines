"""Audit deployment-vs-fit predictions, cluster intervals, and well-defined fixed-screen effects."""
from collections import defaultdict
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np

from context_policy import HERE, STATIC, prices_for
from draw_policy import read_model
from features import public_features, NAMES


def read(path): return json.loads(path.read_bytes())


def direction_bounds(data):
    y, c, s = (data[k] for k in ("y", "ctx", "stat"))
    by_game = defaultdict(lambda: np.zeros(3))
    for i, truth in enumerate(y):
        counts = by_game[data["families"][i],data["seed"][i]]
        if truth:
            counts += (1, float(c[i]*truth>0)+.5*(c[i]==0), float(s[i]*truth>0)+.5*(s[i]==0))
    groups = {}
    for (f, _), v in by_game.items():
        groups.setdefault(f, []).append(v)
    rng = np.random.default_rng(202612022031)
    groups = sorted(groups.items())
    n = 20000
    sample = rng.integers(len(groups), size=(n,len(groups)))
    output = np.zeros((n,2))
    valid_count = np.zeros(n)
    for j, (_, g) in enumerate(groups):
        v = np.array(g)
        ii, _ = np.where(sample==j)
        indices = rng.integers(len(g), size=(len(ii),len(g)))
        counts, correct, base = v[indices].sum(axis=1).T
        valid = counts > 0
        np.add.at(output[:,0],ii[valid], correct[valid]/counts[valid])
        np.add.at(output[:,1],ii[valid], (correct[valid]-base[valid])/counts[valid])
        np.add.at(valid_count,ii[valid],1)
    out=100*output[valid_count>0]/valid_count[valid_count>0,None]
    return np.quantile(out,[.025,.975],axis=0).T.tolist()


def main():
    prev = STATIC.parent
    with gzip.open(prev/"labels/screens.jsonl.gz","rt") as fp:
        screens={r["screen"]:r for line in fp if (r:=json.loads(line))}
    data=np.load(HERE/"diagnostic.npz")
    rows=[json.loads(line) for line in (prev/"labels/pairs.jsonl").open()]
    dev=[r for r in rows if r["split"]=="dev"]
    assert len(dev)==len(data["y"])
    direct=[]
    for r in dev:
        assert screens[r["screen"]]["public_hash"] == r["public_hash"]
        p=prices_for(screens[r["screen"]]["obs"])
        direct.append(p.get((r["card_a"]["id"],r["card_a"]["u"]))-p.get((r["card_b"]["id"],r["card_b"]["u"])))
    residual=float(np.max(np.abs(data["ctx"]-direct)))
    assert residual < 1e-9
    names={(r["id"],r.get("upgradeCount",0)):r["name"] for line in Path("/private/tmp/gkbench-p3-rules67/GakumasCLI/ro/master/tables/ProduceCard.jsonl").open()
           if (r:=json.loads(line).get("decoded"))}
    old,plans=read_model()
    detail=[]
    for exp in read(prev/"examples/paired.json"):
        q=exp["case"]
        o=screens[f"{q['id']}/{q['seed']}/{q['decision']}"]["obs"]
        base=old[str(o["exam"].get("plan") or plans[o["exam"]["idol"]])]
        model=prices_for(o)
        a,b=[(q[k]["id"], q[k]["u"]) for k in ("a_card","b_card")]
        detail.append(dict(qid=q["id"],plan=q["plan"],turn=q["turn"],limit=q["turn_limit"],card_a=names[a],card_b=names[b],
                           pairs=exp["paired"],actual=exp["mean_delta"],actual_ci=exp["ci"],static=exp["scale"]*(base[a]-base[b]),
                           context=exp["scale"]*float(model.get(a)-model.get(b)),public_features=dict(zip(NAMES,public_features(o)))))
    fam=data["families"]
    cats={}
    for name,mask in {"all":np.ones(len(dev),dtype=bool),
                      **{p:np.array([r["plan"] == p for r in dev]) for p in ("PLAN1","PLAN2","PLAN3")}}.items():
        mean=[]
        for f in sorted(set(fam[mask])):
            keep=mask & (fam==f); yy=data["y"][keep]
            nz=yy!=0
            assert nz.any()
            _,ss,cc=(data[k][keep] for k in ("y","stat","ctx"))
            sm=np.mean((yy-ss)**2)/np.mean(yy**2)
            cm=np.mean((yy-cc)**2)/np.mean(yy**2)
            mean.append((sm,cm,np.mean((yy[nz]*ss[nz]>0)+.5*(ss[nz]==0)),np.mean((yy[nz]*cc[nz]>0)+.5*(cc[nz]==0))))
        cats[name]=dict(zip(("mse_static","mse_context","direction_static","direction_context"),np.mean(mean,axis=0).tolist()))
        cats[name].update(families=len(mean),pairs=int(mask.sum()))
    result=dict(deploy_fit_max_abs_error=residual,heldout_nonzero=int((data["y"]!=0).sum()),
                direction_context_ci_and_context_vs_static_ci_points=direction_bounds(data),cuts=cats,examples=detail)
    (HERE/"inspections.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
    print({k:v for k,v in result.items() if k!="examples"})
    for x in detail: print(x["plan"], x["actual"],x["static"],x["context"])


if __name__=="__main__":
    main()

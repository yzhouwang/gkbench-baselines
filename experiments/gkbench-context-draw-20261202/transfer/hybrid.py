"""Independent low-cost worlds plus paired cross-policy corrections to a draw mean."""
from collections import defaultdict
import csv
import json
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
TAIL = HERE.parent / "tail"


def groups(path):
    by_q=defaultdict(list)
    with path.open() as src:
        for row in csv.DictReader(src):
            by_q[row["id"]].append(row)
    return {q:sorted(rows,key=lambda r:int(r["slot"])) for q,rows in by_q.items()}


def main():
    costly=groups(TAIL/"extension/scores.csv")
    cheap=groups(TAIL/"cheap40/scores.csv")
    scale={r["id"]:r["scale"] for r in json.loads((TAIL/"extension/frozen-predictions.json").read_bytes())["rows"]}
    assert len(costly)==8 and set(costly)==set(cheap)==set(scale)
    paired={}
    for q,rows in costly.items():
        assert len(rows)==8 and len(cheap[q])==40
        assert not {r["rng"] for r in rows} & {r["rng"] for r in cheap[q]}
        U,F=(np.array([float(r[f"{x}_difference"])/scale[q] for r in rows]) for x in ("uinet","fan"))
        paired[q]=U,F
    report={}
    for q,(U,F) in paired.items():
        X=np.concatenate([v-v.mean() for k,(v,_) in paired.items() if k!=q])
        Y=np.concatenate([v-v.mean() for k,(_,v) in paired.items() if k!=q])
        beta=float(np.clip(np.dot(X,Y)/np.dot(X,X),0,1))
        new=float(np.mean([float(r["uinet_difference"])/scale[q] for r in cheap[q]]))
        costs={n:np.array([float(r[f"{n}_a_cpu"])+float(r[f"{n}_b_cpu"]) for r in costly[q]]) for n in ("uinet","fan")}
        u40=sum(float(r["uinet_a_cpu"])+float(r["uinet_b_cpu"]) for r in cheap[q])
        losses=defaultdict(list)
        cpu6,cpu7=[],[]
        loss_linear,loss_quadratic=[],[]
        for i in range(8):
            seven=np.arange(8)!=i
            six=seven & (np.arange(8)!=(i+1)%8)
            mu6=F[six].mean()
            correction=new-U[six].mean()
            loss_linear.append(2*(mu6-F[i])*correction)
            loss_quadratic.append(correction**2)
            for name,estimate in (("Fan7",F[seven].mean()),("Fan6",mu6),("UINet40",new),("mixed",mu6+beta*(new-U[six].mean()))):
                losses[name].append(float((F[i]-estimate)**2))
            cpu7.append(costs["fan"][seven].sum())
            cpu6.append(costs["fan"][six].sum()+costs["uinet"][six].sum()+u40)
        report[q]=dict(beta=beta,loss={k:np.mean(v) for k,v in losses.items()},mixed_cpu=np.mean(cpu6),
                       baseline_cpu=np.mean(cpu7), coefficient_linear_loss=np.mean(loss_linear),
                       coefficient_quadratic_loss=np.mean(loss_quadratic),
                       cov_sum=float(np.dot(U-U.mean(), F-F.mean())), var_sum=float(np.dot(U-U.mean(),U-U.mean())))
    l={k:np.array([r["loss"][k] for r in report.values()]) for k in ("Fan7","Fan6","UINet40","mixed")}
    d=l["Fan7"]-l["mixed"]
    rng=np.random.default_rng(125516)
    # Recompute each held-out family's calibration coefficient for the bootstrap
    # sample, always excluding all copies of that target family.
    multiplicity=rng.multinomial(8, np.full(8,1/8), size=20000)
    multiplicity=multiplicity[(multiplicity>0).sum(axis=1)>1]
    def field(name):
        return np.array([r[name] for r in report.values()])
    weights=multiplicity*field("var_sum")
    cov=multiplicity*field("cov_sum")
    denom=weights.sum(axis=1)[:,None]-weights
    b=np.clip(np.divide(cov.sum(axis=1)[:,None]-cov, denom, out=np.zeros_like(denom),where=denom>0),0,1)
    mixed=l["Fan6"]+b*field("coefficient_linear_loss")+b*b*field("coefficient_quadratic_loss")
    alpha=np.quantile((multiplicity*(l["Fan7"]-mixed)).sum(axis=1)/8,[.025,.975])
    cpu={k:sum(r[k] for r in report.values()) for k in ("mixed_cpu","baseline_cpu")}
    result=dict(mean_mse={k:float(v.mean()) for k,v in l.items()},paired_loss_reduction=float(d.mean()),
                paired_loss_interval=alpha.tolist(),observed_labeling_cpu=cpu,
                marginal_cpu_change_pct=100*(cpu["mixed_cpu"]/cpu["baseline_cpu"]-1),
                calibrated_betas={k:v["beta"] for k,v in report.items()},
                original_calibration_panel_cpu=sum(float(r["fan_a_cpu"])+float(r["fan_b_cpu"])+float(r["uinet_a_cpu"])+float(r["uinet_b_cpu"])
                    for rows in costly.values() for r in rows),families=report)
    (HERE/"hybrid.json").write_text(json.dumps(result,indent=2)+"\n")
    print(result["mean_mse"],result["paired_loss_reduction"],result["paired_loss_interval"],result["marginal_cpu_change_pct"])


if __name__=="__main__":
    main()

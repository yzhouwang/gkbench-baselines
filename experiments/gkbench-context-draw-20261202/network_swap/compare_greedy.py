"""Whole-game weight/encoder substitution on the same public inputs and practice openings."""
import csv
import math
import sys
import numpy as np
from g3a import HERE,ROOT,sha
from run_greedy import read,write,PANEL
sys.path.insert(0,str(ROOT/"gkbench-draw-value-20261202/bench"))
from analyze import summarize


def main():
    orig=HERE.parent/"greedy"
    audits=[read(HERE/"greedy-verified.json"),read(orig/"verified.json"),read(HERE.parent/"bench/verified-fan.json")]
    assert all(x["panel_sha"]==sha(PANEL) for x in audits)
    records=[{(r["id"],r["slot"]):r for r in x["verified"]} for x in audits]
    rows=[]
    times=[]
    for q in read(PANEL)["questions"]:
        for slot,seed in enumerate(q["seeds"]):
            a,b,fan=(rr[q["id"],slot] for rr in records)
            assert all(r["seed"]==seed for r in (a,b,fan))
            paths=[base/q["id"]/f"{slot}.json" for base in (HERE/"greedy",orig/"receipts")]
            assert a["sha"]==sha(paths[0]) and b["receipt_sha"]==sha(paths[1])
            gs,cs=map(read,paths)
            p=min(a["score"],b["score"])>0
            tm=sum(m["cpu"] for m in gs["moves"])
            times.extend(m["cpu"] for m in gs["moves"] if m["legal"]>1)
            rows.append(dict(id=q["id"],slot=slot,seed=seed,family=q["family"],collection=q["collection"],plan=q["plan"],
                             draw_score=a["score"],reference_score=b["score"],fan_score=fan["score"],positive=p,
                             log_ratio=math.log(a["score"]/b["score"]) if p else None,cpu_g3a=tm,cpu_v21=cs["decision_cpu_s"]))
    result=summarize(rows)
    versus_fan=[dict(r,reference_score=r["fan_score"],positive=min(r["fan_score"],r["draw_score"])>0,
                     log_ratio=math.log(r["draw_score"]/r["fan_score"]) if min(r["fan_score"],r["draw_score"])>0 else None) for r in rows]
    log1p_rows=[dict(r, positive=True, log_ratio=math.log1p(r["draw_score"])-math.log1p(r["reference_score"])) for r in rows]
    out=dict(g3a_vs_v21=result,g3a_vs_v21_log1p_all=summarize(log1p_rows),g3a_vs_fan=summarize(versus_fan),mac_cpu_seconds={"g3a":sum(r["cpu_g3a"] for r in rows),"v21":sum(r["cpu_v21"] for r in rows)},
             free_move_g3a_ms_p50_p95=(np.percentile(times,[50,95])*1000).tolist(),steps_g3a=audits[0]["actions"],steps_v21=audits[1]["independently_rechecked_greedy_actions"])
    write(HERE/"scores.json",out)
    fields={"draw_score":"g3a_score","reference_score":"v21_score"}
    with (HERE/"scores.csv").open("w") as fp:
        w=csv.DictWriter(fp,fieldnames=[fields.get(k,k) for k in rows[0]])
        w.writeheader()
        for r in rows:w.writerow({fields.get(k,k):v for k,v in r.items()})
    print(result["pct"],result["ci_pct"],result["wins"],result["ties"],result["losses"],out["mac_cpu_seconds"])


if __name__=="__main__":main()

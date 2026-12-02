"""Compare the same natural openings using the official analysis of paired games."""
from collections import Counter
import csv
import json
import math
from pathlib import Path
import sys

import numpy as np

from run import HERE,ROOT,SETUP,read,sha

BENCH=HERE.parent/"bench"
sys.path.insert(0,str(ROOT/"gkbench-draw-value-20261202/bench"))
from analyze import summarize

def main():
    audits = [read(HERE/"verified.json"), read(BENCH/"verified-fan.json")]
    assert all(s["panel_sha"] == sha(SETUP) for s in audits)
    assert not audits[1]["failed"]
    by_key = [{(d["id"],d["seed"]):d for d in a["verified"]} for a in audits]
    timestamps = []
    records, workers = [],{}
    for q in read(SETUP)["questions"]:
        for slot,seed in enumerate(q["seeds"]):
            key=q["id"],seed
            greedy,fan = (m[key] for m in by_key)
            assert greedy["slot"]==fan["slot"]==slot
            source=HERE/"receipts"/q["id"]/f"{slot}.json"
            assert sha(source)==greedy["receipt_sha"]
            g=read(source)
            workers[g["worker_pid"]]=g["shared_worker_init_cpu_s"]
            timestamps.extend(m for m in g["moves"] if m["legal"]>1)
            lo,hi=greedy["score"],fan["score"]
            records.append(dict(id=q["id"],slot=slot,seed=seed,collection=q["collection"],plan=q["plan"],family=q["family"],
                              draw_score=lo,reference_score=hi,positive=min(lo,hi)>0, log_ratio=math.log(lo/hi) if min(lo,hi)>0 else None,
                              greedy_cpu_s=g["decision_cpu_s"],greedy_moves=greedy["moves"],free_moves=greedy["free_moves"]))
    assert len(records)==186
    s=summarize(records)
    cpu=[r["greedy_cpu_s"] for r in records]
    metrics=dict(games=len(records),moves=sum(r["greedy_moves"] for r in records),free_moves=len(timestamps),
                 decision_cpu_s=sum(cpu),mean_decision_cpu_s_per_game=np.mean(cpu),workers=workers,
                 per_free_cpu_ms_p50_p95_max=(np.percentile([m["cpu_s"] for m in timestamps],[50,95,100])*1000).tolist(),
                 per_free_wall_ms_p50_p95_max=(np.percentile([m["wall_s"] for m in timestamps],[50,95,100])*1000).tolist())
    renames={"draw_score":"greedy_score","reference_score":"fan_score"}
    with (HERE/"scores.csv").open("w") as fp:
        w=csv.DictWriter(fp,fieldnames=[renames.get(k,k) for k in records[0]])
        w.writeheader()
        for r in records:w.writerow({renames.get(k,k):v for k,v in r.items()})
    reversed_records = [dict(r, draw_score=r["reference_score"], reference_score=r["draw_score"],
                            log_ratio=-r["log_ratio"] if r["positive"] else None) for r in records]
    out=dict(direct_greedy_vs_fan=s,fan_vs_direct_greedy=summarize(reversed_records),mac_cpu=metrics,by_plan={plan:summarize([r for r in records if r["plan"]==plan])
                    for plan in sorted({r["plan"] for r in records})},stock_greedy_ledger=sha(HERE/"verified.json"),
             stock_fan_ledger=sha(BENCH/"verified-fan.json"))
    (HERE/"summary.json").write_text(json.dumps(out,indent=2)+"\n")
    print(s["pct"],s["ci_pct"],s["wins"],s["ties"],s["losses"],metrics)

if __name__=="__main__":
    main()

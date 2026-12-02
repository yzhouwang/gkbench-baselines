"""Stratified paired full-game estimates and measured costs for all fresh replication deals."""
import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"bench"))
from report import first_diff,policy_times,summarize_scores

def read(p):return json.loads(p.read_bytes())
def plus(v):return f"{v:+.2f}%"

def main():
    replay=read(HERE/"stock-replay.json")
    lookup={(r["arm"],r["id"],r["slot"]):r for r in replay["verified"]}
    qs=read(HERE.parent/"fanbench/panel.json")["questions"]
    games={};table=[]
    arms=["on","off","fan"];pairs=[("on","off"),("on","fan"),("off","fan")]
    for q in qs:
        for s,seed in enumerate(q["seeds"]):
            row=dict(id=q["id"],family=q["family"],collection=q["collection"],plan=q["plan"],slot=s,seed=seed)
            for a in arms:
                key=a,q["id"],s
                if key not in lookup:
                    row[a+"_score"]=None
                    continue
                p=HERE/"receipts/wall"/a/q["id"]/f"{s}.json"
                assert hashlib.sha256(p.read_bytes()).hexdigest()==lookup[key]["receipt_sha"]
                games[key]=d=read(p);row[a+"_score"]=d["score"]
                row[a+"_cpu"]=sum(m["metrics"].get("policy_cpu_seconds",0) for m in d["moves"])
            for a,b in pairs:
                if (a,q["id"],s) in games and (b,q["id"],s) in games:
                    row[a+"_"+b+"_first_difference"]=first_diff(games[a,q["id"],s],games[b,q["id"],s])
            table.append(row)
    fields=list(dict.fromkeys(n for row in table for n in row))
    with (HERE/"scores.csv").open("w") as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(table)
    contrasts={}
    for a,b in pairs:
        cells=[]
        for q in qs:
            for s in range(3):
                if (a,q["id"],s) in games and (b,q["id"],s) in games:
                    cells.append((q,s,games[a,q["id"],s],games[b,q["id"],s]))
        r=summarize_scores(cells)
        aa,bb=[row[2] for row in cells],[row[3] for row in cells]
        ac,bc=policy_times(aa),policy_times(bb)
        metric="scorer_lifetime_cpu_s" if ac["hard"] or bc["hard"] else "decision_cpu_s"
        r.update(cpu_metric=metric,cpu_pct=100*(ac[metric]/bc[metric]-1),
                 divergence_games=sum(first_diff(x,y) is not None for x,y in zip(aa,bb)))
        contrasts[a+"/"+b]=r
    costs={arm:policy_times([d for (a,q,s),d in games.items() if a==arm]) for arm in arms}
    activation={}
    for arm in ("on","off"):
        c=Counter()
        for (a,q,s),doc in games.items():
            if a!=arm:continue
            for x in doc["moves"]:
                m=x["metrics"]
                if "root_menu" not in m:continue
                c["free"]+=1;c["partial"]+=(m["completed_worlds"]<m["requested_worlds"])
                c["zero"]+=not m["completed_worlds"];c["refusal"]+=bool(m["refusal"])
                c["affected"]+=bool(abs(m["raw_sums"][0]-m["objective_sums"][0])>1e-6 or abs(m["raw_sums"][1]-m["objective_sums"][1])>1e-6)
                c["events"]+=sum(m["winning_path_events"])
        activation[arm]=dict(c)
    out=dict(panel_sha=replay["panel"],core=replay["stock"],total_planned_deals=60,families=20,
             contrasts=contrasts,costs=costs,events=activation,failed=replay["failed"],verified_games=len(lookup),
             verified_moves=sum(r["moves"] for r in lookup.values()))
    (HERE/"summary.json").write_text(json.dumps(out,indent=2)+"\n")
    content=["# 信息罚项的独立整局复制 / Independent full-game replication","",
          "在打开首轮统计前封存 20 个不同家族、60 副自然新牌序和全部算法参数。五个集合各四族、每族三副。每个家族与第一面板及本次拟合数据互斥。三种算法各自在 Mac 上从头打到终局。原版 FanBudget 的逐局真实选招成本也在同一台机器重新测量。","",
          "| 比较 | 完整对局 | 等家族权重几何差 | 95% 区间 | 胜 / 平 / 负 | 实际 CPU 差 |","|---|---:|---:|---:|---:|---:|"]
    for k,r in contrasts.items():
        content.append(f"| {k} | {r['complete_pairs']} | {plus(r['pct'])} | {plus(r['ci_pct'][0])} 至 {plus(r['ci_pct'][1])} | {r['wins']} / {r['ties']} / {r['losses']} | {plus(r['cpu_pct'])} |")
    content+=["", "on 为开启罚项、off 为关闭罚项，两个方案每个候选世界均用 10,000 原生转移。fan 是正式发布的 FanBudget。区间按集合内题族、题族内配对牌序分层自助重抽 20,000 次；题族等权。","",
             "| 策略 | 完整局数 | 实际选招 CPU 秒 | 非必走决策 p50 / p95 / max 秒 | 软 / 硬超时 |","|---|---:|---:|---:|---:|"]
    for a in arms:
        t=costs[a];quant=" / ".join(f"{x:.3f}" for x in t["per_free_wall_p50_p95_max_s"])
        content.append(f"| {a} | {t['games']} | {t['decision_cpu_s']:.2f} | {quant} | {t['soft']} / {t['hard']} |")
    content+=["",f"原版 rules 67 裁判复核 {len(lookup)} 局、{out['verified_moves']:,} 着，正式运行失败的有 {len(replay['failed'])} 局。两组开关在 {contrasts['on/off']['divergence_games']} 副牌序中改变过出牌。开罚的 {activation['on']['free']} 个可选决策中有 {activation['on']['affected']} 次出现非零目标修正；原生搜索拒绝 {activation['on']['refusal']} 次，关罚为 {activation['off']['refusal']} 次。成对比较的 CPU 字段和分母见数据。","",
              "[封存设计](design.md) · [自然开局清单](../fanbench/panel.json) · [逐局成绩](scores.csv) · [分组、计算和区间](summary.json) · [独立原版回放](stock-replay.json)","",
             "## English","",f"The replication used 60 fresh deals in 20 separate families that did not participate in the initial pilot or fitting. On/off changed the paired geometric score by {plus(contrasts['on/off']['pct'])}; the release comparison on/FanBudget was {plus(contrasts['on/fan']['pct'])}. The two groups were preregistered before the first pilot scores were opened. Original referee replay results, runtime and failures are reported above."]
    (HERE/"RESULTS.md").write_text("\n".join(content)+"\n")
    print(json.dumps(contrasts,indent=2))

if __name__=="__main__":main()

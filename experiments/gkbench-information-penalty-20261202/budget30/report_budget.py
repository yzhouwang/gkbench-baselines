"""Pair verified 30-world exams with the identical natural starts of the 16-world replication."""
import argparse,csv,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'bench'))
from report import policy_times,first_diff,summarize_scores
def read(p):return json.loads(p.read_bytes())
def plus(x):return f'{x:+.2f}%'
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--arms',nargs='+',required=True,choices=['on30','off30'])
    opt=p.parse_args();original=HERE.parent/'replication'
    checks=[read(original/'stock-replay.json'),read(HERE/('stock-replay-'+'-'.join(opt.arms)+'.json'))]
    scores={}
    for ch,base in zip(checks,(original,HERE)):
        for t in ch['verified']:
            path=base/'receipts/wall'/t['arm']/t['id']/f"{t['slot']}.json"
            assert hashlib.sha256(path.read_bytes()).hexdigest()==t['receipt_sha']
            scores[t['arm'],t['id'],t['slot']]=read(path)
    qs=read(HERE.parent/'fanbench/panel.json')['questions']
    pairs=[('on30','fan'),('on30','on')]
    if 'off30' in opt.arms:pairs += [('on30','off30'),('off30','fan'),('off30','off')]
    summary={}
    for a,b in pairs:
        cells=[]
        for q in qs:
            for s in range(3):
                ka,kb=(a,q['id'],s),(b,q['id'],s)
                if ka in scores and kb in scores:cells.append((q,s,scores[ka],scores[kb]))
        r=summarize_scores(cells)
        aa,bb=[c[2] for c in cells],[c[3] for c in cells]
        ac,bc=policy_times(aa),policy_times(bb)
        metric='scorer_lifetime_cpu_s' if ac['hard'] or bc['hard'] else 'decision_cpu_s'
        r.update(cpu_metric=metric,cpu_left=ac[metric],cpu_right=bc[metric],cpu_pct=100*(ac[metric]/bc[metric]-1),
                 divergent_games=sum(first_diff(x,y) is not None for x,y in zip(aa,bb)))
        r['within_5pct_cpu']=abs(r['cpu_pct'])<=5
        summary[a+'/'+b]=r
    allarms=['fan','on','off',*opt.arms]
    cost={a:policy_times([d for (arm,_,_),d in scores.items() if arm==a]) for a in allarms}
    qrows=[]
    for q in qs:
        for s,seed in enumerate(q['seeds']):
            row=dict(id=q['id'],family=q['family'],collection=q['collection'],plan=q['plan'],slot=s,seed=seed)
            for a in allarms:
                d=scores.get((a,q['id'],s));row[a+'_score']=None if d is None else d['score']
                row[a+'_CPU']=None if d is None else sum(x['metrics'].get('policy_cpu_seconds',0) for x in d['moves'])
            qrows.append(row)
    with (HERE/'scores.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(qrows[0]));writer.writeheader();writer.writerows(qrows)
    extra=checks[1]
    doc=dict(contrasts=summary,costs=cost,verified_wide_games=len(extra['verified']),verified_wide_moves=sum(x['moves'] for x in extra['verified']),
             failed=extra['failed'],replication_reference_verified_games=len(checks[0]['verified']),panel_sha=extra['panel_sha'])
    (HERE/'summary.json').write_text(json.dumps(doc,indent=2)+'\n')
    text=['# 用释放的 CPU 增加配对牌序 / CPU-calibrated 30-world search','',
          '首个面板上，16 世界罚项搜索花了 126.67 进程 CPU 秒，FanBudget 花了 230.51 秒。据此在读取第二面板成绩前固定为 30 世界。估算为 16 × 230.51 / 126.67 ≈ 29.12，取最近偶数。候选与原生转移数沿用冻结版本。真实程序及 20 族、60 副开局与第二面板逐字核对。','',
          '| 对照 | 完整对局 | 终局几何变化 | 95% 区间 | 胜 / 平 / 负 | 实际 CPU 差 |',
          '|---|---:|---:|---:|---:|---:|']
    for k,r in summary.items():
        text.append(f"| {k} | {r['complete_pairs']} | {plus(r['pct'])} | {plus(r['ci_pct'][0])} 至 {plus(r['ci_pct'][1])} | {r['wins']} / {r['ties']} / {r['losses']} | {plus(r['cpu_pct'])} |")
    r=summary['on30/fan']
    text+=['',f"on30/FanBudget 同牌序实际 CPU 分别为 {r['cpu_left']:.2f}、{r['cpu_right']:.2f} 秒。预设 ±5% 匹配窗判断为{'达到' if r['within_5pct_cpu'] else '未达到'}。每个家族先平均其正分配对对数比，再平均家族并指数化。区间在集合内重抽家族，在家族内重抽牌序，共 20,000 次。",
           '',f"原规则 67 裁判独立重放 {doc['verified_wide_games']} 个新增完整对局、{doc['verified_wide_moves']:,} 个动作，并逐步核对 30 个世界、10,000 次转移、对应罚项开关。新增运行失败 {len(doc['failed'])} 局。", '',
           '[冻结方案](design.md) · [逐局原始对照](scores.csv) · [计算量和置信区间](summary.json) · [原核裁判回放](stock-replay-'+'-'.join(opt.arms)+'.json)','',
           '## English','',
           f"The prespecified 30-world challenger changed the family-weighted score by {plus(r['pct'])} versus the released FanBudget with {plus(r['cpu_pct'])} measured CPU change. The budget came only from timing the previous, disjoint 20-deal pilot. The evaluation uses 60 independent natural starts and the original rules-67 referee."]
    (HERE/'RESULTS.md').write_text('\n'.join(text)+'\n')
    print(json.dumps(summary,indent=2))

if __name__=='__main__':main()

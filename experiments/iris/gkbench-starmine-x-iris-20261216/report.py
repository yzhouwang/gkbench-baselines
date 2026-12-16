"""Check the private Iris receipts against the panel before reporting raw scores."""
import csv, hashlib, json, math
from pathlib import Path
from statistics import fmean, median
from collections import Counter, defaultdict
import sys
ROOT=Path(__file__).resolve().parent
def read(f):return json.loads(f.read_bytes())
def percentile(samples,q):
    values=sorted(samples)
    left=(len(values)-1)*q
    a,b=math.floor(left),math.ceil(left)
    return values[a]+(values[b]-values[a])*(left-a)
def summary(rows):
    def avg(k):return fmean(r[k] for r in rows)
    def total(k):return sum(r[k] for r in rows)
    positive=[r['score'] for r in rows if r['score']>0]
    ms=[m for r in rows for m in r['step_ms']]
    return dict(n=len(rows),questions=len({r['question'] for r in rows}),positive=len(positive),
                geo=math.exp(fmean(math.log(x) for x in positive)) if positive else None,mean=avg('score'),
                p50_ms=median(ms),p95_ms=percentile(ms,.95),max_ms=max(ms),
                decisions=len(ms),secs=avg('secs'),elapsed=avg('elapsed'),cpu=avg('cpu'),
                over10=sum(v>10000 for v in ms),over_sdk=total('over_steps'),
                races=total('races'),proposals=total('proposals'),accepted=total('accepted'))
def dump_csv(name,items):
    with (ROOT/name).open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.DictWriter(f,fieldnames=list(items[0]))
        writer.writeheader()
        writer.writerows(items)
def main(partial=False):
    panel=read(ROOT/'panel.json')
    expected={(u['question'],u['slot']):u for u in panel}
    ids=read(ROOT/'scope.json')['hif']['ids']
    assert len(panel)==len(expected)==len(set(u['seed'] for u in panel))==960
    assert set(expected)=={(q,i) for q in ids for i in range(8)}
    cases={}
    for f in (ROOT/'practice').glob('*.json'):
        r=read(f)
        k=(r['question'],r['slot'])
        assert k not in cases and all(r[field]==v for field,v in expected[k].items())
        assert r['algo']=='Starmine-X Iris' and r['replayed'] and r['finished']
        assert len(r['step_ms'])==len(r['actions'])==r['decisions']
        assert 0<=r['accepted']<=r['proposals']<=r['races']<=r['decisions']
        assert abs(sum(r['step_ms'])/1000-r['secs'])<.002
        cases[k]=r
    rows=[cases[k] for k in sorted(cases)]
    print('verified',len(rows),'of',len(panel), 'slots',dict(sorted(Counter(r["slot"] for r in rows).items())))
    if partial:
        print(summary(rows))
        return
    assert cases.keys()==expected.keys()
    groups={'全部':rows}
    for code in ['Sense','Logic','Anomaly']:
        groups[code]=[r for r in rows if r['plan']==code]
    for code,label in [('stance','Anomaly 指针'),('full_power','Anomaly 全力')]:
        groups[label]=[r for r in rows if r['mechanic']==code]
    results={name:summary(g) for name,g in groups.items()}
    print(json.dumps(results,indent=1,ensure_ascii=False))
    (ROOT/'summary.json').write_text(json.dumps(results,indent=2,ensure_ascii=False)+'\n')
    dump_csv('games.csv',[dict(**{k:v for k,v in r.items() if k not in ('actions','step_ms')},max_ms=max(r['step_ms']),over10=sum(t>10000 for t in r['step_ms'])) for r in rows])
    dump_csv('questions.csv',[dict(question=q,plan=cases[q,0]['plan'],mechanic=cases[q,0]['mechanic'],**summary([cases[q,i] for i in range(8)])) for q in ids])
    a=results['全部']
    lines=['# Starmine-X Iris · HIF 核心练习','',
        '工作站，RTX 5090，16 局并发，每局一个 CPU 线程。GKBench v67，每步 10 秒。120 题各 8 个练习牌序。全部由本地裁判重放核分。此表只含练习成绩，无法从练习分计算官网保密牌序的相对上限或排名。','',
        '| 类型 | 题数 | 局数 | 几何分 | 平均分 | 每步 P50 / P95 | 每局思考 | 每局 CPU | 超 10 秒 |',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for name,z in results.items():
        lines.append(f"| {name} | {z['questions']} | {z['n']} | {z['geo']:,.0f} | {z['mean']:,.0f} | {z['p50_ms']:.0f} / {z['p95_ms']:.0f} ms | {z['secs']:.2f} s | {z['cpu']:.2f} s | {z['over10']} |")
    lines+=['',f"几何分取 {a['positive']} 个正终分的几何平均，均分计入所有局。共 {a['decisions']:,} 步，最长 {a['max_ms']/1000:.3f} 秒。SDK 记录 {a['over_sdk']} 步超时。最后两行是 Anomaly 的细分。",
            '',f"三类偶像沿用冻结的 lin_greedy。Racing 比较 {a['races']:,} 次，提出改选 {a['proposals']:,} 次，线性模型采纳 {a['accepted']:,} 次，占 {a['accepted']/a['proposals']:.1%}。末三回合由 wl2 接管。",
            '','[逐局](games.csv) · [逐题](questions.csv) · [统计](summary.json) · [牌序清单](panel.json) · [三类回放校验](official/practice.json)']
    (ROOT/'RESULTS.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':main('--partial' in sys.argv)

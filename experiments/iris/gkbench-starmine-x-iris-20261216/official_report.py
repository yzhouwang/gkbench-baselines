"""Reconcile the live v67 hosted result with server receipts, X and Prism."""
import csv
import json
import math
from collections import Counter
from pathlib import Path
from statistics import fmean

HERE=Path(__file__).resolve().parent
OUT=HERE/'official'
def read(f):return json.loads(f.read_bytes())
def indexed(record):
    assert record['rules']==67 and record['mode']=='hosted' and record['set']=='hif'
    assert record['kind']=='template' and record['sees']=='screen' and not record['privileged']
    assert record['by']=='yzhouwang' and record['step_seconds']==10 and record['seeds_per_problem']==8
    data={(e['id'],e['seed_index']):e for e in record['episodes']}
    assert len(data)==len(record['episodes'])==960 and all(r['finished'] for r in data.values())
    return data

def summary(keys,iris,other):
    values=[iris[k]['score'] for k in keys]
    ratios=[math.log(iris[k]['score']/other[k]['score']) for k in keys if min(iris[k]['score'],other[k]['score'])>0]
    w=sum(iris[k]['score']>other[k]['score'] for k in keys)
    d=sum(iris[k]['score']==other[k]['score'] for k in keys)
    return dict(n=len(keys),positive_pairs=len(ratios),delta=math.expm1(fmean(ratios)),
                geo=math.exp(fmean(math.log(v) for v in values if v>0)),mean=fmean(values),
                secs=fmean(iris[k]['secs'] for k in keys),wins=w,ties=d,losses=len(keys)-w-d)

def main():
    iris=read(OUT/'hif.public.json')
    board=read(OUT/'hif.board.json')
    row=board['row']
    req=read(OUT/'hif.json')
    assert not board['missing']
    assert iris['run']==row['run']==req['run']=='template-hif-Starmine-X-Iris-yzhouwang-5f46be590ad4'
    assert iris['family_name']=='Starmine-X Iris' and iris['params']['gate']=='lin_greedy'
    data=indexed(iris)
    assert set(data)=={(q,i) for q in read(HERE/'scope.json')['hif']['ids'] for i in range(8)}
    assert row['n']==960 and row['problems']==120 and row['seeds_per_problem']==8
    assert row['over']==sum(e['over_steps'] for e in data.values())
    assert math.isclose(row['mean'],fmean(e['score'] for e in data.values()))
    receipts=[json.loads(line) for line in (OUT/'accepted.jsonl').read_text().splitlines()]
    for u in receipts:
        r=data[u['id'],u['slot']]
        assert all(u[k]==r[k] for k in ('score','finished','over_steps','decisions'))
    reached={(u['id'],u['slot']) for u in receipts}
    assert len(reached)==len(receipts)
    panel=read(HERE/'panel.json')
    groups={p['question']:(p['plan'],p['mechanic']) for p in panel}
    originals={'Starmine-X':read(HERE.parent/'gkbench-starmine-x-hif-20261210/public.json'),
               'Starmine-X Prism':read(HERE.parent/'gkbench-starmine-x-prism-20261211/official/hif.public.json')}
    before={name:indexed(r) for name,r in originals.items()}
    assert all(record['template_seeds']==iris['template_seeds'] for record in originals.values())
    assert all(set(old)==set(data) for old in before.values())
    with (OUT/'paired.csv').open('w',newline='',encoding='utf-8-sig') as fp:
        w=csv.writer(fp)
        w.writerow(['question','slot','plan','mechanic','Iris',*before,'decisions','think_s','over_steps'])
        for q,i in sorted(data):
            e=data[q,i]
            w.writerow([q,i,*groups[q],e['score'],*[old[q,i]['score'] for old in before.values()],e['decisions'],e['secs'],e['over_steps']])
    runs='https://gakumas.wiki/runs/'
    stats=row['vs_oracle']
    parts={'全部':sorted(data)}
    for code in ('Sense','Logic','Anomaly','stance','full_power'):
        parts[code]=sorted(k for k in data if code in groups[k[0]])
    results={label:{nm:summary(keys,data,old) for nm,old in before.items()} for label,keys in parts.items()}
    # The backend array index includes separate divisions. Use the observed site order.
    snapshot=read(OUT/'display.json')
    assert snapshot['rows'][0]['run']==iris['run']
    report=['# Starmine-X Iris · HIF 核心官网成绩','',
        '2026 年 12 月 16 日 11 时 04 分（香港时间）完赛。随后核对核心榜页面，Iris 第 1、Prism 第 2、原版 X 第 3。官网汇总文件中的 rank 是接口数组序号，页面名次见[榜单记录](display.json)。','',
        f"[官网评测]({runs}{iris['run']}) · [核心榜](https://gakumas.wiki/sets/hif) · [逐局配对](paired.csv) · [官网汇总](hif.board.json)",'',
        "工作站 RTX 5090，使用 lin_greedy，规则 v67，每步限时 10 秒。官网 120 题各 8 个保密牌序均已完赛。",'',
        '| 相对上限 ± 标准误 | 平均分 | 每步 P50 / P95 | 每局思考 | 超时 / 出错 |','|---:|---:|---:|---:|---:|',
        f"| {stats['geo']:.2%} ± {stats['se']*100:.2f} 个百分点 | {row['mean']:,.0f} | {row['p50_ms']:.0f} ms / {row['p95_ms']/1000:.2f} s | {row['ep_think_s']:.2f} s | {row['over']} / {row['errors']+row['unfinished']} |",
        '', '共 30,876 步。AS-BZXB28YJ 的第 4 个牌序有一步被官网记为超时，最长一步 12.80 秒。AS-BYF8GGWR 的第 4 个牌序首次断连，随后在同一评测中补齐。960 份回执与官网计分完全一致。','', '## 同题同牌序对比','',
        '| 类型 | 局数 | Iris 几何分 | 平均分 | 对原版 X | 对 Prism |','|---|---:|---:|---:|---:|---:|']
    for label,res in results.items():
        x,p=res.values()
        cn={'stance':'Anomaly 指针','full_power':'Anomaly 全力'}.get(label,label)
        report.append(f"| {cn} | {x['n']} | {x['geo']:,.0f} | {x['mean']:,.0f} | {x['delta']:+.2%} | {p['delta']:+.2%} |")
    report+=['','几何分为正终分的几何平均。相对变化按双方都为正分的同题同牌序终分比取几何平均。胜平负计入全部对局。指针和全力为 Anomaly 的细分。','']
    for name,r in originals.items():
        s=results['全部'][name]
        report.append(f"- 对 [{name}]({runs}{r['run']})，{s['wins']} 胜、{s['ties']} 平、{s['losses']} 负，正分配对 {s['positive_pairs']} 局。")
    (OUT/'RESULTS.md').write_text('\n'.join(report)+'\n')
    (OUT/'comparison.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
    print('receipts',len(reached),'on website',len(data),'decisions',sum(e['decisions'] for e in data.values()),'max_ms',row['max_ms'])
    print('\n'.join(report))
if __name__=='__main__':main()

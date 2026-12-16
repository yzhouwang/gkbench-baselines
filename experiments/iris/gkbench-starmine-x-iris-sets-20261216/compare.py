"""Check hosted v67 runs, then pair Iris and Prism by (set, question, secret slot)."""
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean
import json, math, csv, random, sys
ROOT=Path(__file__).resolve().parent
OFF=ROOT/"official"
URL="https://gakumas.wiki/runs/"
TITLE={'nia':'N.I.A','hajime':'初','idolroad':'偶像之路'}
PLANS={2:'Sense',3:'Logic',4:'Anomaly'}
def read(path):return json.loads(path.read_bytes())
def entries(run,key,name):
    assert run['rules']==67 and run['mode']=='hosted' and run['sees']=='screen' and not run['privileged']
    assert run['kind']=='template' and run['by']=='yzhouwang' and run['set']==key and run['step_seconds']==10
    assert run['family_name']==name
    eps={(key,e['id'],e['seed_index']):e for e in run['episodes']}
    assert len(eps)==len(run['episodes']) and all(e['finished'] for e in eps.values())
    return eps

def read_lines(path):
    if path.exists():
        return [json.loads(x) for x in path.read_text().splitlines(keepends=True) if x.endswith('\n')]
    return []

def summary(keys,I,P,bootstrap=False):
    common=sorted(set(keys)&I.keys()&P.keys())
    if not common:return {}
    pairs=[(I[k]['score'],P[k]['score']) for k in common]
    logs={k:math.log(I[k]['score']/P[k]['score']) for k in common if min(I[k]['score'],P[k]['score'])>0}
    result=dict(paired=len(common),positive=len(logs),geo_gain=math.expm1(fmean(logs.values())) if logs else None,
                mean_I=fmean(a for a,b in pairs),mean_P=fmean(b for a,b in pairs),
                wins=sum(a>b for a,b in pairs),ties=sum(a==b for a,b in pairs),losses=sum(a<b for a,b in pairs),
                seconds_I=fmean(I[k]['secs'] for k in common),seconds_P=fmean(P[k]['secs'] for k in common))
    if bootstrap and logs:
        # Keep all deals of a question together. Preserve the set composition.
        blocks=defaultdict(lambda:defaultdict(list))
        for (s,q,i),x in logs.items():blocks[s][q].append(x)
        groups=[[(sum(g),len(g)) for g in block.values()] for block in blocks.values()]
        rng=random.Random(20261216)
        draws=[]
        for _ in range(10000):
            num=0.;den=0
            for group in groups:
                for x,n in rng.choices(group,k=len(group)):num+=x;den+=n
            draws.append(math.expm1(num/den))
        draws.sort()
        result['interval']=[draws[249],draws[9749]]
    return result

def main(partial=False):
    scope=read(ROOT/'scope.json')
    plans=read(OFF/'plans.json')
    accepted=read_lines(OFF/'accepted.jsonl')
    receipts={(e['set'],e['id'],e['slot']):e for e in accepted}
    assert len(receipts)==len(accepted)
    I={};P={};expected=set();boards={};allcells=[]; stats={}
    for key,s in scope.items():
        req=read(OFF/f'{key}.json')
        assert req['policy']['params']['gate']=='lin_greedy' and req['policy']['name']=='Starmine-X Iris'
        keys={(key,q,i) for q in s['ids'] for i in range(s['seeds'])}
        assert len(keys)==s['places']
        expected.update(keys)
        prior=read(OFF/f'{key}.prism.json')
        assert prior['run']==read(ROOT/'prism.json')[key]
        p=entries(prior,key,'Starmine-X Prism')
        assert p.keys()<=keys
        P.update(p)
        if partial:
            subset={k:r for k,r in receipts.items() if k in keys}
            print(key,len(subset),'of',len(keys),summary(keys,subset,p))
            continue
        current=read(OFF/f'{key}.public.json')
        b=read(OFF/f'{key}.board.json')
        new=b['row'];old=read(OFF/f'{key}.prism.board.json')
        i=entries(current,key,'Starmine-X Iris')
        assert current['run']==new['run']==req['run'] and prior['run']==old['run']
        assert current['template_seeds']==prior['template_seeds'] and current['seeds_per_problem']==prior['seeds_per_problem']==s['seeds']
        assert current['params']==req['policy']['params'] and current['eval']==req['eval']
        assert i.keys()<=keys and keys-i.keys()=={(key,q,n) for q,n in b['missing']}
        for board,records in ((new,i),(old,p)):
            assert board['n']==len(records) and board['over']==sum(z['over_steps'] for z in records.values())
            assert board['problems']==len({k[1] for k in records}) and not board['errors'] and not board['unfinished']
            assert math.isclose(board['mean'],fmean(z['score'] for z in records.values()))
        boards[key]=(new,old)
        I.update(i)
        stats[key]=summary(keys,i,p,True)
        stats[key].update(iris_missing=sorted(keys-i.keys()),prism_missing=sorted(keys-p.keys()),
             iris_relative=new['vs_oracle']['geo'],prism_relative=old['vs_oracle']['geo'],
             pp=100*(new['vs_oracle']['geo']-old['vs_oracle']['geo']),
             by_plan={name:summary([k for k in keys if plans[key][k[1]]==code],i,p) for code,name in PLANS.items()})
    if partial:return
    assert I.keys()==receipts.keys()
    for k,e in receipts.items():
        assert all(e[t]==I[k][t] for t in ('score','finished','over_steps','decisions'))
    for k in sorted(expected):
        key,q,n=k
        a=I.get(k,{});b=P.get(k,{})
        good=min(a.get("score",0),b.get("score",0))>0
        allcells.append(dict(collection=key,question=q,slot=n,plan=PLANS[plans[key][q]],iris=a.get('score'),prism=b.get('score'),
             iris_seconds=a.get('secs'),prism_seconds=b.get('secs'),iris_over=a.get('over_steps'),prism_over=b.get('over_steps'),
             ratio=a['score']/b['score'] if good else None))
    assert len(allcells)==len(expected)==413
    with (ROOT/'paired.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(allcells[0]));w.writeheader();w.writerows(allcells)
    stats['combined']=summary(expected,I,P,True)
    (ROOT/'stats.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2)+'\n')
    report=['# Starmine-X Iris 和 Prism 的官网对比','',
        f'2026 年 12 月 16 日，工作站 RTX 5090，GKBench v67 保密牌序，每步 10 秒。Iris 使用 HIF 的 lin_greedy 权重。官网核收 {len(I)}/{len(expected)} 局，{sum(x["over_steps"] for x in I.values())} 步超时。','',
        '官网没有为这三个集合另列核心题单。本次按 Prism 题号及牌序数运行，覆盖 N.I.A 全部 39 题、初全部 48 题和偶像之路 163 题中的 161 题。偶像之路沿用 Prism 的 161 题范围，按公开偶像卡 ID 选择混合专家及 Racing 预算。','',
        '| 集合 | Iris 局数 | Prism 相对上限 | Iris 相对上限 | 变化（百分点） | Prism 均分 | Iris 均分 | Iris 每局思考 | 超时 / 出错 |',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for key,(new,old) in boards.items():
        r=stats[key]
        report.append(f"| [{TITLE[key]}]({URL}{new['run']}) | {new['n']}/{scope[key]['places']} | [{r['prism_relative']:.2%}]({URL}{old['run']}) | {r['iris_relative']:.2%} | {r['pp']:+.2f} | {old['mean']:,.0f} | {new['mean']:,.0f} | {new['ep_think_s']:.2f} s | {new['over']} / {new['errors']+new['unfinished']} |")
    report+=['','2026 年 12 月 16 日核对官网显示名次，Iris 和 Prism 在 [N.I.A](https://gakumas.wiki/sets/nia) 分别为第 2 和第 3，在[初](https://gakumas.wiki/sets/hajime) 为第 3 和第 1，在[偶像之路](https://gakumas.wiki/sets/idolroad) 为第 2 和第 3。原始回执的 rank 是接口数组序号。','',
              f"合计每局思考时间从 {stats['combined']['seconds_P']:.2f} 秒增至 {stats['combined']['seconds_I']:.2f} 秒。官网相对上限按每版自己的正分记录计算，初的两版分母不同。"]
    report+=['','## 相同题目、相同牌序的终分比较','',
        '| 集合 | 配对 | 双方正分 | 配对几何变化 | 按题重抽 95% 区间 | 胜 / 平 / 负 |',
        '|---|---:|---:|---:|---:|---:|']
    for key,d in stats.items():
        lo,hi=d['interval']
        report.append(f"| {TITLE.get(key,'合计')} | {d['paired']} | {d['positive']} | {d['geo_gain']:+.2%} | {lo:+.2%} 至 {hi:+.2%} | {d['wins']} / {d['ties']} / {d['losses']} |")
    report+=['','每个双方正分的共同牌序等权，取 Iris 与 Prism 终分之比的几何平均再减一。胜平负含零分局。区间在每个集合内按题有放回重抽 10,000 次，每题保留全部正分配对。合计为这三个集合的配对统计，官网没有给它单独排名。','']
    for k in sorted(expected-I.keys() | (expected-P.keys())):
        absent='、'.join(name for name,rows in [('Iris',I),('Prism',P)] if k not in rows)
        report.append(f"- {TITLE[k[0]]} {k[1]}（牌序下标 {k[2]}）在 {absent} 缺项，未参与配对。")
    for k in sorted(I.keys()&P.keys()):
        if min(I[k]['score'],P[k]['score'])==0:
            report.append(f"- {TITLE[k[0]]} {k[1]}（牌序下标 {k[2]}）的 Iris / Prism 分数为 {I[k]['score']} / {P[k]['score']}，只计均分和胜平负。")
    for k in sorted(expected-I.keys()):
        failures=[e for e in read_lines(OFF/'unaccepted.jsonl') if (e['set'],e['id'],e['slot'])==k]
        if failures and all('NativeUnsupported' in e['error'] for e in failures):
            report.append(f"- {k[1]} 的 Iris 评测尝试 {len(failures)} 次，均由原版 v67 裁判返回 NativeUnsupported，保留缺项。")
    check=OFF/'incumbent-check.json'
    if check.exists():
        guard=read(check)
        k=('idolroad',guard['question'],guard['slot'])
        extra='官网已受理，纳入配对。' if k in I else '该局仍未计分。'
        report+=['',f"偶像之路 {k[1]} 的首批模拟不完整，随后在工作站的 wl2 模拟中遇到 NativeUnsupported。仅续跑该未计分的格子。Racing 在缺少完整改选数据时保留网络首选 {guard['partial_vetoes']} 次，wl2 模拟异常时使用最近记录的合法候选 {guard['incumbents']} 次。{extra}未改权重、v67 裁判或此前已受理的成绩。"]
    hj=[k for k in I.keys()&P.keys() if k[0]=='hajime']
    shortfall=sum(P[k]['score']-I[k]['score'] for k in hj)
    impact=sum(P[k]['score']-I[k]['score'] for k in hj if k[1]=='AS-HSAEP7SF')
    if shortfall>0:
        report+=['',f'初的 AS-HSAEP7SF 两局合计少 {impact:,} 分，占全部 96 局净差的 {impact/shortfall:.1%}。']
    report+=['','[逐局对照](paired.csv) · [分类型统计](stats.json) · [冻结题单](scope.json)']
    (ROOT/'RESULTS.md').write_text('\n'.join(report)+'\n')
    print('\n'.join(report))
if __name__=='__main__':main('--partial' in sys.argv)

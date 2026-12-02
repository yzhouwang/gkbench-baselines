"""Report the frozen horizon of 32 discovery / 16 holdout decks and sampling sensitivities."""
import csv,json,math
from collections import defaultdict
from pathlib import Path
from statistics import fmean
import numpy as np
HERE=Path(__file__).resolve().parent
def positive_ratio(pairs):
    return [math.log(a/b) for a,b in pairs if min(a,b)>0]
def ci(rows):
    groups=defaultdict(lambda:defaultdict(list))
    for r in rows:groups[r['specialty']][r['family']].append(r['logs'])
    data=np.array([list(fs.values()) for fs in groups.values()])
    assert data.shape==(6,2,2,16)
    rng=np.random.default_rng(81341)
    fam=rng.integers(2,size=(10000,6,2,1,1))
    states=np.take_along_axis(data[None],fam,axis=2)
    decks=rng.integers(16,size=states.shape)
    draws=np.take_along_axis(states,decks,axis=4).mean(axis=(1,2,3,4))
    return (100*np.expm1(np.quantile(draws,[.025,.975]))).tolist()
def main():
    files=sorted((HERE/'rows').glob('*.json'));assert len(files)==24
    res=defaultdict(list)
    agreement=[];population=0
    for file in files:
        v=json.loads(file.read_bytes());fit=[r['scores'] for r in v['worlds'] if r['domain']=='choose'];test=[r['scores'] for r in v['worlds'] if r['domain']=='score']
        assert len(fit)==32 and len(test)==16 and len({r['hash'] for r in v['worlds']})==48
        original=json.loads((HERE.parents[0]/'rows/old'/file.name).read_bytes())
        assert set(r['hash'] for r in v['worlds']).isdisjoint(r['deck'] for r in original['rows'])
        rank=v['rank'];population+=len(v['worlds'])*len(rank)
        menu=[rank.index(a) for a in v['menu']]; old=rank.index(v['actual'])
        def pick(ids,worlds):return max(ids,key=lambda j:fmean(math.log1p(r[j]) for r in worlds))
        i1=pick(range(len(rank)),fit[:16]);i2=pick(range(len(rank)),fit[16:])
        agreement.append((i1==i2,(i1<2)==(i2<2)))
        for n in [4,16,32]:
            chosen_all=pick(range(len(rank)),fit[:n]);chosen_top=pick(range(2),fit[:n]);chosen_menu=pick(menu,fit[:n])
            for name,a,b in [('candidate',chosen_all,chosen_top),('ordering',chosen_menu,old)]:
                vals=[(r[a],r[b]) for r in test];logs=positive_ratio(vals);assert len(logs)==16
                res[name,n].append(dict(tag=v['tag'],family=v['family'],specialty=v['specialty'],changed=a!=b,rank_a=a+1,rank_b=b+1,
                                  logs=logs,optimism=fmean(positive_ratio([(r[a],r[b]) for r in fit[:n]])),wtl=[sum(i>j for i,j in vals),sum(i==j for i,j in vals),sum(i<j for i,j in vals)]))
    out=[];details=[]
    for (name,n),rows in res.items():
        percentage=lambda m:100*math.expm1(m)
        data=dict(contrast=name,discovery=n,changed=sum(r['changed'] for r in rows),test=percentage(fmean(x for r in rows for x in r['logs'])),
                  selection=percentage(fmean(r['optimism'] for r in rows)),ci=ci(rows),wtl=[sum(r['wtl'][k] for r in rows) for k in range(3)])
        out.append(data)
        for r in rows:details.append(dict(contrast=name,n=n,tag=r['tag'],rank_a=r['rank_a'],rank_b=r['rank_b'],test=percentage(fmean(r['logs']))))
    with (HERE/'states.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(details[0]));w.writeheader();w.writerows(details)
    (HERE/'summary.json').write_text(json.dumps(dict(results=out,states=len(files),terminal_rollouts=population,half_winner_matches=sum(x for x,y in agreement)),indent=2)+'\n')
    text=['# 增加选招牌序后的复核 / Larger discovery samples','',f'在同一批 24 个画面，对 125 个合法首步各做 32 副提名和 16 副独立评分，共 {population:,} 次终局续打。与上一轮使用独立随机命名空间。所有选择冻结后在同一批 16 副牌上打分。将 32 副提名牌序平分，两个半样本的全动作赢家在 '+str(sum(x for x,y in agreement))+'/24 个画面相同。','',
          '| 比较 | 提名牌序 | 改选画面 | 提名内几何收益 | 独立牌序收益 | 题族与牌序重抽 95% 区间 |','|---|---:|---:|---:|---:|---|']
    for r in out:
        lo,hi=r['ci'];label='全体对 Top-2' if r['contrast']=='candidate' else '在 FanBudget 原菜单重排'
        text.append(f"| {label} | {r['discovery']} | {r['changed']}/24 | {r['selection']:+.2f}% | {r['test']:+.2f}% | {lo:+.2f}% 至 {hi:+.2f}% |")
    text+=['','复用这些条件牌序的估计对象是旧 UINet 续行下的有限预算选招程序；换用其他续行策略，可达到的缺口也会变化。','',
           'All score contrasts on the final decks use paired positive terminal scores. [逐画面数据](states.csv) · [方案](PLAN.md)']
    (HERE/'RESULTS.md').write_text('\n'.join(text)+'\n')
    print('\n'.join(text))
if __name__=='__main__':main()

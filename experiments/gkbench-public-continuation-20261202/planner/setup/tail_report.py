"""Pair learned/old policies acting after the identical forced action, options, and independent worlds."""
import csv
import json
import math
import numpy as np
from setup_cases import HERE,read,case_key

def main():
    protocol=read(HERE/'protocol.json'); tab=[]; fams=[]
    for c in protocol['cases']:
        key=case_key(c).replace('/','-')+'.json'
        old,new=[read(HERE/folder/key) for folder in ('rows','rows-new')]
        assert old['case']==new['case'] and old['scope_sha256']==new['scope_sha256'] and old['ranked']==new['ranked']
        assert old['rules']==new['rules'] and old['proposal_stats']==new['proposal_stats']
        rows=[]
        for a,b in zip(old['worlds'],new['worlds']):
            assert a['index']==b['index']
            z={}
            for suffix in ('plain','plan'):
                for first in ('prep','cash'):
                    k=first+'_'+suffix
                    assert a[k]['immediate']==b[k]['immediate']
                    z[k]=math.log(b[k]['terminal']/a[k]['terminal'])
                z['interaction_'+suffix]=z['prep_'+suffix]-z['cash_'+suffix]
            tab.append(dict(question=c['id'],index=c['i'],world=a['index'],**z));rows.append(z)
        fams.append(rows)
    cols=list(rows[0]);n=len(fams)
    rng=np.random.default_rng(41202);idx=rng.integers(n,size=(20000,n,1));d=rng.integers(8,size=(20000,n,8))
    result={};texts={'prep_plain':'准备后纯公共续行','cash_plain':'直接打分后纯公共续行','interaction_plain':'纯公共续行的准备特有增益','prep_plan':'准备后执行相同条件计划','cash_plan':'直接打分后执行相同条件计划','interaction_plan':'带计划的准备特有增益'}
    lines=['# 学得的后备策略能否兑现准备 / Learned continuation after setup','',
           '使用先前固定的五个局面、40 个牌序和全部四组动作方案。只替换未被计划覆盖的公共策略，从旧 UINet 换成训练外新策略。配对比较使用相同牌序，每个局面等权。这是看到原版准备实验后的二次分析。','',
           '| 新后备相对旧后备 | 几何比分变化 | 双层 95% 区间 | 正／零／负 |','|---|---:|---:|---:|']
    pct=lambda x:100*np.expm1(x)
    for k in ('prep_plain','cash_plain','interaction_plain','prep_plan','cash_plan','interaction_plan'):
        arr=np.asarray([[r[k] for r in f] for f in fams]);samples=np.take_along_axis(np.take_along_axis(arr[None],idx,axis=1),d,axis=2)
        value=pct(arr.mean());l,h=pct(np.quantile(samples.mean(axis=(1,2)),[.025,.975]))
        w,t,loss=[int(x) for x in ((arr>0).sum(),(arr==0).sum(),(arr<0).sum())]
        result[k]=dict(geo=value,nested95=[l,h],wtl=[w,t,loss]);lines.append(f'| {texts[k]} | {value:+.2f}% | {l:+.2f}% 至 {h:+.2f}% | {w}/{t}/{loss} |')
    lines+=['','准备特有增益取相同牌序的配对对数差，即新策略给准备首步带来的对数收益减去它给打分首步带来的对数收益。因家族仅五个，区间作描述性用途。','',
            '## English','', 'The learned policy replaces only the public fallback in the original four cells. Identical initial conditions, scoring worlds, and GNRPA-derived controls let the comparison isolate the new fallback’s terminal performance after an identical setup or direct-payoff action.','',
            '[预先界定的二次比较](tail-protocol.md) · [逐牌序](tail-scores.csv) · [统计](tail-summary.json)']
    with (HERE/'tail-scores.csv').open('w',newline='') as fp:
        w=csv.DictWriter(fp,fieldnames=list(tab[0]));w.writeheader();w.writerows(tab)
    (HERE/'tail-summary.json').write_text(json.dumps(dict(n=len(tab),metrics=result),indent=2)+'\n')
    (HERE/'LEARNED-TAIL.md').write_text('\n'.join(lines)+'\n')
    print(result)
if __name__=='__main__':main()

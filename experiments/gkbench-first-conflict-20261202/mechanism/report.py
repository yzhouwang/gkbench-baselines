"""Verify the paired fixed-work screens and summarize at the family and root levels."""
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
def read(p):return json.loads(p.read_bytes())
def average(xs):return sum(xs)/len(xs) if xs else None
def counts(group):
    tosum=('conflicts','flips','strict_flips','roots_changed','gate_changes','shadow_agreement','same_bank_sampling','any_internal_flip',
           'state_with_conflict','root_values_compared','root_value_increased','root_value_decreased','base_calls','new_calls',
           'base_expansions','new_expansions','base_cpu','new_cpu','base_wall','new_wall','base_archive_reproduced')
    z={k:sum(r[k] for r in group) for k in tosum}
    z.update(states=len(group),families=len({r['family'] for r in group}),expanded_fraction=z['new_expansions']/z['base_expansions']-1,
             cpu_fraction=z['new_cpu']/z['base_cpu']-1,wall_fraction=z['new_wall']/z['base_wall']-1)
    return z

def main():
    sample=read(HERE/'sample.json'); rowset=[]
    state_meta={(e['id'],e['slot'],e['step']):e for e in sample['states']}
    for g in sample['deals']:
        archived=read(ROOT/g['path'])
        for x in read(HERE/'rows'/g['id']/f"{g['slot']}.json"):
            baseline=x['a'];new=x['b'];a=baseline['meta'];b=new['meta']
            key=(x['id'],x['slot'],x['step']);sm=state_meta[key]
            prior=archived['moves'][x['step']]
            reproduced=baseline['action']==prior['action'] and a['root_values']==prior['metrics']['root_values']
            assert reproduced==x['archive_exact']
            if not x['archive_cutoff'] and not reproduced:raise ValueError(('archive mismatch',key))
            same=(a['blocks'],a['sampled_worlds'],a['final_credit'])==(b['blocks'],b['sampled_worlds'],b['final_credit'])
            assert bool(b['shadow_comparable'])==same and not a['cutoff'] and not b['cutoff']
            arv={tuple(c):v for c,v in a['root_values']};brv={tuple(c):v for c,v in b['root_values']}
            if arv.keys()!=brv.keys():raise ValueError(('unexpected menu change',key))
            if same:
                assert b['shadow_root_values']==a['root_values'] and b['shadow_action']==baseline['action']
                assert a['first_conflicts']==b['first_conflicts']==b['completed_first_comparisons']
                # Different downstream routes in otherwise tied branch returns are permitted.
                for act in arv:
                    if brv[act]<arv[act]:raise ValueError(('matched-batch arithmetic decreased',key))
            changed=baseline['action']!=new['action']
            rowset.append(dict(**sm,base_action=json.dumps(baseline['action']),new_action=json.dumps(new['action']),
                base_archive_reproduced=int(reproduced),state_with_conflict=int(b['first_conflicts']>0),
                conflicts=b['completed_first_comparisons'],flips=b['first_flips'],strict_flips=b.get('first_strict_flips',0),
                any_internal_flip=int(b['first_flips']>0),roots_changed=int(changed),gate_changes=int(not same),
                same_bank_sampling=int(same),shadow_agreement=int(same and b['shadow_action']==baseline['action']),
                root_values_compared=len(arv) if same else 0,root_value_increased=sum(brv[k]>v for k,v in arv.items()) if same else 0,
                root_value_decreased=sum(brv[k]<v for k,v in arv.items()) if same else 0,
                base_calls=a['native_searches'],new_calls=b['native_searches'],base_expansions=a['native_expansions'],
                new_expansions=b['native_expansions'],base_cpu=baseline['cpu'],new_cpu=new['cpu'],
                base_wall=baseline['wall'],new_wall=new['wall']))
    assert len(rowset)==len(state_meta)==len({(r['id'],r['slot'],r['step']) for r in rowset})
    with (HERE/'states.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rowset[0]));w.writeheader();w.writerows(rowset)
    z=counts(rowset); strata={s:counts([r for r in rowset if r['specialty']==s]) for s in {r['specialty'] for r in rowset}}
    # Cluster bootstrap over families, retaining all sampled decisions of each family, stratified by specialty.
    rng=np.random.default_rng(201062);boot=Counter()
    for s in sorted(strata):
        by=defaultdict(list)
        for r in rowset:
            if r['specialty']==s:by[r['family']].append(r)
        fs=sorted(by);idx=rng.integers(len(fs),size=(20000,len(fs)))
        for metric in ['roots_changed','states','base_expansions','new_expansions']:
            numbers=[sum(x[metric] for x in by[f]) if metric!='states' else len(by[f]) for f in fs]
            boot[metric]=boot[metric]+np.array(numbers)[idx].sum(axis=1)
    z['root_change_family_ci95']=np.quantile(boot['roots_changed']/boot['states'],[.025,.975]).tolist()
    z['expansion_change_family_ci95']=np.quantile(boot['new_expansions']/boot['base_expansions']-1,[.025,.975]).tolist()
    (HERE/'summary.json').write_text(json.dumps(dict(overall=z,by_specialty=strata),indent=2)+'\n')
    txt=f"""# 同画面回传对照 / Paired backup audit

在 36 个历史卡组家族的 72 局原版轨迹中，每局的前、中、后三段各预抽一个非强制决策。两种策略得到同一序列化的公开重采样状态、入场银行余额、根菜单、神经网络及模拟种子。每个原生搜索固定 10,000 转移预算，关闭墙钟截止以便完整比较。两臂在每个进程交替先后顺序，在线对局另行限时和独立回放。

- 复现历史原版动作及其所有根动作分数 **{z['base_archive_reproduced']}/{z['states']}**。{z['state_with_conflict']} 个画面含至少一个受改动影响的内部冲突。
- 共完成 **{z['conflicts']:,}** 个首冲突比较，**{z['flips']:,}** 次改变内部选择，其中 **{z['strict_flips']:,}** 次协调后总分严格增加。其余是协调后平分时的确定性择优。一个画面可包含多组历史、根动作和独立批次。
- **{z['any_internal_flip']}/{z['states']}** 个画面出现内部改选，最终出牌改变 **{z['roots_changed']}/{z['states']}**。按专精分层、家族重抽的描述性 95% 区间为 {z['root_change_family_ci95'][0]:.1%} 至 {z['root_change_family_ci95'][1]:.1%}。
- 低熵早停条件改变采样量 {z['gate_changes']} 次。其余 {z['same_bank_sampling']} 个画面的旧顺序分数向量总和与独立对照逐根相符，{z['root_value_increased']} / {z['root_values_compared']} 个可比较根的算术总分提高。
- 原生扩展数 **{z['base_expansions']:,} → {z['new_expansions']:,}**（{z['expanded_fraction']:+.2%}），原生调用 **{z['base_calls']:,} → {z['new_calls']:,}**。本轮并行环境中的固定画面配对 CPU 用时变化 {z['cpu_fraction']:+.2%}，墙钟变化 {z['wall_fraction']:+.2%}。

The score changes above are obtained on the search scenarios themselves. Full-game scores and fresh conditional continuations are separate experiments. The internal node counts include all evaluated root candidates and shared-history branches, with multiple observations per family.

[按专精汇总](summary.json) · [逐画面数据](states.csv) · [预封存样本](sample.json)
"""
    (HERE/'RESULTS.md').write_text(txt)
    print(json.dumps(z))
if __name__=='__main__':main()

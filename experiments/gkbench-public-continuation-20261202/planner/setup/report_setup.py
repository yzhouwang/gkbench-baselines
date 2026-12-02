"""Estimate the effect of a two-step continuation for preparation versus an alternative play."""
from collections import Counter
import csv
import json
import math
from statistics import mean
import numpy as np
from setup_cases import HERE, read, case_key

def signed(g):
    return 100*math.expm1(mean(g))

def f(v):
    return f'{v:+.2f}%'

def ratio_cells(r):
    p,s,c,t=[r[key]['terminal'] for key in ('prep_plain','prep_plan','cash_plain','cash_plan')]
    assert min(p,s,c,t)>0
    return dict(prep_suffix=math.log(s/p),cash_suffix=math.log(t/c),interaction=math.log(s/p)-math.log(t/c),
                direct_plain=math.log(p/c),direct_both=math.log(s/t))

def short(a,names):
    item=a['item']
    if a['kind']=='end':return '结束回合'
    if a['kind']=='drink':return f'饮料 {item}'
    return names.get((item['id'],int(item.get('u',0))),item['id'])

def main():
    protocol=read(HERE/'protocol.json')
    table='/private/tmp/gkbench-p3-rules67/GakumasCLI/ro/master/tables/ProduceCard.jsonl'
    names={(r['id'],int(r.get('upgradeCount',0))):r['name'] for l in open(table) if (r:=json.loads(l).get('decoded')) is not None}
    cases=[];deals=[];examples=[];counter=Counter()
    for case in protocol['cases']:
        key=case_key(case);doc=read(HERE/'rows'/(key.replace('/','-')+'.json'))
        ls=doc['worlds']; assert len(ls)==8
        vals=[ratio_cells(r) for r in ls]; case_effect={k:signed([x[k] for x in vals]) for k in vals[0]}
        case_stats=Counter()
        prep_win=0;setup_actions=set();draw_actions=[];rescue_plain=[];paydiff=[]
        for r,z in zip(ls,vals):
            p,s,c,t=[r[k]['terminal'] for k in ('prep_plain','prep_plan','cash_plain','cash_plan')]
            steps=r['prep_plan']['followups']
            case_stats.update(r['prep_plan']['stats'])
            case_stats['less_immediate']+=r['prep_plain']['immediate']<r['cash_plain']['immediate']
            case_stats['same_immediate']+=r['prep_plain']['immediate']==r['cash_plain']['immediate']
            case_stats['greater_immediate']+=r['prep_plain']['immediate']>r['cash_plain']['immediate']
            case_stats['prep_alone_better']+=s>p
            case_stats['prep_alone_ties']+=s==p
            case_stats['prep_alone_worse']+=s<p
            case_stats['beats_cash_plain_after_only']+=p<=c and s>c
            case_stats['beats_cash_both_after_only']+=p<=c and s>t
            case_stats['prep_both_wins']+=s>t;case_stats['prep_both_losses']+=s<t
            case_stats['prep_plain_wins']+=p>c;case_stats['prep_plain_losses']+=p<c
            for j,st in enumerate(steps):
                if st['matched'] and st['newly_seen']:
                    case_stats['matched_changed_action_after_draw']+=int(st['different'])
                    if st['different']:
                        draw_actions.append(dict(j=j,deck=r['index'],observed=st['observed'],move=short(st['action'],names),
                                                 fallback=short(st['fallback'],names),prep_plan=s,prep_plain=p,cash_plan=t,
                                                 held=st['unseen_source_hand']))
            if steps and steps[0]['newly_seen'] and steps[0]['matched']:
                setup_actions.add(short(steps[0]['action'],names))
            deals.append(dict(id=case['id'],i=case['i'],deck=r['index'],prep_plain=p,prep_plan=s,cash_plain=c,cash_plan=t,
                              prep_immediate=r['prep_plain']['immediate'],cash_immediate=r['cash_plain']['immediate'],**z))
        case_stats['different_matched_actions_for_new_first_draw']=len(setup_actions)
        counter.update(case_stats)
        extra=dict(key=key,specialty=case['specialty'],prep=short(dict(kind='play',item=case['prep_card']),names),
                   cash=short(dict(kind='play',item=case['cash_card']),names),n=len(ls),effects=case_effect,counts=dict(case_stats),
                   first_responses=sorted(setup_actions),differing_responses=draw_actions,cpu=doc['cpu'],wall=doc['wall'])
        cases.append(extra)
    with (HERE/'scores.csv').open('w',newline='') as fp:
        writer=csv.DictWriter(fp,fieldnames=list(deals[0]));writer.writeheader();writer.writerows(deals)
    columns=list(ratio_cells(ls[0]))
    n=len(cases); metrics={};rng=np.random.default_rng(402112)
    pick=rng.integers(n,size=(20000,n,1));draws=rng.integers(8,size=(20000,n,8))
    for col in columns:
        raw=np.asarray([d[col] for d in deals]).reshape(n,8)
        boot=np.take_along_axis(np.take_along_axis(raw[None],pick,axis=1),draws,axis=2)
        metrics[col]=dict(log=float(raw.mean()),ratio=100*math.expm1(raw.mean()),two_level95=(100*np.expm1(np.quantile(boot.mean(axis=(1,2)),[.025,.975]))).tolist())
    summary=dict(cases=cases,nworlds=len(deals),overall=metrics,counts=dict(counter),cpu=sum(c['cpu'] for c in cases))
    (HERE/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    txt=['# 准备与兑现的四组配对实验 / Setup and payoff interaction','',
         '在 HIF 的十二个外部题族各取一条原版轨迹，用公开卡面效果选择两张同时能打出的牌。准备牌必须有更强的资源积累效果，另一张牌的印刷直接得分和兑现效果都必须更高。384 个非强制局面中 150 个符合，分布在 9 个题族、5 种专精。干劲类两条轨迹均没有满足这项严格条件的牌对。各专精按预设哈希选一个局面，共五个，选择时未读取后续分数。','',
         '每个局面固定两个首步，每个首步各比较两种后续。一种全程由 UINet 按公开画面出牌，另一种让 GNRPA 提名的两个公开条件动作先执行，未命中、计划用完以后交回同一 UINet。四种完整策略在相同的八个新牌序上独立走到终局。候选规则只来自另外三副提案牌序。此处固定首步以检验续行，整局在线挑选能力另行测量。','',
         '| 局面 | 准备牌 / 直接牌 | 给准备牌加计划 | 给直接牌加计划 | 准备 × 续行交互 | 两边都有计划时准备对直接 |','|---|---|---:|---:|---:|---:|']
    for x in cases:
        v=x['effects']
        txt.append(f"| {x['key']} | {x['prep']} / {x['cash']} | {f(v['prep_suffix'])} | {f(v['cash_suffix'])} | {f(v['interaction'])} | {f(v['direct_both'])} |")
    txt += ['','交互是同一牌序中“计划给准备牌带来的对数收益”减去“计划给直接牌带来的对数收益”。报告先对这五个局面等权平均，再还原成百分比；正交互也可能来自直接牌计划退步。','',
            '| 终局比较 | 几何变化 | 探索性双层 95% 区间 |','|---|---:|---:|']
    for k,label in [('prep_suffix','准备首步，条件计划比纯 UINet'),('cash_suffix','直接首步，条件计划比纯 UINet'),
                    ('interaction','准备动作特有的计划增益'),('direct_plain','纯 UINet 续行，准备比直接'),('direct_both','都用条件计划，准备比直接')]:
        m=metrics[k];lo,hi=m['two_level95']
        txt.append(f"| {label} | {f(m['ratio'])} | {f(lo)} 至 {f(hi)} |")
    txt += ['',f"40 对中，准备牌实际立即加分低于直接牌 {counter['less_immediate']} 次、相同 {counter['same_immediate']} 次、高于 {counter['greater_immediate']} 次。只看准备后的续行，计划比 UINet 取得 {counter['prep_alone_better']} 胜、{counter['prep_alone_ties']} 平、{counter['prep_alone_worse']} 负。以直接牌＋纯 UINet 为固定参照，原本准备不占优、改用计划后胜出的有 {counter['beats_cash_plain_after_only']} 副。两边都加计划后，准备超过直接的共 {counter['prep_both_wins']} 副。",
            '',f"准备分支在可尝试的 {counter['option_opportunities']} 次公开后续决策中匹配 {counter['option_hits']} 次。可见手牌出现新增卡牌规格或数量后匹配 {counter['post_draw_hits']} 次，其中 {counter['matched_changed_action_after_draw']} 次与同画面 UINet 动作不同。完整手牌曾未在提案中出现的匹配共 {counter['unseen_hand_hits']} 次。匹配计数只描述执行，终局效果见上表。"]
    responsive=[c for c in cases if len(c['first_responses'])>=2]
    if responsive:
        first=responsive[0]
        txt+=['',f"在 {len(responsive)}/{len(cases)} 个局面中，同一准备首步后的第一次新增手牌让冻结规则实际打出至少两种不同动作。例如 {first['key']} 对新手牌分别打出过 {'、'.join(first['first_responses'])}。"]
    for c in cases:
        if not c['differing_responses']:continue
        st=c['differing_responses'][0]
        txt += ['',f"公开后续实例取自 {c['key']} 的新牌序 {st['deck']}。准备动作是 {c['prep']}。出现新牌后，条件规则打出 {st['move']}，该画面 UINet 会选 {st['fallback']}。该局准备后用计划得 {st['prep_plan']:,} 分，准备后全用 UINet 得 {st['prep_plain']:,} 分，先打直接牌再用计划得 {st['cash_plan']:,} 分。"]
        break
    txt+=['',f"单进程共用 {summary['cpu']:.1f} CPU 秒。题族与各自八个牌序同时重抽，20,000 次，区间只描述这五个有资格的局面。选择指标根据打印卡面，部分高印刷得分牌在实际状态里也可能得零分。后续完整生成、验证均未使用学得的新优势头，以避免混淆效果。", '', '[预设样本与门槛](protocol.json) · [四种结果逐牌序](scores.csv) · [动作与分支细节](summary.json)','',
          '## English','', 'On five eligible public screens spanning five HIF specialties, we compared a forced setup card to a direct-payoff card, each with a frozen UINet continuation or a two-response GNRPA public option. All four controllers used the same eight fresh draws per screen. The setup-specific plan effect is the paired difference of the two log-return improvements.']
    (HERE/'RESULTS.md').write_text('\n'.join(txt)+'\n')
    print(json.dumps(metrics),'CPU',summary['cpu'])

if __name__=='__main__':main()

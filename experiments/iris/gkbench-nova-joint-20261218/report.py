"""Render the final offline report, tables and interactive natural-deal explorer."""
import csv
import json
from collections import Counter,defaultdict
from analysis import D,read,csvfile,archive

def csvread(name):
    with (D/name).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))

def pct(x):
    if x==0: return '0.00%'
    if abs(x)<.005: return f'{x:+.4f}%'
    return f'{x:+.2f}%'

def band(ci):
    return f'[{pct(ci[0])}, {pct(ci[1])}]'

def wtl(t):
    return ' / '.join(str(t[k]) for k in ('wins','ties','losses'))

def analyze_cases(rows,hands):
    observations=defaultdict(list)
    events={(e['index'],e['step']):e for e in csvread('decisions.csv')}
    assert len(events)==len(hands)
    for r in hands:
        ev=events[r['index'],r['step']]
        assert ev['turn']==r['turn'] and ev['changed']==r['change'] and ev['status']==r['status']
        r['tl']=ev['tl']
        observations[r['index']].append(r)
    for x in rows:
        obs=observations[x['index']]
        x['detail']=[dict(step=int(e['step']),tl=int(e['tl']),turn=int(e['turn']),stock=e['stock'],choice=e['joint'],
                            status=e['status'],response=e['response'],hand=e['hand'],added=e['new'],newturn=int(e['turn_change']),
                            plan=e['plan'],old=e['old'],change=int(e['change'])) for e in obs]
        assert sum(e['change'] for e in x['detail'])==int(x['changed'])
        assert sum(e['response'].startswith('post/') and e['status']=='carry' and e['change'] for e in x['detail'])==int(x['post_change'])
    return rows

def build(d,audit,rows,hands):
    assert audit['replayed']==704 and audit['policy_events']==len(hands)
    t=d['total']; a=t['iris']; b=t['joint']; qs=d['by_question'];ci=d['ci']
    tm=d['timing']; n=Counter(d['counts']); cases=d['interventions']
    ss=d['sensitivity']; dv=Counter(d['divergence'])
    assert audit['post_changes']==n['post_change']
    lines=[]
    p=lines.append
    p('# Iris 与首步、条件续行联合搜索的配对实测')
    p('2026-12-18 · HIF 核心 Anomaly 全力 · 工作站 RTX 5090 · 规则 v67 · 离线练习，未提交')
    p(f"联合搜索的原始终分几何平均变化 **{pct(t['gain'])}**，95% 配对区间 **{band(ci['gain'])}**。每局平均分相差 {b['avg']-a['avg']:+,.0f} 分，每局进程 CPU 相差 {b['cpu']-a['cpu']:+.2f} 秒（{pct(t['cpu_gain'])}）。")
    if ci['gain'][0]<0<ci['gain'][1] and ci['cpu'][0]>0:
        p('**建议保留原版 Iris。** 整套联合搜索增加了 CPU 开销，几何分区间仍包含下降和提升两种可能。下一次对照可以固定联合搜索选出的首步，比较立即恢复 Iris 与继续执行条件计划。')
    p('[逐局浏览与筛选](Nova-Joint.html) · [每题汇总](questions.csv) · [逐局分数](deals.csv) · [联合搜索决策](decisions.csv) · [手牌复播](hands.csv) · [预先冻结的方案](PLAN.zh.md)')
    p('## 总成绩')
    p('| 版本 | 几何分 | 平均分 | CPU 秒/局 | 实耗秒/局 | 每步 P95 | 最长一步 | 超 10 秒 |\n|---|---:|---:|---:|---:|---:|---:|---:|')
    for k,v in (('iris','原版 Iris'),('joint','联合搜索')):
        r=t[k];z=tm[k]
        p(f"| {v} | {r['geo']:,.0f} | {r['avg']:,.0f} | {r['cpu']:.3f} | {r['wall']:.3f} | {z['p95']/1000:.3f} s | {z['longest']/1000:.3f} s | {z['over10']} / {z['steps']:,} |")
    p(f"联合搜索胜 / 平 / 负为 **{wtl(t)}**。两版在 {dv['same']} 局的整条行动序列完全相同。联合搜索至少掉 20% 的有 {t['loss20']} 局，至少涨 20% 的有 {t['win20']} 局。平均分变化 {pct(t['avg_gain'])}，分差 95% 区间 [{ci['points'][0]:+,.0f}, {ci['points'][1]:+,.0f}]。CPU 变化 95% 区间 {band(ci['cpu'])}。")
    p('## 逐题结果')
    p('| 题号 | Iris 几何分 | 联合几何分 | 几何变化 | Iris 平均分 | 联合平均分 | Iris CPU | 联合 CPU | 胜 / 平 / 负 |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    tab=[]
    for q,x in sorted(qs.items(),key=lambda a:-a[1]['gain']):
        r=x['iris'];s=x['joint']
        p(f"| {q} | {r['geo']:,.0f} | {s['geo']:,.0f} | {pct(x['gain'])} | {r['avg']:,.0f} | {s['avg']:,.0f} | {r['cpu']:.2f} | {s['cpu']:.2f} | {wtl(x)} |")
        tab.append(dict(question=q,n=x['n'],geo_gain_pct=x['gain'],lo_pct=d['qci'][q][0],hi_pct=d['qci'][q][1],
                        **{k+'_'+z:x[k][z] for k in ('iris','joint') for z in ('geo','avg','cpu','wall','over')},
                        **{z:x[z] for z in ('wins','ties','losses','same','post_games')}))
    csvfile('questions.csv',tab)
    leave=ss['omit_one']
    p(f"11 题中有 {sum(x['gain']>0 for x in qs.values())} 题几何分提高。逐一去掉任意一题后，剩下十题的总几何变化范围为 {pct(min(leave.values()))} 至 {pct(max(leave.values()))}。每题仅 32 对，分题结果仅作诊断。")
    p('## 计划如何影响实际出牌')
    p(f"剩 6、5、4 回合的首个可选动作共启动 {n['searches']:,} 次搜索。候选配对筛选后有 {n['check']} 次进入独立的 8 世界复核，{n['accept']} 次被接受，{n['plans']} 次接受带后续计划的方案。其中 {n['same_root']} 次首步和当时的 Iris 选择一致。每局联合模块额外占用平均 {n['extra']/352:.2f} 秒墙钟。")
    p(f"在同首步有无计划均进入菜单的 {n['comparable']} 次入选计划中，有 {n['tied']} 次两者在构造样本上的增量均值和标准误完全相同。固定的平手顺序允许某些计划先于同首步的无计划选项入选。复核只将胜者和原版对比，无法把改选首步的收益与多步计划的收益完全分开。")
    p(f"共有 {n['recontest']} 次带着未完成的旧计划进入新一轮竞争，其中 {n['retained']} 次明确重新选中了旧计划。搜索当步实际改变动作 {n['root_change']} 次。无需重搜、在后续步骤沿用旧计划并改变动作 {n['carry_change']} 次，涉及 {cases['carry_change']} 局。此处比较的是同一公开局面上原版会做的选择。")
    p(f"沿用旧计划产生的 {n['carry_change']} 次改选中，{n['pre_change']} 次在新手牌或新回合出现之前，{n['post_change']} 次在出现之后，后者涉及 {cases['post_change']} 局。独立回放确认，其中 {audit['visible_additions']} 次当步手牌新增了可见牌，{audit['same_turn_additions']} 次属于同回合新增。手牌按卡号和强化等级计数，先扣除上步打出的牌。跨回合或新增牌都会打开应变阶段，之后第二个决策仍可按应变策略行动。")
    p('### 两版首次分歧')
    p('| 首次分歧位置 | 配对局数 | 胜 / 平 / 负 | 组内几何变化 |\n|---|---:|---:|---:|')
    for v,title in [('same','全程一致'),('search','搜索当步'),('carry','沿用续行计划'),('other','其余分歧')]:
        z=ss['grouped_first'][v]
        if z['n']:
            p(f"| {title} | {z['n']} | {wtl(z)} | {pct(z['gain'])} |")
    p('此表按实打之后观察到的分歧分组。之后仍有重规划和其他干预，组内分差仅定位问题。要检验单独的续行收益，需要固定同一首步、强制去掉后续计划再独立配对。')
    earlier=[r for r in rows if r['divergence']=='other']
    if earlier:
        p('### 未能对应到联合模块的首次分歧')
        p('下列对局全部保留在总成绩中。步数从 1 开始，评估次数指两版在首次分歧画面的原始搜索记录。')
        for row in earlier:
            k=int(row['index'])
            step=int(row['div_step'])-1
            runs=[archive()[k,arm] for arm in ('iris','joint')]
            ev=[next((e for e in r['events'] if e['i']==step),{}) for r in runs]
            p(f"- #{k}，{row['question']}，第 {step+1} 步。原版与联合版分别用时 {runs[0]['step_ms'][step]/1000:.3f} / {runs[1]['step_ms'][step]/1000:.3f} 秒，评估 {ev[0].get('evals','—')} / {ev[1].get('evals','—')} 次，内部截停标记 {ev[0].get('cut') or '无'} / {ev[1].get('cut') or '无'}。终分变化 {pct(float(row['gain_pct']))}。")
        p('')
    p('## 计时、复现与限制')
    p(f"原版和联合搜索分别发生 {tm['iris']['early_cut']} / {tm['joint']['early_cut']} 次原有早中盘内部时钟截停，{tm['iris']['late_cut']} / {tm['joint']['late_cut']} 次末段内部截停。联合模块触及 8.6 秒保护 {n['deadline']} 次，缺首批 {n['missing']} 次，无效模拟 {n['invalid']} 次。内部截停仍会给出合法动作，单独统计实际超过 10 秒的决策。")
    for k,label in [('no_other','保留全程同招或首次分歧能直接对应到联合模块的对局'),('no_soft','排除任一方发生软截停的对局'),('first_iris','先跑原版'),('first_joint','先跑联合搜索')]:
        x=ss[k]
        if x['n']:
            interval='，95% 区间 '+band(x['ci']) if 'ci' in x else ''
            p(f"- {label}共 {x['n']} 对，几何变化 {pct(x['gain'])}{interval}。")
    p('')
    p('排除对局的检验仅用于评估计时影响。重抽时保留筛选后各题的实际对局数和权重。')
    p('')
    p(f"本轮 11 题（10 题族）每题 32 个新自然练习牌序。两版同一题同一牌序同一 CPU 核依次运行，每题各 16 次先跑。16 个单线程进程共享一张 5090，实际对局并行历时 {d['elapsed_s']/60:.1f} 分钟。每局 CPU 是本地整局进程时间，实耗为墙钟，均含裁判和推理，预热、事后复播与网络传输不计。CPU 时间不包含 GPU 的独立计算成本。")
    p('几何分为正终分的几何平均，未除以官网上限。变化为同一牌序的联合搜索终分与 Iris 终分之比取几何平均后减一。每道固定题内按对重抽 32 局，20,000 次取 2.5% 与 97.5% 分位点。区间反映这 11 题换牌序的波动，不涉及新题族或官网保密牌序。')
    p('联合搜索构造和复核阶段用神经网络快速续打，实际比赛会重新调用完整 Iris，保留最后三回合的 wl2。验证的是整套在线方法，模拟器中的增益可能在实打中消失。')
    p('704 局在工作站逐局回放，并在 Mac 上用相同的 11 份题目重新复播核对终分和公开手牌。分析可运行 python analysis.py，手牌复播需要本地 v67 运行环境，报告由 python report.py 生成。原始实验的文件摘要见 sealed.sha256，题目摘要见 question_hashes.json。')
    (D/'RESULTS.zh.md').write_text(''.join(line+('\n' if line.startswith(('|','- ')) else '\n\n') for line in lines).replace('|\n联合','|\n\n联合').replace('|\n11','|\n\n11').replace('|\n此表','|\n\n此表').replace('。\n本轮','。\n\n本轮').rstrip()+'\n')
    payload=json.dumps({'rows':analyze_cases(rows,hands),'t':t,'ci':ci,'q':qs},ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
    (D/'Nova-Joint.html').write_text((D/'explorer.template.html').read_text().replace('/*RESULTS*/',payload))

if __name__=='__main__':
    build(read('results.json'),read('replay.json'),csvread('deals.csv'),csvread('hands.csv'))

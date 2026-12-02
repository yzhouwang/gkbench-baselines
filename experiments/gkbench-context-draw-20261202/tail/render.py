from collections import Counter
from pathlib import Path
from statistics import mean
import csv
import json
import numpy as np
from common import *

def fmt(x):return f"{x:+,.0f}"
def percent(x):return f"{x:+.2f}%"
def bound(xs,func):return " 至 ".join(func(x) for x in xs)
def read_scores():
    rows=list(csv.DictReader((HERE/'scores.csv').open()))
    for r in rows:
        for k in r:
            if k.endswith(('_difference','_differences','_a','_b','_cpu','_ratio')):
                r[k]=float(r[k])
    return rows
def build_extension(summary,cases):
    rows=read_scores()
    by_q={c['id']: [r for r in rows if r['id']==c['id']] for c in cases}
    arr=np.array([[r['controller_log_ratio'] for r in by_q[c['id']]] for c in cases])
    rng=np.random.default_rng(1807033);n=20000
    clusters=rng.integers(len(cases),size=(n,len(cases),1))
    deals=rng.integers(arr.shape[1],size=(n,len(cases),arr.shape[1]))
    logs=arr[clusters,deals].mean(axis=(1,2))
    score=dict(pct=100*float(np.expm1(arr.mean())),ci=list(100*np.expm1(np.quantile(logs,[.025,.975]))))
    def agreement(x,y):
        return 'both_tied' if x==y==0 else 'one_tied' if x*y==0 else 'same' if x*y>0 else 'reversed'
    match=Counter(agreement(r['uinet_difference'],r['fan_difference']) for r in rows)
    plans={'PLAN1':'Sense','PLAN2':'Logic','PLAN3':'Anomaly'}
    names={(r['id'],r.get('upgradeCount',0)):r['name'] for l in Path('/private/tmp/gkbench-p3-rules67/GakumasCLI/ro/master/tables/ProduceCard.jsonl').open() if (r:=json.loads(l).get('decoded'))}
    preds={r['id']:r for r in read(HERE/'frozen-predictions.json')['rows']}
    screen_agreement=Counter()
    stable=Counter()
    scores={t:{v:Counter() for v in ('v1','v2')} for t in ('uinet','fan')}
    estimates=[]
    for c in cases:
        e=summary['screens'][c['id']];p=preds[c['id']]
        vals={k:e[k+'_difference']['mean'] for k in ('uinet','fan')}
        pattern=agreement(vals['uinet'],vals['fan'])
        screen_agreement[pattern]+=1
        if all(e[t+'_difference']['ci'][0]*e[t+'_difference']['ci'][1]>0 for t in ('uinet','fan')):
            stable[pattern]+=1
        for method in vals:
            for name in ('v1','v2'):
                scores[method][name][agreement(vals[method],p[name])]+=1
        vals.update(id=c['id'],plan=plans[c['plan']],collection=c['collection'],v1=p['v1'],v2=p['v2'],scale=p['scale'],
                    cards=[names[(c[t]['id'],c[t]['u'])] for t in ('a_card','b_card')],gain=e['controller_geomean_gain_pct']['point'])
        estimates.append(vals)
    magnitudes={k:float(np.median([abs(v[k])/v['scale'] for v in estimates])) for k in ('uinet','fan','v1','v2')}
    RMSE={method:{name:float(np.sqrt(np.mean([((r[name]-r[method])/r['scale'])**2 for r in estimates]))) for name in ('v1','v2')} for method in ('uinet','fan')}
    for method in RMSE:RMSE[method]['zero']=float(np.sqrt(np.mean([(r[method]/r['scale'])**2 for r in estimates])))
    ans=dict(controller_score=score,rows=estimates,by_screen=screen_agreement,both_intervals_exclude_zero=stable,by_suffix=match,
             predicted_direction=scores,median_abs_contrast_fraction_of_scale=magnitudes,
             RMSE_of_screen_mean_contrast_fraction_of_scale=RMSE)
    write(HERE/'transfer.json',ans)
    lines=['# 抽牌估值会怎样随后续打法改变','',
        f"8 个题族、8 个独立新局面、64 副配对后缀。FanBudget 接手时的终分相对直接运行 UINet 为 **{percent(score['pct'])}**，题族等权的两层配对 95% 区间 **{bound(score['ci'],percent)}**。各抽牌后缀两种干预分支各占一半。这里比较的是固定局面之后的续行能力，每种算法按自身实际耗时运行。",'',
        '| 局面 / 类型 | A 先抽到 | B 先抽到 | UINet 实测 A−B | FanBudget 实测 A−B | V1 预测 | V2 预测 | FanBudget 续行终分相对变化 |',
        '|---|---|---|---:|---:|---:|---:|---:|']
    for r in estimates:
        lines.append(f"| {r['id']} / {r['plan']} | {r['cards'][0]} | {r['cards'][1]} | {fmt(r['uinet'])} | {fmt(r['fan'])} | {fmt(r['v1'])} | {fmt(r['v2'])} | {percent(r['gain'])} |")
    lines += ['',f"按每屏八副牌序的平均分差判断，两个续行的抽牌方向在 {screen_agreement['same']} 屏相同、{screen_agreement['reversed']} 屏相反、{screen_agreement['one_tied']+screen_agreement['both_tied']} 屏至少一方为零。64 个配对后缀各自判断时，{match['same']} 个严格同号、{match['reversed']} 个严格反号、{match['one_tied']} 个只有一方平局、{match['both_tied']} 个双平。共有 {sum(stable.values())} 个局面在两个续行下各自的 95% 配对区间均排除零，其中 {stable['reversed']} 个反向。",'',
         '模型只读取强制动作前的公开画面和两张卡的公开身份。V1 和 V2 价格均使用当时的公开分数尺度，模型预测及两个模型哈希在完整对局终分产生前写入。下表的均方根误差先把每屏 A−B 均值和模型预测除以该屏公开尺度，再按八个题族等权计算。每屏八副牌序，经验均值本身有抽样误差。','',
         '| 真实续行 | V1 正确 / 反向 / 涉及平局 | V2 正确 / 反向 / 涉及平局 | 零预测 RMSE | V1 RMSE | V2 RMSE |','|---|---:|---:|---:|---:|---:|']
    for method in ('uinet','fan'):
        def desc(name):
            cut=scores[method][name];return f"{cut['same']} / {cut['reversed']} / {cut['one_tied']+cut['both_tied']}"
        ms=RMSE[method]
        lines.append(f"| {method} | {desc('v1')} | {desc('v2')} | {ms['zero']:.4f} | {ms['v1']:.4f} | {ms['v2']:.4f} |")
    return lines,score

def main():
    ext=HERE.name=='extension'
    summary=read(HERE/'summary.json')
    cases=read(HERE/'cases.json' if ext else PAST/'examples/cases.json')
    if ext:
        lines,score=build_extension(summary,cases)
    else:
        lines=['# 同一抽牌分支，更换后续玩家','',
        '在上一轮封存的 Sense、Logic、Anomaly 三个公开局面中，各重新生成 8 副满足同一重洗条件的独立后缀。中途从实际发牌的 A 或 B 分支分别让 UINet 与原版 FanBudget 打到终局。UINet 可以根据新牌调整动作。FanBudget 同样只能看公开局面，拥有搜索预算。一个配对包含四条真实终局路线。','',
        '| 局面 | UINet 的平均 A−B 原始分 | FanBudget 的平均 A−B 原始分 | 更换续行后的差值变化，95% 区间 | FanBudget 相对 UINet 的几何终分变化 |',
        '|---|---:|---:|---:|---:|']
        for c in cases:
            r=summary['screens'][c['id']];u=r['uinet_difference'];f=r['fan_difference'];x=r['difference_of_differences'];s=r['controller_geomean_gain_pct']
            lines.append(f"| {c['id']} {c['plan']} | {fmt(u['mean'])} | {fmt(f['mean'])} | {fmt(x['mean'])} ［{bound(x['ci'],fmt)}］ | {percent(s['point'])} |")
        lines += ['', 'Sense 局面上，同样两张牌的公开续行分差缩小约 6.58 万分。其差值变化在 8 对样本的百分位自助区间下刚好低于零。以对称零分布为假设、枚举所有符号的双侧检验得到 p=0.125。Logic 的点估计方向翻转，其区间较宽。Anomaly 的分差在两种控制器下接近。上述三个局面展示控制器依赖性，外推能力需要另测。']
    s=summary['statistics']
    lines += ['',f"原版 rules 67 重放 {summary['trajectories']} 条续行，所有合法动作、公开观测和终分一致。独立逆置换构造逐字节复原 {summary['independently_reproduced_poststates']} 个换牌后状态。为每条 FanBudget 续行额外用一份反转的隐藏牌序和改写的游戏 RNG 检查 SDK。发布版按同一公开画面规范化其采样世界后，两份搜索起始状态逐字节一致。公开控制器在新牌到手后从零预算银行接手。",'','| 后续玩家 | 总决策数 | 决策 CPU 秒 | 非强制选择墙钟 p50 / p95 / max（秒） | 软截止 / 硬超时 |','|---|---:|---:|---:|---:|']
    for key in ('uinet','fan'):
        g=s[key]
        lines.append(f"| {key} | {g['moves']} | {g['cpu']:.2f} | {' / '.join(f'{i:.3f}' for i in g['free_wall_quantile_50_95_max_s'])} | {g['cutoff']} / {g['hard']} |")
    lines += ['', '决策 CPU 不含模型加载与裁判推进。UINet 的调用包括重新取得公开观察和一次单线程概率预测，FanBudget 的子进程时间包括其最高两线程的搜牌过程。上表的耗时是各控制器使用自身配置的成本。每屏自助区间重抽同一 RNG 的成对四个分支；家族面板的总区间重抽家族及其中后缀。各屏从同一自然开局的完整存档起步，单独重采未来 RNG，只接受固定重洗池中 A、B 恰有其一马上入手的后缀。这个分布适用于控制实验，未测量所有自然前缀在给定公开界面下的发生权重。', '', '[协议](design.md) · [封存的后缀与哈希](manifest.json) · [四路逐局原始分](scores.csv) · [原核回放](stock-replay.json) · [分项统计](summary.json)']
    if ext:
        lines+=['','[固定预测与哈希](frozen-predictions.json) · [跨控制器分差统计](transfer.json) · [公开画面与实体卡对](cases.json)','','## English','',f"Across eight distinct family checkpoints and eight new paired suffixes each (256 public continuations), FanBudget versus greedy UINet scored {percent(score['pct'])} in family-balanced geometric terminal return, 95% hierarchical paired interval {bound(score['ci'],percent).replace(' 至 ',' to ')}. Each continuation started from the identical post-draw state for a given branch. Model predictions and paired contrasts above concern immediate availability after an ordinary discard recycle."]
    else:
        lines+=['','## English','','On 24 matched suffixes across three frozen demonstration screens, replacing greedy UINet with the released public FanBudget planner changed the mean draw contrast by −65,802, +29,155 and −1,250 raw points for Sense, Logic and Anomaly respectively. Each comparison uses identical branch checkpoints. The three cases have different score scales and cannot establish the frequency of such changes.']
    (HERE/'RESULTS.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':main()

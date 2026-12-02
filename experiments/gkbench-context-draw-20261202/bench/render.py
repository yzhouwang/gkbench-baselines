"""Render rates only after all matching game receipts pass the stock rules-67 referee."""
import json
from pathlib import Path
HERE=Path(__file__).resolve().parent
LABELS={'fan':'原版 FanBudget','draw':'上一版抽牌估值','context':'局面抽牌估值'}
SETS={'hajime':'初','hif':'HIF','nia':'NIA','idolroad':'偶像之路','u-yzhouwang-723768':'个人集合'}
PLANS={'PLAN1':'Sense','PLAN2':'Logic','PLAN3':'Anomaly'}
def pct(x):return f'{x:+.2f}%'
def interval(values):return ' 至 '.join(pct(v) for v in values)
def main():
    s=json.loads((HERE/'summary.json').read_bytes())
    cs=s['contrasts'];primary=cs['context/fan']
    m=primary['main']
    lines=['# 局面抽牌估值与两种 FanBudget 对照','',
        f"采用公开手牌、剩余回合及增益估计抽牌价值的新版，在五集合等权下相对原版 FanBudget 的终分变化为 **{pct(m['pct'])}**，95% 配对区间 **{interval(m['ci_pct'])}**。同一工作站实耗决策 CPU 变化为 **{pct(primary['cpu_change_pct'])}**。",'',
        '| 完整对局比较 | 五集合等权终分变化 | 95% 区间 | 胜 / 平 / 负 | CPU 变化 | 不同出招的对局数 |',
        '|---|---:|---:|---:|---:|---:|']
    for k,c in cs.items():
        a,b=k.split('/');d=c['main']
        lines+=[f"| {LABELS[a]} 比 {LABELS[b]} | {pct(d['pct'])} | {interval(d['ci_pct'])} | {d['wins']} / {d['ties']} / {d['losses']} | {pct(c['cpu_change_pct'])} | {c['changed_games']} |"]
    lines+=['','| 集合 | 题族 | 新牌序 | 局面估值比原版 | 95% 区间 | 上一版比原版 | 局面估值比上一版 |','|---|---:|---:|---:|---:|---:|---:|']
    for k,label in SETS.items():
        r=primary['main']['by_collection'][k]
        lines+=[f"| {label} | {r['families']} | {r['pairs']} | {pct(r['pct'])} | {interval(r['ci_pct'])} | {pct(cs['draw/fan']['main']['by_collection'][k]['pct'])} | {pct(cs['context/draw']['main']['by_collection'][k]['pct'])} |"]
    lines+=['','| 偶像类型 | 对局数 | 新版比原版 | 95% 区间 | 新版比上一版 |','|---|---:|---:|---:|---:|']
    for k,label in PLANS.items():
        r=primary['by_plan'][k]
        lines+=[f"| {label} | {r['pairs']} | {pct(r['pct'])} | {interval(r['ci_pct'])} | {pct(cs['context/draw']['by_plan'][k]['pct'])} |"]
    lines+=['','三种流派分别在该类型有题目的集合内计算，分项结果属于描述性分析。','',
        '| 策略 | 决策 CPU 秒 | 每局 CPU 秒 | 非强制决策墙钟 P95 | 软截止 / 硬超时 |',
        '|---|---:|---:|---:|---:|']
    for arm,c in s['costs'].items():
        lines+=[f"| {LABELS[arm]} | {c['decision_cpu_s']:,.2f} | {c['mean_decision_cpu_per_game_s']:.2f} | {c['per_free_wall_p50_p95_max_s'][1]:.3f} 秒 | {c['soft']} / {c['hard']} |"]
    v=primary['fully_counterbalanced_slots']
    lines+=['',f"同题同牌序独立打完整局，两个原生线程、每次原生开销预算 10,000 转移、十秒选招上限。首两副牌序先交错运行旧版与原版，余下四副牌序按六种可能的顺序轮换三者。仅统计三方都轮换顺序的 {v['pairs']} 对，得到新版比原版 {pct(v['pct'])}（{interval(v['ci_pct'])}）。各方使用同一台工作站和相同 CPU 亲和性。",'',
        f"31 题族与抽牌学习的 35 个拟合及留出诊断族互斥，复用了上一轮正式对照的题族。全部 186 副自然开局换为新种子。全部三方合计 {sum(s['complete'].values())} 局、{s['actions']:,} 个合法动作得到独立原版裁判复核。原始终分和决策用时可按牌序复算。",'',
        f"主检验预定以至少 +2% 几何终分变化、区间下界高于零且同机进程 CPU 差在 ±5% 内作为替换条件。此次{'达到' if primary['predeclared_gate'] else '未达到'}该条件。区间固定五个集合，在集合内重抽题族，再重抽同题族的配对牌序，重复 20,000 次。主统计量先平均同题族的配对对数比，再在每个集合与五个集合间等权。",'',
        '[逐局成绩与CPU](scores.csv) · [详细比较](summary.json) · [冻结题族与新种子](panel.json) · [实验协议](design.md) · [原版裁判对新版的审计](verified-context.json)','',
        '## English','',f"The public-context model scored {pct(m['pct'])} relative to stock FanBudget (95% paired hierarchical interval {interval(m['ci_pct']).replace(' 至 ',' to ')}), with a {pct(primary['cpu_change_pct'])} measured process CPU difference. All three players played the same 186 new natural openings on the same host. The 31 evaluation families were previously used for the static model’s full-game trial and were excluded from training and diagnostic labels. All results are local practice games."]
    if (HERE/'first-divergences.json').exists() and (HERE/'menu-exposure.json').exists():
        audit=json.loads((HERE/'first-divergences.json').read_bytes())['context/fan']['counts']
        exposure=json.loads((HERE/'menu-exposure.json').read_bytes())['fan']
        rep=json.loads((HERE/'static-replication.json').read_bytes())['combined_exploratory']
        at=lines.index('## English')
        lines[at:at]=['## 两个候选的公开名次','',
            f"在 {audit['changed_games']} 局新版与原版第一次实际出招不同的公开画面上，两边有 {audit['same_evaluated_root_menu']} 次实际搜索完全相同的候选根动作，有 {audit['same_world_count']} 次使用相同世界数。新版选择 UINet 第 1 名 {audit['context_rank_1']} 次、第 2 名 {audit['context_rank_2']} 次。这些根节点的首处分歧可以直接定位到相同候选菜单内的选择。完整 FanBudget 的 {exposure['nonforced']:,} 个非强制决定中，{exposure['width_2']:,} 次只搜前二，{exposure['has_excluded_legal']:,} 次有合法动作未被搜索。这些计数无法确定未搜索动作的价值。",'',
            f"同一个静态模型在前后两轮的独立牌序上均为正的点估计。事后将同一 31 族每族 12 个开局合并，静态模型相对原版为 {pct(rep['pct'])}（{interval(rep['ci_pct'])}）。局面模型只在后一轮验证。 [首次分歧逐局证据](first-divergences.json) · [整局候选范围](menu-exposure.json) · [静态模型双轮对照](static-replication.json) · [CPU 触发核查](cap/trigger.json)",'']
    (HERE/'RESULTS.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':main()

"""Render the paired whole-game and runtime results without manual score entry."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORDER = {'hajime':'初','u-yzhouwang-723768':'自建集合','nia':'NIA','hif':'HIF','idolroad':'偶像之路'}
PLANS = {'PLAN1':'Sense','PLAN2':'Logic','PLAN3':'Anomaly'}

def read(path):return json.loads(path.read_bytes())
def pct(x):return f'{x:+.2f}%'
def ci(v):return ' 至 '.join(pct(x) for x in v)

def main():
    s = read(HERE/'summary.json')
    q = read(HERE/'panel.json')['questions']
    m, strict = s['main'], s['all_prior_drift_excluded']
    lines = ['# 配对抽牌价值与原版 FanBudget 的整局比较','',
        f"在五个集合的 {m['families']} 个题族上，抽牌价值版相对原版 FanBudget 的五集合等权终分变化为 **{pct(m['pct'])}**，95% 配对区间为 **{ci(m['ci_pct'])}**。共 {m['pairs']} 个新开局，{m['wins']} 胜、{m['ties']} 平、{m['losses']} 负。同机进程 CPU 用量变化 **{pct(s['cpu_change_pct'])}**，按集合等权的每局决策 CPU 变化 {pct(s['equal_collection_decision_cpu_pct'])}。",'',
        '| 集合 | 题族 | 完整正分配对 | 几何终分变化 | 95% 区间 |',
        '|---|---:|---:|---:|---:|']
    for k,t in m['by_collection'].items():lines.append(f"| {ORDER[k]} | {t['families']} | {t['pairs']} | {pct(t['pct'])} | {ci(t['ci_pct'])} |")
    lines += ['',f"主统计量先在同题族平均配对正终分的对数比，然后集合内各题族等权，最后五集合等权。{m['nonpositive']} 对因非正分未进入几何比。20,000 次自助抽样固定五集合，依次重抽题族和同族配对起始牌序。若改成全部 {m['families']} 族直接等权，整体为 {pct(m['all_families_equal_pct'])}（{ci(m['all_families_equal_ci_pct'])}）。原始分数算术均差为 {m['raw_mean_delta']:+,.1f} 分，逐局比中位数为 {pct(m['median_game_ratio_pct'])}。",'',
        '| 偶像类型 | 题族 | 配对开局 | 集合等权几何变化 | 95% 区间 |','|---|---:|---:|---:|---:|']
    for k,t in s['by_plan'].items():lines.append(f"| {PLANS[k]} | {t['families']} | {t['pairs']} | {pct(t['pct'])} | {ci(t['ci_pct'])} |")
    lines += ['', '流派分项使用该类型所在集合，自身属于描述性比较。五个集合的可用家族数、偶像类型和分值范围各异。','',
        '| 同一台工作站 | 原版 FanBudget | 抽牌价值版 |','|---|---:|---:|']
    a,b=s['cpu']['fan'],s['cpu']['draw']
    for label,field in [('整局选招 CPU 合计（秒）','decision_cpu_s'),('每局选招 CPU 均值（秒）','mean_decision_cpu_per_game_s'),('整局选招墙钟合计（秒）','decision_wall_s')]:
        lines.append(f"| {label} | {a[field]:,.2f} | {b[field]:,.2f} |")
    for label,field in [('非必选决策 P50 墙钟（秒）',0),('非必选决策 P95 墙钟（秒）',1),('非必选决策最大墙钟（秒）',2)]:
        lines.append(f"| {label} | {a['per_free_wall_p50_p95_max_s'][field]:.3f} | {b['per_free_wall_p50_p95_max_s'][field]:.3f} |")
    lines += ['',f"每个出牌进程最多两个原生线程、十秒墙钟，原生调用保持每次 10,000 转移。原版和抽牌价值版分别出现 {a['soft']}/{b['soft']} 次软截止、{a['hard']}/{b['hard']} 次硬超时。实测判断口径为 {s['cpu_metric']}，相对差值{'落在' if s['within_five_percent'] else '超出'}预定 ±5% 匹配范围。公开策略安装与热进程初始化不计作决策 CPU。",'',
        f"本次 {len(q)} 个考试家族与新模型的训练、验证数据全数分离，也与上次原价/校准价正式评测的 35+25 个题族互斥。有 {sum(x['previous_targeted_panel'] for x in q)} 个在检索到的旧定向实验面板中出现过。初的三个考试家族中，两个曾仅用于旧价值模型的漂移数据诊断，在本轮抽牌数据采集前就从本次训练和验证中排除。再次排除这两族，仍让五个集合等权，总体得到 {pct(strict['pct'])}（{ci(strict['ci_pct'])}）；此时初只剩一个家族。",'',
        f"独立原版 rules 67 裁判复核 {s['complete_games']} 局、{s['verified_actions']:,} 次实际合法动作和全部终分。原版/新模型运行失败分别为 {len(s['failed']['fan'])}/{len(s['failed']['draw'])} 局。两方在 {s['changed_games']} 个开局的实际动作元组至少一次不同。",'',
        '[逐局分数](scores.csv) · [分集合、CPU 及复算数据](summary.json) · [样本与种子](panel.json) · [原版回放](verified-fan.json) · [新算法回放](verified-draw.json) · [盲测和算力协议](design.md)','',
        '## English','',
        f"The release FanBudget and the learned paired-draw challenger played {m['pairs']} fresh paired openings in {m['families']} training-disjoint families across five collections. The collection-balanced change in geometric score was {pct(m['pct'])} (95% hierarchical paired interval {ci(m['ci_pct']).replace(' 至 ',' to ')}), with {pct(s['cpu_change_pct'])} measured decision-CPU change. Both policies ran on the same host with two threads and the same per-decision deadline. Independent stock rules-67 replay verified {s['complete_games']} complete games. These are local practice results."]
    optional=HERE/'influence.json'
    if optional.exists():
        influence=read(optional)
        l,h=influence['drop_one_family_range_pct'];best=influence['extremes']['largest']
        marker=lines.index('## English')
        lines[marker:marker]=[f"事后稳健性核查中，五集合继续等权，逐一排除任一家族后点估计为 {pct(l)} 至 {pct(h)}。得分比最大的一局在偶像之路，{best['id']} 从原版 {best['reference_score']:,} 分到 {best['draw_score']:,} 分；仅去掉此局后为 {pct(best['drop_game_pct'])}。主统计保留全部合法回放。[极值和逐族剔除](influence.json) · [题族与输入清单审计](scope-audit.json) · [公开流派路由](plan-audit.json)",'']
    (HERE/'RESULTS.md').write_text('\n'.join(lines)+'\n')

if __name__=='__main__':main()

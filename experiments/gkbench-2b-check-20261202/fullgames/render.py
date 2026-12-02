from common import *
import csv
from collections import Counter
def pct(x): return f'{x:+.2f}%'
def main():
    d=read(HERE/'results.json');p=d['policies'];rows=d['rows'];errors=d['errors']
    with (HERE/'scores.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=['policy','q','slot','seed','collection','plan','score','fan','greedy','moves','runtime'])
        w.writeheader(); w.writerows(rows)
    lines=['# 2B 完整对局对照','',
        '从上一轮 31 个留出题族的 186 副自然牌序预选。三版 2B 使用同一个全流派公开提示，在五个集合各选 2 个题族，各用第 1 个牌序，共 10 副。初、HIF、NIA、偶像之路、个人集合均有覆盖，含 Sense、Logic 和 Anomaly。抽样只看流派和原冻结清单中的顺序。旧版 Logic 专用提示单列，在可表示的四个集合各预选两局。','',
        '每个模型独立从开局打到终局，仅合法动作唯一时跳过推理。每步只提供裁判公开画面与公开配置。工作站 2B 推理用时超过 10 秒的动作照实记录；这是离线策略强弱测试。相同开局上的 FanBudget 和 UINet 来自已记录的 rules 67 完整对局。重新校验了每条使用的原始轨迹的文件哈希、合法性及终分。','',
        '| 模型 / 提示 | 完成/预选 | 对 FanBudget | 对 UINet | 对 UINet 胜/平/负 | 自由选招 | 用时中位 | 超十秒 |','|---|---:|---:|---:|---:|---:|---:|---:|']
    for k,v in p.items():
        b=v['games_vs_greedy'];lines.append(f"| {k} | {v['completed']}/{v['expected']} | {pct(v['games_vs_fan']['geomean_pct'])} | {pct(b['geomean_pct'])} | {b['wins']}/{b['ties']}/{b['losses']} | {v['free_steps']} | {v['p50_wall']:.2f} s | {v['over_10s']} |")
    lines+=['','各比例为同题同牌序的正终分几何比，先在题族内、再在集合内平均，对集合等权。胜平负和原始终分保留零分。每个全流派集合只有两个题族，表内数据仅描述这个小样本。完整轨迹、服务器身份及合法性记录随本地结果保存。','',
            f'原 Logic 适配器在 31 个原题族中有 13 个通过开局检查；这 13 个都属于 Logic。偶像之路的 5 个 Logic 题族使用隐式默认牌库，原适配器全部拒绝。','']
    for k,v in p.items():
        if v['games_vs_greedy']['positive']<v['completed'] or v['games_vs_fan']['positive']<v['completed']:
            lines.append(f"- {k}：正终分计入 {v['games_vs_greedy']['positive']}/{v['completed']} 对 UINet 和 {v['games_vs_fan']['positive']}/{v['completed']} 对 FanBudget。")
        for name,m in v.items():
            if name.startswith('vs_ckpt'):lines.append(f"- {k} 对 {name[3:]}：{pct(m['geomean_pct'])}（正分对数 {m['positive']}，胜/平/负 {m['wins']}/{m['ties']}/{m['losses']}）。")
    if errors:lines+=['','未完成对局：']+[f"- {r['policy']} · {r['q']} · {r['error']['detail']}" for r in errors]
    lines+=['','[逐局原分](scores.csv) · [测量与重放详情](results.json) · [预选方法与适用题族](selection.json) · [原版适配器](../../gkbench-submission-20261115/algorithms/ghl_models.py) · [全流派提示](../public_2b.py)','',
       '## English','','Offline comparison against the same natural openings as UINet 2.1 and FanBudget. The public printed-card prompt was kept identical across checkpoints. Each checkpoint plays its own entire game. Latency and late responses are reported separately from the positive-score geometric ratio. The original V3 adapter is reported only on Logic configurations for which it passes the public opening checks.']
    (HERE/'RESULTS.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__': main()

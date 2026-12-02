"""Generate the main experimental tables from the stock-verified reports."""
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
def read(p):return json.loads((HERE/p).read_bytes())
arms={"fan":"FanBudget","on":"信息罚项开启","off":"普通搜索 10,000","matched":"开发计时对照 15,100"}
def plus(x):return f"{x:+.2f}%"
s=read("summary.json");m=read("mechanism.json");p=read("panel.json")
n=len(p["questions"]);scope=[q for q in p["questions"] if q["older_targeted_family"]]
rows=["# 信息罚项 GNRPA 整局对照 / Whole-game search objective comparison","",
      f"从五个集合各选两个家族、每家族两副练习牌序。每臂预定 {s['paired_deals']} 局，题目和牌序在评测前封存。此次全部家族与最近两组重规划实验互斥，{n-len(scope)} 个家族在检索到的其他定向面板均未出现；另外 {len(scope)} 个曾出现在更早的面板。所有开始牌序均是新生成的。每步至多 10 秒，两策略线程。四种策略独立从头打到终局。","",
      "| 完整配对比较 | 对局数 | 家族等权几何差 | 95% 区间 | 胜 / 平 / 负 | 实际 CPU 差 | 算术均分差 |","|---|---:|---:|---:|---:|---:|---:|"]
for k,r in s["contrasts"].items():
    a,b=k.split("/")
    rows.append(f"| {arms[a]} / {arms[b]} | {r['complete_pairs']} | {plus(r['pct'])} | {plus(r['ci_pct'][0])} 至 {plus(r['ci_pct'][1])} | {r['wins']} / {r['ties']} / {r['losses']} | {plus(r['cpu_pct'])} | {r['raw_mean_delta']:+,.0f} |")
rows+=["","每个家族先平均同题同牌序的正分对数比，再平均家族并指数化。区间按集合内题族、题族内牌序分层重抽 20,000 次；这是探索性区间。算术均分差以原始游戏分计。若任一参照臂有硬超时，成对 CPU 使用含被终止选招子进程的整个生命周期。","",
        "| 策略 | 终局数 | 实际选招 CPU 秒 | 含启动的策略进程 CPU 秒 | 决策墙钟秒 | 非必走决策 p50 / p95 / max 秒 | 软 / 硬超时 |",
        "|---|---:|---:|---:|---:|---:|---:|"]
for k,r in s["costs"].items():
    times=" / ".join(f"{v:.3f}" for v in r["per_free_wall_p50_p95_max_s"])
    rows.append(f"| {arms[k]} | {r['games']} | {r['decision_cpu_s']:.2f} | {r['scorer_lifetime_cpu_s']:.2f} | {r['decision_wall_s']:.2f} | {times} | {r['soft']} / {r['hard']} |")
rows+=["","调整的无罚臂预算在开发侧固定为每动作世界 15,100 次原生转移。若正式留出上的 CPU 差超过 ±5%，这个比较只表示两种实际预算的结果。","",
       f"开、关罚各遇到 {m['on']['native_refusals']} / {m['off']['native_refusals']} 次原生搜索拒绝，并保留已完成的成对估值或者先前登记的合法动作。其余对局计时及完整性见数据。", "",
       "## 信息罚项是否实际改变出牌","",
       f"在开罚实际轨迹上，{m['on']['with_winning_path_events']}/{m['on']['choices']} 个非必走决策的最佳搜索路径至少一次跨过重洗摸牌。{m['on']['nonzero_correction']} 次出现非零估值修正。打开罚项后共有 {s['contrasts']['on/off']['divergence_games']} 个自然开局改变了至少一个动作。", "",
       f"追踪两臂从开局到首个出牌分歧，共核对 {m['common_prefix']['common_searched']} 个共享搜索局面，其中 {m['common_prefix']['common_search_two_full']} 个双方都完成全部 16 个模拟世界。已保存各首次分歧的根动作候选价值、路线自身原始终分、修正终分和完成的搜索量。其中有 {m['common_prefix'].get('first_diff_corrected_winner_differs_from_on_raw',0)} 个首分歧是开罚路线的校正值和原始分数会选不同动作，另有 {m['common_prefix'].get('first_diff_different_optimized_path_scores',0)} 个发生在完成等量搜索、用不同目标获得的路线原分已经改变时。还有 {m['common_prefix'].get('first_diff_deadline_or_refusal',0)} 个包含原生拒绝或完成量不同。开罚臂的原始终分对应的是该臂自己选出的路线。[首次分歧与触发计数](mechanism.json)","",
       f"原版 rules 67 动态库验证了 {s['verified_games']} 个终局、{s['verified_moves']:,} 个合法动作及每局实际得分。程序错误共 {len(s['failed'])} 局。原版算法使用原验过一致性的加速内核，罚项开、关及高预算对照都加载同一个新增内核。额外开发检查使用另一组五个家族、150 次强制根动作，将关罚和零权重的搜索与原加速内核逐一比较，分数、扩展数均一致，涵盖 42 次根动作直接结束。","",
       "[原始数据](scores.csv) · [区间、成本、失败和集合分项](summary.json) · [完整回放核验](stock-replay-fan-on-off-matched.json) · [原版一致性核对](parity-audit.json) · [预设题族及自然牌序](panel.json) · [研究方案](design.md)","",
       "## English","",
       f"The two-thread, ten-second whole-game pilot used {n} families and {s['paired_deals']} fresh natural deals from five collections. The primary paired geometric score change, information penalty on versus off at the same nominal budget, was {plus(s['contrasts']['on/off']['pct'])}; its hierarchical 95% interval was {plus(s['contrasts']['on/off']['ci_pct'][0])} to {plus(s['contrasts']['on/off']['ci_pct'][1])}. The comparison against the released FanBudget policy was {plus(s['contrasts']['on/fan']['pct'])}. Raw scores, CPU cost and original-engine replay are linked above."]
(HERE/"RESULTS.md").write_text("\n".join(rows)+"\n")

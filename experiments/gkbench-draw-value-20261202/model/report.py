"""Render model fit, untouched diagnostic families, and the executable integration audit."""
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE/name).read_bytes())


def signed(x):
    return f"{x:+.2f}%"


def main():
    fit=read("training.json")
    gate=read("gate.json")
    timing=read("timing.json")
    examples=read("examples.json")
    direction=read("direction.json")
    d=fit["diagnostic"]
    selected=fit["selected"]
    learned=d["learned_draw_value"]
    improvement=100*(1-learned["mse_relative_to_zero"])
    lower,upper=fit["diagnostic_intervals"]["zero_minus_learned_ci_pct_of_zero"]
    model_name="按公开偶像类型改变部分印刷效果系数" if selected["contextual"] else "所有偶像类型共享一张卡价表"
    labels={"zero":"预测两张牌价值相同","old_play_value":"旧模型：打牌价值","old_play_value_012204":"旧模型：打牌价值 × 0.12204","learned_draw_value":"新模型：配对抽牌终分差"}
    rows=["# 配对抽牌终分差模型","",
          f"在 {len(fit['fit_families'])} 个拟合题族的 {fit['fit_pairs']:,} 次单张互换上拟合。在单独封存的 {learned['families']} 个诊断题族、{learned['pairs']:,} 个交换上，新模型相对于零价差的题族平均均方误差改善 **{signed(improvement)}**（同时重抽题族和同题自然游戏的 95% 区间 {signed(lower)} 至 {signed(upper)}）。这个数字衡量公开续行的分差预测。实战对 FanBudget 的整局成绩另行报告。","",
          "| 预测器 | 题族等权相对零预测的均方误差 | 题族等权归一化 RMSE | 非零终分差的方向命中率 |",
          "|---|---:|---:|---:|"]
    for key,s in d.items():
        rows.append(f"| {labels[key]} | {s['mse_relative_to_zero']:.4f} | {s['family_balanced_rmse']:.4f} | {s['direction_accuracy']*100:.2f}% |")
    rows+=["",f"320 个独立诊断开局中，有 {direction['nonzero_contrasts']:,} 次交换改变真实终分。题族等权方向命中率的簇区间为 {direction['accuracy_ci_pct'][0]:.2f}% 至 {direction['accuracy_ci_pct'][1]:.2f}%，相对旧打牌权重提高 {direction['old_difference_percentage_points']:.2f} 个百分点。[命中率复算](direction.json)","", "每一局面中先交换抽中与未抽中的两个实际卡槽，A、B 使用同一个公开动作和同一固定后续打法。监督目标为 A 减 B 的实际终分差除以动作前公开的分数尺度，模型用两张卡的估值之差拟合。换出的卡仍可在后面抽到，因此这个差包含了两张牌提早或推迟到手的收益。等分局面保留在误差中，方向命中率排除真实等分，预测为零计半次命中。RMSE 的单位是当前公开终分尺度。","",
          f"固定候选包含四个岭系数及两种印刷效果共享方式。只在拟合家族内部按家族五折交叉验证，最终模型{model_name}，岭系数为 {selected['ridge']:.2f}。实测标签中有 {fit['unique_fit_card_ids']} 种拟合卡 ID。冻结表覆盖 {fit['card_ids']} 种基础卡、{fit['card_tiers']:,} 个等级组合；其中未在训练交换中出现的卡由印刷效果外推。诊断数据中 {fit['pairs_where_either_card_id_unseen_in_fit']:,} 对至少一张卡的基础 ID 未在拟合集出现。实战时仅从公开偶像与卡片信息查表。","",
          "旧的公开分数尺度沿用此前 24 族的冻结拟合，其中 7 个也在本次 8 个因果标签诊断族中。它们的旧数据只用于这个公用单位，新抽牌结果均未用来估计本次模型。正式整局题族同时与这两个拟合集隔离。用于训练的尺度来自发生交换时的局面。部署时在当前真实选招处冻结尺度，后面模拟到重洗时仍用该尺度；全局卡价没有区分具体手牌组合或当时的局内成长。","",
          "## 高频交换的实际终分差","",
          "在每种偶像类型的诊断数据中选取同一个题族、同一对不同卡牌等级出现次数最多的一组。卡名顺序按 ID 和等级预定。表中的数值是多次配对的 A 减 B 平均原始终分差，各行的考试分数量级不同。","",
          "| 偶像类型 | A 先抽到 | B 先抽到 | 交换数 / 自然牌序 | 实测平均终分差 | 模型估计平均终分差 |",
          "|---|---|---|---:|---:|---:|"]
    plans={"PLAN1":"Sense","PLAN2":"Logic","PLAN3":"Anomaly"}
    for plan,ex in sorted(examples.items()):
        rows.append(f"| {plans.get(plan,plan)} | {ex['name_a']} | {ex['name_b']} | {ex['pairs']} / {ex['natural_games']} | {ex['observed_mean_difference']:+,.0f} | {ex['predicted_mean_difference']:+,.0f} |")
    rows+=["",f"在三个拟合家族分别选一个真实可选动作的重洗屏幕。新表全部置零时，{gate['zero_parity_screens']}/3 个屏幕的出招与全部原版元数据相同。启用学习值后，独立重放 {gate['total_audited_paths']:,} 条搜索路径，其中 {gate['nonzero_prices']:,} 条有非零价格。三个屏幕的同机预热交叉计时中，每臂共 12 次决策，新模型相对 stock 进程 CPU 为 {signed(timing['delta_percent'])}。正式算力由完整对局独立测量。","",
          "[训练记录和诊断分项](training.json) · [卡对对照](examples.json) · [模型](draw-model.json) · [决策检查](gate.json) · [开发计时](timing.json) · [独立重建及离线拟合耗时](rebuild.json) · [预先封存的模型协议](protocol.md)","",
          "## English","",
          f"The paired-draw model used {fit['fit_pairs']:,} within-state swaps in {len(fit['fit_families'])} training families. In {learned['pairs']:,} further swaps from {learned['families']} families excluded from effect fitting and hyperparameter selection, the family-balanced improvement in squared error against a zero contrast was {signed(improvement)} (95% two-level bootstrap interval {signed(lower)} to {signed(upper)}). Both branches used the same public UINet continuation. The learned values enter the native centered recycle charge; the simulator still scores actual games in raw rules-67 points. Full-game performance at measured CPU is the separate deployment test."]
    (HERE/"RESULTS.md").write_text("\n".join(rows)+"\n")


if __name__=="__main__":
    main()

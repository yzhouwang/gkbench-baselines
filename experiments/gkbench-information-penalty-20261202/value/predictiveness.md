# 罚项能解释多少抽牌收益

我们把冻结的卡牌权重用在两种固定的公开打法上。每个打法打 10 个题族，每族 96 副不同的自然牌序。设每局原始终分为 R，所有可计价重洗抽牌在开局公开尺度下的累计价差为 P。同一题族内比较 R 和 R−P 的方差，然后对十个方差比取几何平均。若价差能预测这次抽牌最终能兑现的收益，扣掉它有机会减小终分波动。

| 打法 | 每种打法的局数 | 扣除原罚项后终分方差变化 | 95% 区间 | 方差下降的题族 |
|---|---:|---:|---:|---:|
| UINet 公开策略 | 960 | +27.66% | +4.56% 至 +58.04% | 3 / 10 |
| 均匀随机选合法动作 | 960 | +191.94% | +68.35% 至 +412.97% | 0 / 10 |

零均值与预测力回答两个不同的问题。即使平均罚项很接近零，如果一个题族里 P 和 R 的相关性很小，扣除幅度大的 P 仍会增加方差。上表按集合内题族、题族内自然牌序重抽 10,000 次。它衡量固定公共打法的终分波动，不能直接推断 GNRPA 两个根动作之间的排序准确率。

为确定下一批实战只测哪个系数，我们用 UINet 的 960 局最小化各题族中 Var(R−βP) / Var(R) 的平均值。由各题族内的配对协方差可直接求得 β 约为 0.12204。每次留出一个开发题族、用其余九族估系数，再在留出的题族衡量方差，十族的方差几何平均下降 1.00%。这些数据不参与整局成绩统计。校准的实际选招效果以新牌序对原版 FanBudget 的整局得分为准。[逐题族统计](predictiveness.json) · [计算程序](check_predictiveness.py) · [自然局面与公开打法](RESULTS.md)

## English

On 960 fixed-policy UINet games, subtracting the full recycle charge increased within-family terminal-score variance by 27.66% (95% interval +4.56% to +58.04%). Fitting one coefficient on these ten development families gave 0.12204. Leave-one-family-out calibration reduced the geometric mean variance by 1.00%. The proxy estimates the benefit of playing a card under a public continuation; the realized benefit of drawing it also depends on which other cards appear and whether the continuation can use it. Whole-game score measures the effect of deploying the calibrated price.

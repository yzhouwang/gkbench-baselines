# 用公开续行价值复核 FanBudget 的候选排序

每个动作共享四个新抽样世界。我们比较动作后第一步和第三步的 UINet 终局分预测，训练回归系数时用真实执行公开 FanBudget 到终局取得的配对分差作标签。只有预测优势超过 0.015 个对数单位才换招。

24 个原训练题族中，22 族有足够的菜单内反事实标签。留一题族验证的 129 个有效画面上，共换招 14 次，4 胜 10 负。全体画面的配对几何收益为 −0.15%。第二组 12 题族中有 11 族、56 个画面可评，换招 3 次，1 胜 2 负，配对几何收益为 −0.16%。两个阶段都没有通过开发门槛。这两项数值衡量一次改选和固定续行的效果，单位是公开画面。

[拟合系数及逐画面结果](fit.json) · [续行估值实现](successor.py) · [冻结的筛选规则](PLAN.md)

Adding one- and three-step public successor values to a fitted pairwise chooser did not improve either family-held-out training decisions or the independent development decisions. This diagnostic used measured counterfactual outcomes inside FanBudget’s menu.

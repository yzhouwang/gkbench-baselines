# 抽牌价值模型

每条干预记录中，A 与 B 拥有相同的已知状态，出同一个公开动作，后续都执行固定 UINet。两臂的标签是终分之差除以干预前已知的公开分数尺度。模型预测调入的牌 A 与换出的牌 B 的价值差。原版 FanBudget 的重洗计价内核从实际发出的牌价值中减去同一批库存的期望值，因而所有卡牌共同的加法常数不影响搜索。新模型保留相同的原生搜索预算。

卡片特征包含已冻结的印刷效果、费用、稀有度、强化等级和正则化卡牌身份项。预先限定两类模型，第一类共享每张卡在所有考试中的价值，第二类允许同一公开偶像类型对印刷效果有不同权重。类型在一次考试中稳定。各模型都通过成对特征差拟合，无截距，不读取隐藏牌序或随后的公开手牌。为控制个别题族的分数量级，拟合时先让各题族等权，每族各公共局面等权，再以该族标准化标签的二阶矩加下限缩放误差。报告时也给出不再按二阶矩归一化的误差。

保留标签生成前划分的整批诊断题族。仅在拟合题族中按题族分组交叉验证选一个岭正则强度和上述两种模型之一，以各族相对零预测的均方误差为准；同时在相同记录上给出旧打牌代理的预测结果。独立诊断题族不参与任何参数选择或最终拟合。候选表从印刷效果外推到训练中未见的牌。正式整局对比开始前锁定模型、源代码和独立诊断结果。最终判据是实测整局终分和进程 CPU。

## English

Fit the A-minus-B terminal-score contrast under the same executable continuation to the difference between public card features. Normalize the training target using the frozen pre-intervention public score scale. Select one ridge strength and whether printed-effect coefficients vary by idol plan using cross-validation confined to the training families. Keep held-out diagnostic families out of fitting and tuning. Deploy the frozen card prices with the unchanged FanBudget centered recycle operator, native search budget and public-history reconciliation.

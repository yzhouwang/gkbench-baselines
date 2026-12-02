# 公共续行策略的第一次学习 / One round of public policy learning

冻结旧 UINet 2.1，用它实际完成所有备选根动作之后的整局，再用这些配对终局分训练公共优势头和价值头。新策略把优势头与旧策略先验合成动作排序。在 12 个完全分离的 HIF 题族上，学习后的优势头可以预测动作分差，但固定抽查的 24 个公开画面中，挑战方与旧网络的首选动作全部相同。新的价值头在这些画面上的误差更大。[留出画面审计](head-audit.json) · [整局实验](../match/RESULTS.md)

## 训练数据与成本

| 指标 | 观测结果 |
|---|---:|
| 训练家族及专精 | 24 个家族，六种专精各四个 |
| 公开训练局面 | 129 个，72 个来自正常轨迹，57 个来自主动打出准备牌之后 |
| 旧网络在原局面会跳过该准备动作 | 57 个准备后局面中的 36 个 |
| 配对监督 | 每个局面 4 个公共条件世界，所有合法动作合计 2,524 个实打终局 |
| 续行动作及网络计算 | 44,769 个动作，合并相同公开画面、略过强制动作后评估 39,488 次，5,749 批 ONNX 推理 |
| 标注时间 | 双进程合计 882.6 CPU 秒，不含初始化 |
| 拟合时间 | 0.95 CPU 秒 |

每个动作头标签是以同一牌序配对的终局 log1p 效用差。价值头预测被模拟的旧公共策略的平均终局 log1p 分数。若要预测整局执行新策略的价值，需要生成该策略的续局标签。新策略是拟合的优势分与已有 UINet 先验的组合排序。源码只训练两个读出层，所有续行都只能读取公共观察。外部 UINet 的预训练题目清单未知。[拟合方法](PLAN.md) · [冻结模型](weights.json) · [计算量](training.json)

按题族四折交叉验证，每折覆盖全部六种专精，在 0.01、0.03、0.06、0.12 四个先验系数中选定 0.12。它在验证折总计改选 6/129 个动作，相对原首选的平均配对对数收益为 −0.0030。四个候选均未取得正向提升。价值预测绝对误差由旧网络中位数的 0.515 变为拟合后的 0.548。以上数据用于模型选择，冻结权重的 SHA-256 为 `d327d117d6b46b471d1c5347f6507f3132a50a3d92a7de8319cf2f7f1cc99829`。

## 留出家族

固定 12 个新家族的 24 个公开画面，每个用 8 个独立测试牌序，各动作统一交给旧 UINet 完成终局。误差先在每个画面内平均、再跨画面平均，单位是终局对数分。

| 检查 | 结果 |
|---|---:|
| 新优势头预测其他动作相对旧首选的分差，平均绝对误差 | 0.110 |
| 将其他动作的分差一律预测为零，平均绝对误差 | 0.179 |
| 两动作的平均实测终局有差异时，预测顺序与实测一致的比例 | 原先验 79.9%，优势头 76.6% |
| 冻结新策略与旧策略的实际首选不同 | 0/24 |
| 旧网络中位数对实测平均对数终局分的绝对误差 | 0.161 |
| 公共价值头对同一目标的绝对误差 | 0.457 |

这些比较取样于有限状态，每个画面的正确排序也由有限的 8 个世界估计。优势头在这里比零分差更有信息，旧网络先验的成对排序仍占优。当前价值校准没有提高准确率。准备标签依据公开卡牌印刷效果，实际是否能兑现准备由独立终局实验判断。这一轮尚未把 GNRPA 发现的多步方案蒸馏进模型。

## English

The update uses 2,524 paired terminal outcomes obtained by forcing legal actions, then playing to completion with a frozen public UINet policy. There are 129 training positions, including 57 after explicit resource-building actions. The advantage head predicts relative returns more accurately than a zero-difference predictor on 24 held-out positions, but its pairwise ranking trails the original prior and the regularized policy changes none of the 24 first choices. The fitted value head increased mean absolute log-return error from 0.161 to 0.457. These results concern one bounded improvement step with a fixed public rollout teacher. They do not establish that the model learned a stronger conditional plan.

## 单线程动作推理计时 / Scalar action latency

用冻结权重比较两种实现，在全部 129 个训练画面和 24 个独立画面上各交替重复四次。第一种把相位、流派和资源特征对应的 54 个系数先合并为当前画面的九个有效系数，并让 ONNX 只返回策略和优势。153 个画面的完整动作排名逐项相同，输出分数的最大浮点差为 2.23×10⁻¹⁶。平均墙钟耗时从 17.81 毫秒变为 17.76 毫秒。按家族重抽，速度比为 1.0025 倍，95% 区间 0.9974 至 1.0072。[原始计时](speed.json)

第二种只需返回首选动作。先算策略 logits，如果当前领先分差超过尚未计算的优势项足以产生的最大差值，就能直接选定首选。这里优势特征截断在 ±3，对任意两动作可影响的最大分差为 6 倍当前优势系数绝对值。实际 153 个画面全都需要补算优势，动作全部吻合，平均墙钟从 17.94 增至 35.41 毫秒。两个计时对照均独立于冻结整局成绩。[首选动作核验](certify.json)

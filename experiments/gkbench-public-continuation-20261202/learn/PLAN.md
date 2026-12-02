# 公共策略的一轮改进 / One public policy improvement

训练集预先固定为旧版专项实验的 24 个家族，每种专精四个。整局评估的 12 个家族全部排除。每个训练家族只用第一个归档牌序，在所有非强制决策的早中晚三段各按哈希选择一个局面。有公开印刷效果属于资源积累的合法手牌时，再从真实局面实际打出准备效果最高的一张。若之后仍须选招，记录这个公开后续局面。这个分支刻意覆盖原教师会跳过的准备动作。新数据只靠 UI 做决定。

每个局面独立抽四个 SDK 条件世界。所有合法动作共享这四个世界，每条分支执行真实动作，余下整局由不看牌序的 UINet 贪心策略打到终点。证据保存每个动作在每个牌序下的分数。训练效用取 log1p，自然与准备后状态等权，每个状态的总权重相同。SDK 洗乱隐藏牌堆和 RNG，逐次断言公开画面相同；该洗牌器未额外校正由较早公开操作留下的局部顺序约束。

动作头拟合各动作相对同屏平均动作的配对效用差，加入固定网络的分数来选择新动作。其公开输入包括即时加分、资源积累、兑现、续出机会、当前进度、可见状态、流派，以及原网络分数和原网络辅助优势。一个独立的线性价值头拟合旧网络中位预测与实际执行旧策略获得的平均终局对数分之间的差值。价值头和动作头共用已有的 UINet 身体和游戏印刷效果；本轮在 CPU 上只训练两个读出层。训练出的策略输出是动作优势与先验合成后的确定性排序。

候选先验系数为 0.01、0.03、0.06、0.12。按六种专精分层构造四个整家族交叉验证折。每折训练 18 个家族，另六个家族上的配对选招收益决定系数。并列时保留较强的原网络先验。用选定系数在全部训练家族重新拟合。多折调参结果只用于校准，验证能力依赖下一项完全独立的家族与牌序实验。新价值头的目标策略是旧 UINet，新策略自身价值的重新评估属于下一轮。

Training uses action interventions and full observable-policy continuations. The learned advantage is trained on paired terminal outcomes, the learned value predicts the old public policy's realized log score, and the improved policy is their regularized greedy action rule using the advantage and fixed prior. The search planner is evaluated independently.

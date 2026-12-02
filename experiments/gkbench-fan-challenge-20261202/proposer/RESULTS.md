# 公共续行提名 / Public-Continuation Nomination

仅用现有 24 个 primary 题族开发。FanBudget 在常规双选档完成后，6 个重采样世界各自提议一条 GNRPA 路线的首步。任选一项原菜单外的打牌或喝饮料动作，至少须得到两票。用训练题族拟合的线性公共特征模型筛除预期劣势超过 0.15 对数分的动作，4 票及以上可绕过此筛选。入围动作在原先配对的 16 个牌序上与原胜者比较，终局总分领先超过 2% 才替换。原胜者在新增搜索期间始终是截止时间的回退。新增搜索独立计入实际 CPU 和原生调用，没有改变 FanBudget 后续回合的余额。

训练包含 3,190 个去重的公开局面，来自 24 个家族。128 世界模拟教师提供动作价值；其中 171 个局面还有至少两项严格公共 FanBudget 续行实测值，共 243 对动作。纯回归提名在留一家族交叉检验中触发 184 次，动作的模拟得分比原菜单中模拟得分最高者平均低 0.0371 对数分。能用实测公共续局比较的此类提名只有 8 次，低 0.0174 对数分。折外数字只评估提名回归，整套投票及搜索的效果须由完整对局判断。

在 24 个开发题族各一个固定完整牌序上，模型看过相同家族及部分相同局面。相对冻结 FanBudget 的几何分数比为 **−5.67%**，5 胜、10 平、9 负。798 次决策有 232 次额外审核，28 次替换，无超时，24 局均回放成功。决策耗时中位 0.42 秒，P95 为 1.56 秒，最长 3.78 秒。策略 CPU 总耗时 630.1 秒，历史对手回执 346.4 秒，两次机器负载不同。实现和训练权重在外部开发选拔开始前固定。

On 24 primary-family practice games the geometric score ratio was 0.9433 versus the released FanBudget. All 24 replays verified. Six-world proposal voting and an additional paired search increased measured compute. Family-held-out prediction results and full-game development results measure different interventions. Independent selection and blind test results are recorded by the study runner.

### 独立耗时与公共续行复核

在同一台 Mac 上逐题选一个常规双选局面，交替算法执行顺序，使用同一份脱敏牌局与相同初始预算。24 次基准决策均复现历史选择。提名版的总耗时为原策略的 1.307 倍，CPU 为 1.330 倍，原生搜索调用为 1.325 倍。[计时明细](speed.json)

对首次偏离原策略的 14 个公开局面，每处另取 4 副同牌序，对比两个根动作，随后两方均由同一公开 FanBudget 打到终局。56 对分数的题族等权平均 log1p 差换算为 +3.59%，按局面重抽的 95% 区间为 −6.72% 至 +17.34%。这是选定局面的单次替换估计。另取每处 8 副独立牌序用公开 UINet 打完，预测出的方向与上述 4 副实测的方向相符 6/14；只接受其看好的 9 处替换时，14 处等权估计为 −1.48%（区间 −8.33% 至 +5.08%）。八副双候选 UINet 续行平均耗时 9.36 秒，最长 22.19 秒。[逐局面与逐牌序记录](audit-summary.json)

A same-host alternating benchmark on 24 ordinary decisions measured 1.31× wall time and 1.33× CPU. A separate public-continuation audit at the 14 first departures found a +3.59% one-action estimate with a wide interval. An eight-deal neural continuation filter agreed with the independent four-deal FanBudget estimate on six states.

### 每局只替换一次

另将同一提名器限制为每局最多更换一次根动作，之后全部由原 FanBudget 执行。24 个开发题族另抽每题两副全新牌序，源文件和牌序先冻结。为了给主盲测释放 Mac，于 15:41 提前结束，只分析已完成的 22 对（22 个题族，各一副牌，计划 48 对）。全部复盘通过，双方零截止或硬超时。一次替换版 5 胜、10 平、7 负，12 局触发替换。网站口径 **−6.24%**，以题族为单位的 95% 自助区间 **−18.18% 至 +5.02%**。同机总决策耗时为 252.25 秒，FanBudget 为 217.20 秒。样本包含熟悉题族的新牌序，范围取决于截止时已完成的对局。这项诊断独立于已登记的正式选拔。[完整配对](holdseed-results.json) · [冻结记录](holdseed-freeze.json)

On 22 completed pairs with newly drawn seeds from training families, allowing at most one nomination per game returned a geometric ratio of 0.9376, with a family bootstrap 95% interval of 0.8182–1.0502. The diagnostic stopped early to release the Mac for the blind benchmark.

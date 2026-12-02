# 同画面回传对照 / Paired backup audit

在 36 个历史卡组家族的 72 局原版轨迹中，每局的前、中、后三段各预抽一个非强制决策。两种策略得到同一序列化的公开重采样状态、入场银行余额、根菜单、神经网络及模拟种子。每个原生搜索固定 10,000 转移预算，关闭墙钟截止以便完整比较。两臂在每个进程交替先后顺序，在线对局另行限时和独立回放。

- 复现历史原版动作及其所有根动作分数 **216/216**。177 个画面含至少一个受改动影响的内部冲突。
- 共完成 **601** 个首冲突比较，**62** 次改变内部选择，其中 **59** 次协调后总分严格增加。其余是协调后平分时的确定性择优。一个画面可包含多组历史、根动作和独立批次。
- **44/216** 个画面出现内部改选，最终出牌改变 **2/216**。按专精分层、家族重抽的描述性 95% 区间为 0.0% 至 2.3%。
- 低熵早停条件改变采样量 0 次。其余 216 个画面的旧顺序分数向量总和与独立对照逐根相符，49 / 433 个可比较根的算术总分提高。
- 原生扩展数 **115,651,511 → 136,210,303**（+17.78%），原生调用 **12,561 → 14,664**。本轮并行环境中的固定画面配对 CPU 用时变化 +21.50%，墙钟变化 +27.21%。

The score changes above are obtained on the search scenarios themselves. Full-game scores and fresh conditional continuations are separate experiments. The internal node counts include all evaluated root candidates and shared-history branches, with multiple observations per family.

[按专精汇总](summary.json) · [逐画面数据](states.csv) · [预封存样本](sample.json)

# OpenCode 做了什么

2026 年 12 月 2 日香港时间 14:08 至 16:54，OpenCode 用 GPT-6.2 Astra Pro、max 档审查 P4。查到一个主会话和六个直接或间接子会话。工作内容是阅读原实现与历史成绩，重算已有表格、评估统计区分能力、查找原始论文，以及设计比较方案。操作记录中有 14 次成功的文件补丁，均落在下列四份 Markdown 备忘录。未查到启动新 GKBench 对局、训练新权重或修改参赛算法的命令。

| 工作区实存文件 | 最后写入时间（香港） | 内容 |
|---|---|---|
| [放弃或继续的实验标准](../research_notes/GKBench%20under%20hidden%20draws/Falsification%20experiment.md) | 15:55 | 新题族采样、计算成本和自然后缀实验设计 |
| [在线预算搜索](../research_notes/GKBench%20under%20hidden%20draws/Budgeted%20search.md) | 16:00 | 用 GNRPA 提名候选，只靠公开续行判断值不值得走，揭牌后再决定 |
| [已有实验证据](../research_notes/GKBench%20under%20hidden%20draws/Existing%20evidence.md) | 16:04 | 比对已记录的 Reveal Plans、P3、同首步及公平续行对照 |
| [离线学习](../research_notes/GKBench%20under%20hidden%20draws/Offline%20learning.md) | 16:33 | 公共反事实优势学习，后来补充用公开价值修正先知路线的研究方向 |

主会话另做过一个两世界算术检验。两种动作原来分别得 100/0 和 0/100，扣掉各自相对条件均值的偏差后均为 50/50；第三个动作 80/110 变为 95/95。这是手工给定收益的玩具计算。聊天里列出的 20 局、48 局和五个准备局面的成绩都来自此前归档。

16:41 启动的撰写总报告子会话在 16:54 遇到模型服务错误 `provider.quota / credit_balance_exhausted`。最终报告补丁没有完成，主会话也以同一错误结束。预期路径 `reports/GKBench under hidden draws.md` 在审计时不存在。

依据为 OpenCode 本地 SQLite 的 `session_v2`、`session_message` 和 `session_part`。以只读方式检查标题为 `GKBench P4 and alternative planners` 的会话及其子树，主会话 ID 为 `ses_dcaa1be19ffeHIKRk5Svzyf3uA`。同时核对了上述四个实际文件和发布仓库当前的干净工作树。此处没有将浏览缓存、临时论文 PDF、工具自身日志或其他并行程序的写入计为算法改动。

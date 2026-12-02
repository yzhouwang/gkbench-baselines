# 复用相同续局 / Identical continuation reuse

固定 12 个训练侧开发局面，每个使用冻结规划器提出的候选，两个验证牌序、两次交替计时。若两个候选在同一个确定模拟世界里实际执行了相同的根动作和随后两步，且余下都交给同一确定性公共策略，则从此到终局的得分相同。实现按这三步真实动作精确复用尾段。缓存仅在当前世界有效。

两种算法在 72 个候选与牌序组合上逐个终分完全一致。两遍累计复用 22 条尾段，少走 314 个模拟决策。原验证器与复用版的累计墙钟为 40.38、39.78 秒，CPU 时间为 40.26、39.68 秒。验证阶段的墙钟加速为 **1.02×**，按局面取中位数为 1.02×。两种算法都复用了相同公开观察下的网络选招。两机整局对照使用预先冻结的原验证器。

The timing covers validation under one frozen public continuation policy. The equivalence argument requires identical executed action prefixes, scoring world, and remaining controller state. [原始计时](timings.json) · [代码](share_tail.py)

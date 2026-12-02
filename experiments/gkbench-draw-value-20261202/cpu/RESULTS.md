# 同一进程 CPU 上限下的成绩

同一台 Mac 对五个集合的 31 个题族各取首副封存牌序，两个策略都可使用每局 25 个决策 CPU 秒，每步最多 1.5 秒、两个策略线程。两次测量复用完全相同的 31 个开局。使用 CPU 时间截止时，机器占用和执行速度均可改变哪些根动作比较能在截止前完成，从而改变实战分数。

| 执行顺序 | 终分几何变化（五集合等权） | 95% 配对区间 | 新模型胜 / 平 / 负 | 新模型 CPU | FanBudget CPU |
|---|---:|---:|---:|---:|---:|
| 原版、新模型分时段运行 | +5.80% | −10.94% 至 +23.36% | 19 / 4 / 8 | 342.68 秒 | 486.95 秒 |
| 两种算法在同题上交错运行 | **+10.94%** | **−0.16% 至 +24.54%** | **17 / 3 / 11** | **316.26 秒** | **303.29 秒** |

首轮原版评测与标签生成同时进行，两个时段的游戏并发数也不同。复跑按公开哈希给 16 族安排原版先跑、15 族安排新模型先跑，始终仅两个配对任务同时运行。实耗 CPU 差从首轮 −29.63% 变为交错复跑的 **+4.28%**。两次数据都来自相同题族和相同初始牌序。这个小样本的结果不足以确认稳定涨分，首次分批观察到的 CPU 节省也未能复现。

系统按策略进程 CPU 终止来不及完成的搜索，采用最后登记的合法动作。首次分批两边都守住每局上限，原版有一次含进程退出记账超过单步上限 17.7 毫秒。在交错复跑中，两边每步和每局均在上限内，各触发 3 次系统 CPU 截止，均无墙钟超时。两轮实际执行的动作、终分都经独立原版裁判重放。 [交错复跑细项](interleaved/RESULTS.md) · [交错逐局数据](interleaved/scores.csv) · [首轮逐局数据](scores.csv) · [事先冻结的硬上限设计](design.md)

## English

Both policies were given 25 process CPU seconds per game and up to 1.5 seconds per decision. On one seed per family, counterbalancing order on the same Mac gave a collection-balanced score change of +10.94% (95% interval −0.16% to +24.54%), at 4.28% higher measured CPU. The earlier sequential run used the same 31 seeds. Its apparent 29.63% CPU saving did not reproduce. All games were independently replayed.

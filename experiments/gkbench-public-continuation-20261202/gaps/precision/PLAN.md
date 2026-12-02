# 全合法动作复核 / Expanded finite-menu diagnostic

第一轮四牌序选招在 24 个画面中有 6 个选到 Top-2 之外，八个独立评分牌序的总体点估计低于零。追加试验只研究选择牌序数量对这个结果和原菜单内排序的影响。保持原来 24 个画面、旧公共续行、全部合法动作、语义动作解析、终局效用及规则版本，另抽 32 个选招牌序和 16 个验证牌序。分别使用前 4、16、32 个选招牌序选招，三种选择均在同一批全新验证牌序上比较。主读数为 32 个选招牌序的结果。不会根据这些结果改已冻结的参赛策略。

For fixed public continuation, score all legal first actions on 32 discovery and 16 disjoint evaluation draws. Compare a search over the full menu with a search over UINet's top two, and compare new ordering inside the recorded FanBudget menu with its recorded action. These are finite-budget estimates for selecting actions, not the unknown oracle maximum.

# 公开局面的抽牌价差

使用上次冻结的 27 个题族和 5,027 次交换训练，使用其余 8 个诊断题族的 1,504 次交换计分。保留上一版的公开分数尺度、三类型印刷特征、卡号收缩与基础岭系数 30。加入当前剩余回合、体力和可用出牌数、公开手牌组成、已有状态和姿态对卡牌印刷效果的交互，以及同一基础卡已在手中的重叠项。正常的推理输入是实际选招前的公开画面，标注时对应交换前画面。给定真实根局面后，各假想世界的路线使用同一组公开卡价。
 
新模型与静态项联合拟合。局面项单独的岭系数仅在 3、30、300 中按原 27 个拟合族五折、题族等权的相对零预测均方误差选择。若同分取更强正则。旧模型及预测零价差作为评估对照。8 个诊断族此前已用于检验静态模型，也已观察过其三个典型局面，本次仍将它们完全排除于系数与超参数拟合；再以新的整局牌序检验决策和算力。这版只使用普通弃牌重洗的干预标签。

## English

Jointly fit the inherited static printed-card/identity model and a public-state interaction term. Fit and select interaction regularization solely within 27 families. Validate on the same eight diagnostic families used to evaluate the earlier static model. In each online decision, freeze the public-root context for every simulated world. The direct CPU comparison uses a separate full-game panel.

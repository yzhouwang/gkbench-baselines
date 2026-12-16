"""SDK adapter for the frozen lin_greedy player. No seeds or privileged APIs."""
from hashlib import sha256
from pathlib import Path
import sys
from gkbench.algos.base import Algorithm

NAME = "Starmine-X Iris"
GATE = Path(__file__).resolve().parent.parent / "gkbench-racing-gate-20261214"
DIGEST = "f228d9950e55e2e5300ac6daaf959e1ac2e5dfa5be6b18a407142ae1c22826ab"

class Iris(Algorithm):
    name = title = NAME
    needs_gkms = True
    about = {
        "family": "starmine-x-iris", "family_name": NAME, "sees": "screen",
        "summary": "按偶像类型混合专家网络，用线性模型判断是否接受模拟对局提出的改选，最后三回合进行终局搜索。 / Type-specific expert blends with a learned linear gate for Racing and a three-turn endgame search.",
        "detail": [
            "只用公开信息。Sense 混合 aug 与 SSP，Logic 混合 aug 与 LSP，Anomaly 混合两版 ASP。各组按 1:1 混合网络权重。",
            "前期用 Cross 比较候选。剩 4 至 6 回合时，三类偶像都用 GPU Racing，从 8 个模拟牌序起步。47 项特征的线性模型预测改选收益，预测为正才接受改选。末 3 回合使用 wl2。工作站使用 RTX 5090，每步限时 10 秒。",
            "Public observations only. Sense blends aug and SSP, Logic blends aug and LSP, and Anomaly blends two ASP checkpoints. Each blend averages the two sets of weights equally.",
            "Cross compares early moves. With four to six turns left, GPU Racing starts with eight simulated deals. A 47-feature linear model accepts an override only for positive predicted gain. wl2 takes over for the last three turns. RTX 5090, ten seconds per decision.",
        ],
    }

    def __init__(self):
        super().__init__(gate="lin_greedy", routing="mix50", early="Cross",
                         race_first=8, gpu="RTX5090", late="wl2", late_turns=3, threads=1)
        self.actor = None

    def prepare(self):
        if self.actor is not None:
            return
        sys.path.insert(0, str(GATE))
        import agent
        import features
        assert agent.D == GATE and Path(features.__file__).parent == GATE
        assert sha256((GATE / 'model.json').read_bytes()).hexdigest() == DIGEST
        agent.init()
        model = agent.read(GATE / 'model.json')
        assert len(model['coef']) == 47
        actor = agent.Player('gate', model)
        agent.warm(actor)
        self.actor = actor

    def begin(self, ctx):
        self.prepare()
        self.actor.begin(ctx)

    def decide(self, ctx):
        return self.actor.decide(ctx)

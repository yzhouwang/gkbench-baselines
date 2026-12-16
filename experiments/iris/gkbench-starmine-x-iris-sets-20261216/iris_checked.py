"""SDK adapter for the frozen lin_greedy player. No seeds or privileged APIs."""
from hashlib import sha256
from pathlib import Path
import sys, os
from copy import copy
from functools import lru_cache
from gkbench.algos.base import Algorithm

NAME = "Starmine-X Iris"
GATE = Path(__file__).resolve().parent.parent / "gkbench-racing-gate-20261214"
DIGEST = "f228d9950e55e2e5300ac6daaf959e1ac2e5dfa5be6b18a407142ae1c22826ab"

@lru_cache(maxsize=None)
def idol_type(card_id):
    from GakumasCLI.scenario.idol_road import plan_type_for_idol_card
    return int(plan_type_for_idol_card(Path(os.environ['GKMS_ROOT'])/'GakumasCLI/ro/master/tables',card_id))

class Iris(Algorithm):
    name = title = NAME
    needs_gkms = True
    about = {
        "family": "starmine-x-iris", "family_name": NAME, "sees": "screen",
        "summary": "按偶像类型混合专家网络，用线性模型判断是否接受模拟对局提出的改选，最后三回合进行终局搜索。 / Type-specific expert blends with a learned linear gate for Racing and a three-turn endgame search.",
        "detail": [
            "只用公开信息。Sense 混合 aug 与 SSP，Logic 混合 aug 与 LSP，Anomaly 混合两版 ASP。各组按 1:1 混合网络权重。",
            "前期用 Cross 比较候选。剩 4 至 6 回合时，三类偶像都用 GPU Racing，从 8 个模拟牌序起步。47 项特征的线性模型预测改选收益，预测为正才接受改选。末 3 回合使用 wl2。工作站使用 RTX 5090，每步限时 10 秒。",
            "偶像之路的类型字段为 0，按开局公开的偶像卡 ID 查询 v67 主数据，确定混合专家和 Racing 预算。",
            "Public observations only. Sense blends aug and SSP, Logic blends aug and LSP, and Anomaly blends two ASP checkpoints. Each blend averages the two sets of weights equally.",
            "Cross compares early moves. With four to six turns left, GPU Racing starts with eight simulated deals. A 47-feature linear model accepts an override only for positive predicted gain. wl2 takes over for the last three turns. RTX 5090, ten seconds per decision.",
            "On Idol Road, the displayed plan code is zero. The public idol-card ID and v67 game data determine the expert blend and Racing budget.",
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
        import iris_agent as agent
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
        self.wl2_recoveries=0
        raw=ctx.obs['exam']['plan']
        if raw != 0:
            return self.actor.begin(ctx)
        # Use the public plan only for routing and cost estimation. The original
        # observation, hashes, encodings and simulator are untouched at play time.
        resolved=idol_type(ctx.loadout['idol_card_id'])
        assert resolved in (2,3,4)
        routed=copy(ctx)
        routed.obs=dict(ctx.obs,exam=dict(ctx.obs['exam'],plan=resolved))
        self.actor.begin(routed)
        slope=self.actor.phase.early.race.slope
        slope['0']=slope[str(resolved)]
        assert self.actor.code==resolved and ctx.obs['exam']['plan']==0

    def decide(self, ctx):
        # wl2 already records the network incumbent at the root, then replaces it
        # only when it has a complete comparison. Never catch a referee rejection.
        from GakumasCLI.native.native_session import NativeUnsupported
        from gkbench.algos.base import Decision
        if self.actor.phase.turns_left(ctx.obs)>3:
            return self.actor.decide(ctx)
        choices=[]
        previous=getattr(ctx,'record_incumbent',None)
        def remember(move):
            choices.append(tuple(move))
            if previous:previous(move)
        original=hasattr(ctx,'record_incumbent')
        ctx.record_incumbent=remember
        try:
            return self.actor.decide(ctx)
        except NativeUnsupported as exc:
            if not choices or not str(exc).startswith('step ') or choices[-1] not in map(tuple,ctx.obs['legal']):
                raise
            self.actor.phase.late.plan=None
            self.actor.phase.late.plan_why=''
            self.actor.i+=1
            self.wl2_recoveries+=1
            return Decision(choices[-1],{'cutoff':1,'last_incumbent':True})
        finally:
            if original:ctx.record_incumbent=previous
            else:del ctx.record_incumbent

"""Decision and per-game reset from the Starmine-X HIF submission, with injected model pairs."""
import time
from gkbench.algos.base import Decision
from pmx.arms import ARMS
from pmx.policy import ProMax
from rls.core import turns_left
from rls.cross import CrossPlayer, Cfg
from rls.fast_net import GuardedCrossNet


class PhaseSearch:
    turns_left = staticmethod(turns_left)

    def __init__(self, checkpoint, proposer, config):
        self.early = CrossPlayer(GuardedCrossNet(checkpoint), Cfg.load(config, soft=8.0),
                                 None, 3, 10, grouped=True)
        self.late = ProMax(threads=1, model_path=proposer, cfg=ARMS["wl2"]["cfg"])

    def begin(self, ctx):
        self.early.begin()
        self.late.begin(ctx)

    def decide(self, ctx):
        legal = list(map(tuple, ctx.obs["legal"]))
        if len(legal) == 1:
            return Decision(legal[0])
        if self.turns_left(ctx.obs) <= 3:
            ctx.deadline = time.monotonic() + ctx.budget
            return self.late.decide(ctx)

        # The research actor uses Battle.obs(), which has no referee step index.
        # Request a scrubbed world only when the network opens a comparison.
        from uinet.env import Battle
        obs = {k:v for k,v in ctx.obs.items() if k != "i"}

        class PublicRoot(Battle):
            def __getattr__(self, name):
                if name != "session":
                    raise AttributeError(name)
                self.session = ctx.worlds(1)[0]
                return self.session

        root = object.__new__(PublicRoot)
        root.loadout = root.meta = None
        root.exam = {k:v for k,v in obs["exam"].items() if k not in ("turn","limit")}
        root.played = list(obs["played"])
        root._turn, root.steps = obs["exam"]["turn"], 0
        root.obs = lambda: obs
        action, rec = self.early.decide(root, legal)
        return Decision(action, {"opened":rec["open"], "switched":rec["ap"], "evals":rec["evals"]})

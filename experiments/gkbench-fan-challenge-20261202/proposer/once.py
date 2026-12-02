"""One screened departure from the original FanBudget policy in a game."""
from challenger import Challenger, FanBudget


class SingleIntervention(Challenger):
    name = 'ghl-fan-single-intervention'

    def begin(self, ctx):
        super().begin(ctx)
        self.used = False

    def propose(self, obs, legal):
        if self.used:
            return FanBudget.propose(self, obs, legal)
        return super().propose(obs, legal)

    def decide(self, ctx):
        if self.used:
            return FanBudget.decide(self, ctx)
        answer = super().decide(ctx)
        if answer.meta.get('proposer_changed'):
            self.used = True
        return answer

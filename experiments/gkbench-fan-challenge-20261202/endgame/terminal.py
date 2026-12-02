"""FanBudget with exact finite-scenario public planning in the last two turns."""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace
import sys
import time

RELEASE = Path(__file__).resolve().parents[2] / "gkbench-baselines-release" / "algorithms"
if str(RELEASE) not in sys.path:
    sys.path.insert(0, str(RELEASE))

from ghl_fan_budget import Decision, FanBudget, canonical_world, decision_seed, make_worlds
from ghl_public_history_p3 import public_screen


class BudgetReached(Exception):
    pass


class Endgame:
    """All legal moves, grouped only within each public-history branch.

    A solved subproblem returns achievable score summed across its scenarios.
    No imperfect native search result serves as an upper bound. This is an
    exact policy on the supplied finite scenario set only.
    """

    def __init__(self, deadline, edge_limit):
        self.deadline = deadline
        self.edge_limit = edge_limit
        self.edges = 0

    def check(self, count=0):
        if self.edges + count > self.edge_limit or time.monotonic() >= self.deadline:
            raise BudgetReached()

    def children(self, sessions, action):
        self.check(len(sessions))
        total = 0
        groups = defaultdict(list)
        for session in sessions:
            child = session.clone()
            child.step(action, observe=False)
            self.edges += 1
            if child.finished:
                total += int(child.state.score)
            else:
                groups[public_screen(child)].append(child)
        return total, groups

    def value(self, sessions, action):
        total, groups = self.children(sessions, action)
        continuation = {}
        for screen, group in groups.items():
            best = None
            for next_action in sorted(group[0].legal_actions()):
                score, _ = self.value(group, tuple(next_action))
                if best is None or score > best[0]:
                    best = score, tuple(next_action)
            if best is None:
                raise ValueError("Unfinished branch has no legal action")
            total += best[0]
            continuation[screen] = best[1]
        return total, continuation

    def solve(self, sessions, menu, fallback):
        # Ties prefer the existing baseline (or previously tested plan).
        order = [fallback] + [a for a in menu if a != fallback]
        values = {a: self.value(sessions, a) for a in order}
        winner = max(order, key=lambda a: values[a][0])
        return winner, values[winner][1], values[winner][0] - values[fallback][0]


class Challenger(FanBudget):
    name = "ghl-fan-public-endgame"
    title = "公开残局全动作搜索 / Public Endgame Search"
    about = dict(FanBudget.about, family=name, family_name=title)

    def begin(self, ctx):
        super().begin(ctx)
        self.continuation = {}

    def decide(self, ctx):
        obs = ctx.obs
        legal = list(map(tuple, obs["legal"]))
        if len(legal) < 2 or int(obs["exam"]["limit"]) - int(obs["exam"]["turn"]) > 1:
            self.continuation = {}
            return super().decide(ctx)

        start = time.monotonic()
        deadline = getattr(ctx, "deadline", None)
        if deadline is None:
            deadline = start + (getattr(ctx, "budget", None) or 10.0)
        end = min(deadline - 0.16, start + 9.8)
        old_plan, self.continuation = getattr(self, "continuation", {}), {}
        base = canonical_world(ctx.worlds(1)[0], decision_seed(obs))
        # The real hidden order never enters either solver. FanBudget reuses
        # an independent canonical clone, including its usual decision seed.
        wrapped = SimpleNamespace(obs=obs, worlds=lambda n: [base.clone()] if n == 1 else [],
                                  deadline=min(deadline, start + 3.2),
                                  record_incumbent=getattr(ctx, "record_incumbent", None))
        baseline = super().decide(wrapped)
        fallback = tuple(baseline.action)
        carry = old_plan.get(public_screen(base))
        chosen = fallback
        record = wrapped.record_incumbent
        meta = dict(baseline.meta, endgame=True, fan_action=fallback, carry_matched=carry in legal,
                    solved_worlds=0, tree_edges=0, endgame_cutoff=0)
        # Two independent pairs supply a fast screening estimate. The 12-world
        # estimate, drawn with an independent seed, always supersedes the pilot.
        for count, domain, cap in ((4, 0xE077, 1100), (12, 0xB904, 6000)):
            if time.monotonic() >= end:
                break
            search = Endgame(end, cap)
            worlds = make_worlds(base, decision_seed(obs) ^ domain, "reverse", count)
            try:
                winner, plan, gain = search.solve([w.session for w in worlds], legal,
                                                  carry if carry in legal else fallback)
            except BudgetReached:
                meta["endgame_cutoff"] = 1
                break
            finally:
                meta["tree_edges"] += search.edges
            chosen, self.continuation = winner, plan
            meta.update(solved_worlds=count, sampled_score_gain=gain / count)
            if record:
                record(winner)
        meta["endgame_changed"] = chosen != fallback
        return Decision(chosen, meta)

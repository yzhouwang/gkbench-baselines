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
        terminal = {}
        groups = defaultdict(list)
        for world_id, session in sessions:
            child = session.clone()
            child.step(action, observe=False)
            self.edges += 1
            if child.finished:
                terminal[world_id] = int(child.state.score)
            else:
                groups[public_screen(child)].append((world_id, child))
        return terminal, groups

    def value(self, sessions, action):
        terminal, groups = self.children(sessions, action)
        feasible = dict(terminal)
        upper = dict(terminal)
        continuation = {}
        for screen, group in groups.items():
            best_total = None
            for next_action in sorted(group[0][1].legal_actions()):
                next_action = tuple(next_action)
                vector, private, _ = self.value(group, next_action)
                for index, val in private.items():
                    upper[index] = max(upper.get(index, val), val)
                total = sum(vector.values())
                if best_total is None or total > best_total:
                    best_total = total
                    best_vector = vector
                    continuation[screen] = next_action
            if best_total is None:
                raise ValueError("Unfinished branch has no legal action")
            feasible.update(best_vector)
        return feasible, upper, continuation

    def solve(self, sessions, menu, fallback, carry):
        indexed = list(enumerate(sessions))
        # Compare a single feasible continuation against even a perfectly
        # informed continuation of the baseline root in every sampled world.
        base, base_upper, base_plan = self.value(indexed, fallback)
        best = (sum(base.values()), fallback, base_plan)
        for a in dict.fromkeys([carry] + list(menu)):
            if a is None or a == fallback:
                continue
            vector, _, plan = self.value(indexed, a)
            if all(vector[i] >= base_upper[i] for i in base):
                total = sum(vector.values())
                if total > sum(base_upper.values()) and total > best[0]:
                    best = (total, a, plan)
        return best[1], best[2], best[0] - sum(base.values())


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
        # Twelve distinct prefix draws, each with an independently randomized
        # reversed tail. A bounded incomplete tree always keeps FanBudget.
        count = 24
        search = Endgame(end, 9000)
        worlds = make_worlds(base, decision_seed(obs) ^ 0xB904, "reverse", count)
        try:
            winner, plan, gain = search.solve([w.session for w in worlds], legal,
                                              fallback, carry if carry in legal else None)
        except BudgetReached:
            meta["endgame_cutoff"] = 1
        else:
            chosen, self.continuation = winner, plan
            meta.update(solved_worlds=count, sampled_score_gain=gain / count)
            if record:
                record(winner)
        meta["tree_edges"] = search.edges
        meta["endgame_changed"] = chosen != fallback
        return Decision(chosen, meta)

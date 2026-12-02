"""Public neural top-two shortlist, evaluated by the frozen Public-History P3 scorer.

Frozen December 2026 implementation of ``ghl-neural-shortlist-p3`` (Neural Top-Two P3).
"""
from __future__ import annotations

import random
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from gkbench.algos.base import Decision
from ghl_public_history_p3 import Line, P3, Search, canonical_world, decision_seed


class _Expired(Exception):
    pass


def _check(deadline):
    if deadline is not None and time.monotonic() >= deadline:
        raise _Expired()


class _TimedSearch(Search):
    def __init__(self, threads, worlds, deadline):
        super().__init__(threads, worlds)
        self.deadline = deadline
        self.threads = threads

    def complete(self, lines):
        _check(self.deadline)
        if self.deadline is None or self.deadline - time.monotonic() > 1.0:
            super().complete(lines)
        else:
            for offset in range(0, len(lines), self.threads):
                _check(self.deadline)
                super().complete(lines[offset:offset + self.threads])
        _check(self.deadline)

    def reconcile(self, lines, depth=0):
        _check(self.deadline)
        return super().reconcile(lines, depth)


def search_root_subset(ctx, action_subset, threads, deadline, fallback):
    """Search selected roots in frozen P3 order; return only completed root values.

    A supplied deadline is absolute and monotonic. The public fallback survives
    until the first complete root. The referee can retain each completed incumbent.
    """
    from uinet.teacher import Teacher

    legal = sorted(tuple(action) for action in ctx.obs["legal"])
    selected = sorted(set(tuple(action) for action in action_subset))
    if not selected or not set(selected).issubset(legal) or fallback not in legal:
        raise ValueError("Illegal shortlist or fallback")
    best, value = fallback, None
    values, search = [], None
    record = getattr(ctx, "record_incumbent", None)
    stats = dict(legal_roots=len(legal), selected_roots=len(selected),
                 discarded_roots=len(legal)-len(selected), native_searches=0,
                 world_actions=0, worlds=P3.worlds)
    if len(legal) == 1:
        return legal[0], dict(stats, forced=True, completed_roots=0, root_values=[])
    try:
        _check(deadline)
        seed = decision_seed(ctx.obs)
        canonical = canonical_world(ctx.worlds(1)[0], seed)
        if sorted(tuple(action) for action in canonical.legal_actions()) != legal:
            raise ValueError("Scrubbed world and judge legal actions disagree")
        search = _TimedSearch(threads, P3.worlds, deadline)
        rng = random.Random(seed)
        teacher = Teacher(worlds=P3.worlds, transitions=10_000, mode="ui")
        lines = [Line(teacher._world(canonical, rng.getrandbits(32) or 1, rng.getrandbits(32)), i)
                 for i in range(P3.worlds)]
        for action in selected:
            _check(deadline)
            children = search.after(lines, action, clone=True)
            total = search.reconcile(children)
            _check(deadline)
            values.append((action, total))
            if value is None or total > value:
                value, best = total, action
                if record is not None:
                    record(best)
    except _Expired:
        stats["cutoff"] = 1
    if search is not None:
        stats.update(search.stats)
    stats.update(root_values=values, completed_roots=len(values), world_actions=P3.worlds*len(values))
    return best, stats


class ShortlistP3(P3):
    name = "ghl-neural-shortlist-p3"
    title = "神经候选双选搜索 / Neural Top-Two P3"
    about = {"family": name, "family_name": title, "sees": "screen",
             "summary": "按公开局面选两个候选动作，再用 16 个共同牌序搜索。 / "
                        "Use a public policy to shortlist two moves and search both on 16 common deals."}

    def __init__(self, threads=2):
        from ghl_uinet_prior import PublicPolicy
        super().__init__(threads=threads)
        self.net = PublicPolicy(threads=threads)
        self.params["shortlist"] = 2

    def decide(self, ctx):
        start = time.monotonic()
        deadline = getattr(ctx, "deadline", None)
        if deadline is None and getattr(ctx, "budget", 0) > 0:
            deadline = start + ctx.budget
        if deadline is not None:
            deadline -= 0.12
        legal = [tuple(action) for action in ctx.obs["legal"]]
        if not legal or any(a[0] not in ("play", "drink", "end") for a in legal):
            raise ValueError(f"Unsupported legal actions {legal!r}")
        fallback = next((action for action in sorted(legal) if action[0] == "play"), sorted(legal)[0])
        if len(legal) > 2 and (deadline is None or deadline > start):
            weights = self.net.probabilities(ctx.obs)
            if len(weights) != len(legal):
                raise ValueError("Public policy and judge legal actions disagree")
            ranked = sorted(zip(legal, weights), key=lambda row: (-row[1], row[0]))
            selected = [action for action, _ in ranked[:2]]
            fallback = selected[0]
            record = getattr(ctx, "record_incumbent", None)
            if record is not None:
                record(fallback)
        else:
            selected = sorted(legal)[:2]
        best, stats = search_root_subset(ctx, selected, self.threads, deadline, fallback)
        return Decision(best, stats)

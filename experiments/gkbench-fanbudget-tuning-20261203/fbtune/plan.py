"""Turn-plan reuse (frontier pilot, PILOT.md addendum 1): what a search call has already decided about the next
decisions of the same turn.

A call (search.fan_root_vectors_p) reconciles the sampled worlds of a root move: wherever worlds share a public screen
they must play the same next move, chosen between the two moves most of their own lines start with, by the sum of the
lines' scores (perworld.WorldSearch.collect). When the real game then reaches that screen (the next decision of the
same turn, nothing new revealed), the comparison a new search would make has been made already, on the previous
decision's worlds. This module records it; policy.py (reuse="plan") plays it instead of searching again.

PlanSearch.collect is perworld.WorldSearch.collect statement for statement, plus the record: for the chain of groups
that hold every line of the call (nothing has split the worlds), the common move and how it was chosen. It changes no
score (checked by replaying stored games in the shadow mode: the same moves and scores as the stored rows).

Nothing here reads a decision cache: a cached call has no lines to record.
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict

PLAN_DEPTH = 12          # most moves recorded ahead (a turn has had at most 15 decisions in the stored games)

_PLAN_CLASS = None


def make_plan_class():
    from fbtune.search import make_search_class
    from shortlist_p3 import _check
    base = make_search_class()

    class PlanSearch(base):
        def collect(self, lines, results, log_inner, depth=0, plan=None):
            _check(self.deadline)
            if depth > 256:
                raise ValueError("Nonterminating public continuation")
            if len(lines) == 1 or all(x.path == lines[0].path for x in lines[1:]):
                for x in lines:
                    if results[x.world] is not None:
                        raise ValueError("Repeated terminal world")
                    results[x.world] = x.score
                if plan is not None and len(lines) > 1 and lines[0].path and not lines[0].session.finished:
                    # every world goes on with the same moves
                    for a in lines[0].path[:PLAN_DEPTH]:
                        plan.append(dict(move=tuple(a), n=len(lines), kind="agreed"))
                return
            groups = defaultdict(list)
            for x in lines:
                if x.session.finished:
                    if results[x.world] is not None:
                        raise ValueError("Repeated terminal world")
                    results[x.world] = x.score
                else:
                    groups[self.screen(x)].append(x)
            for key, group in groups.items():
                whole = plan is not None and len(group) == len(lines) and len(plan) < PLAN_DEPTH
                if len(group) == 1 or all(x.path == group[0].path for x in group[1:]):
                    for x in group:
                        if results[x.world] is not None:
                            raise ValueError("Repeated terminal world")
                        results[x.world] = x.score
                    if whole and len(group) > 1 and group[0].path:
                        for a in group[0].path[:PLAN_DEPTH]:
                            plan.append(dict(move=tuple(a), n=len(group), kind="agreed"))
                    continue
                counts = Counter(x.path[0] for x in group)
                self.stats["shared_decisions"] += 1
                self.stats["max_shared_depth"] = max(self.stats["max_shared_depth"], depth + 1)
                if len(counts) == 1:
                    move = group[0].path[0]
                    children = self.after(group, move, clone=False)
                    step = dict(move=tuple(move), n=len(group), kind="unanimous")
                else:
                    self.stats["conflicting_decisions"] += 1
                    candidates = sorted(counts, key=lambda a: (-counts[a], a))[:2]
                    majority = getattr(self, "majority", 0.0)
                    if majority and counts[candidates[0]] >= majority * len(group):
                        # a clear majority is followed without trying the other move: only the worlds that voted
                        # otherwise are searched again (recon_majority; not the frozen reconciliation)
                        move = candidates[0]
                        children = self.after(group, move, clone=False)
                        self.stats["majority_nodes"] = self.stats.get("majority_nodes", 0) + 1
                        step = dict(move=tuple(move), n=len(group), kind="majority")
                    else:
                        order = sorted(candidates)
                        options = [self.after(group, a, clone=True) for a in order]
                        if log_inner:
                            children = max(options, key=lambda xs: sum(math.log1p(x.score) for x in xs))
                        else:
                            children = max(options, key=lambda xs: sum(x.score for x in xs))
                        k = next(i for i, o in enumerate(options) if o is children)
                        log = getattr(self, "votelog", None)
                        if log is not None:     # (worlds, votes of the two moves compared, distinct moves voted, 1 if
                            # the most-voted won, its sum, the other's sum, depth): what a majority rule would save
                            top, sec = candidates
                            log.append((len(group), counts[top], counts[sec], len(counts), int(order[k] == top),
                                        sum(x.score for x in options[order.index(top)]),
                                        sum(x.score for x in options[order.index(sec)]), depth))
                        step = dict(move=tuple(order[k]), n=len(group), kind="compared",
                                    votes={tuple(a): c for a, c in counts.items()},
                                    sums={tuple(a): sum(x.score for x in o) for a, o in zip(order, options)})
                if whole:
                    step["screen"] = key
                    plan.append(step)
                self.collect(children, results, log_inner, depth + 1, plan if whole else None)

    return PlanSearch


def fan_root_vectors_plan(ctx, actions, threads, deadline, q, *, worlds, seed, on_complete=None):
    """search.fan_root_vectors_p without a cache, returning also {root: its recorded plan (a list of steps)}."""
    global _PLAN_CLASS
    from fbtune.search import make_worlds_p
    from shortlist_p3 import _Expired, _check, canonical_world, decision_seed
    if _PLAN_CLASS is None:
        _PLAN_CLASS = make_plan_class()
    legal = sorted(map(tuple, ctx.obs["legal"]))
    chosen = sorted(set(map(tuple, actions)))
    if not chosen or not set(chosen).issubset(legal):
        raise ValueError("Invalid candidate list")
    seed = decision_seed(ctx.obs) if seed is None else seed
    result: dict[tuple, tuple[int, ...]] = {}
    plans: dict[tuple, list] = {}
    stats = {"native_searches": 0, "completed_roots": 0, "selected_roots": len(chosen), "legal_roots": len(legal),
             "worlds": worlds, "world_actions": 0, "root_values": []}
    search = None
    try:
        _check(deadline)
        base = canonical_world(ctx.worlds(1)[0], seed)
        if sorted(map(tuple, base.legal_actions())) != legal:
            raise ValueError("Masked actions differ")
        samples = make_worlds_p(base, seed, worlds, q["prefix"], q["group"])
        search = _PLAN_CLASS(threads, worlds, deadline, q["transitions"], q["stabilization"], q["prior_scale"])
        if q.get("reuse_log"):
            search.votelog = []
        search.majority = float(q.get("recon_majority", 0.0))
        for action in chosen:
            _check(deadline)
            vals = [None] * worlds
            plan: list = []
            search.collect(search.after(samples, action, clone=True), vals, False, 0, plan)
            _check(deadline)
            if any(v is None or v < 0 for v in vals):
                raise ValueError("Invalid reconciled vector")
            result[action] = tuple(vals)
            plans[action] = plan
            if on_complete is not None:
                on_complete(result)
    except _Expired:
        stats["cutoff"] = 1
    if search is not None:
        stats.update(search.stats)
        if getattr(search, "votelog", None) is not None:
            stats["votelog"] = search.votelog
    stats.update(completed_roots=len(result), world_actions=worlds * len(result),
                 root_values=[(a, sum(vals)) for a, vals in result.items()])
    return result, stats, plans


def merge(plans):
    """One plan from the plans of several calls for the same root (blocks): the moves they all agree on, in order,
    with their worlds added; it ends at the first move they do not share. A call without a plan ends it at once."""
    if not plans or any(not p for p in plans):
        return []
    out = []
    for steps in zip(*plans):
        if len({s["move"] for s in steps}) != 1:
            break
        kinds = {s["kind"] for s in steps}
        screens = {s.get("screen") for s in steps}
        out.append(dict(move=steps[0]["move"], n=sum(s["n"] for s in steps),
                        kind="majority" if "majority" in kinds else "compared" if "compared" in kinds
                        else "unanimous" if "unanimous" in kinds else "agreed",
                        # the node's screen where every call recorded the same one; "" where they differ (it then
                        # equals no screen); None for an agreed step, which has none. Read only with reuse_strict.
                        screen=screens.pop() if len(screens) == 1 else ""))
    return out


def predict(base, move, steps, strict=False):
    """The public screen and pile size at the next real decision after MOVE in BASE (the scrubbed world of this
    decision), following forced moves as the runner does, and the plan's steps left there. A forced move the plan
    does not name ends the plan. Returns (screen or None when the game or the plan is over, pile size, steps).

    STRICT (reuse_strict): if a card was drawn on the way (the pile shrank or the turn changed), the plan is cut at
    its first step without a recorded screen: an "agreed" run says only that every world's line was the same list of
    moves, and after a draw the worlds no longer share a screen."""
    from info_search import public_screen
    w = base.clone()
    drew = False

    def step(a):
        nonlocal drew
        turn, pile = w.turn, len(w.deck.deck)
        w.step(a, observe=False)
        drew = drew or w.turn != turn or len(w.deck.deck) < pile

    step(tuple(move))
    steps = list(steps)
    while not w.finished:
        legal = [tuple(a) for a in w.legal_actions()]
        if len(legal) != 1:
            break
        if steps and steps[0]["move"] == legal[0]:
            steps.pop(0)
        else:
            steps = []
        step(legal[0])
    if strict and drew:
        cut = next((i for i, st in enumerate(steps) if st.get("screen") is None), len(steps))
        steps = steps[:cut]
    if w.finished or not steps:
        return None, 0, []
    return public_screen(w), len(w.deck.deck), steps

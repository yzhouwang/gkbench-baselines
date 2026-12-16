"""Reconcile native continuation proposals and record jointly executable public plans."""
from collections import Counter, defaultdict

from .core import TimedSearch, _check, _Expired, canonical_world
from .screen import public_screen
from .tree import search_class
from .worlds import make_worlds

PLAN_DEPTH = 12

class PlanSearch(TimedSearch):
    def collect(self, lines, results, log_inner=False, depth=0, plan=None):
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
                order = sorted(candidates)
                options = [self.after(group, action, clone=True) for action in order]
                children = max(options, key=lambda xs: sum(x.score for x in xs))
                k = next(i for i, option in enumerate(options) if option is children)
                step = dict(move=tuple(order[k]), n=len(group), kind="compared",
                            votes={tuple(a): c for a, c in counts.items()},
                            sums={tuple(a): sum(x.score for x in o) for a, o in zip(order, options)})
            if whole:
                step["screen"] = key
                plan.append(step)
            self.collect(children, results, log_inner, depth + 1, plan if whole else None)


def root_vectors(world, legal, actions, threads, deadline, seed, on_complete, *, timed_search=None):
    """Return one score per world and the shared continuation recorded for each completed root."""
    worlds = 8
    chosen = sorted(set(map(tuple, actions)))
    if not chosen or not set(chosen).issubset(legal):
        raise ValueError("Invalid candidate list")
    result: dict[tuple, tuple[int, ...]] = {}
    plans: dict[tuple, list] = {}
    stats = {"native_searches": 0, "completed_roots": 0, "selected_roots": len(chosen), "legal_roots": len(legal),
             "worlds": worlds, "world_actions": 0, "root_values": []}
    search = None
    try:
        _check(deadline)
        base = canonical_world(world.clone(), seed)
        if sorted(map(tuple, base.legal_actions())) != legal:
            raise ValueError("Masked actions differ")
        samples = make_worlds(base, seed, worlds)
        cls = search_class(PlanSearch) if deadline is None else (timed_search or PlanSearch)
        search = cls(threads, worlds, deadline)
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
                        kind="compared" if "compared" in kinds
                        else "unanimous" if "unanimous" in kinds else "agreed",
                        # Each block records the actual public key at a comparison.
                        screen=screens.pop() if len(screens) == 1 else ""))
    return out


def predict(base, move, steps):
    """The public screen and pile size at the next real decision after MOVE in BASE (the scrubbed world of this
    decision), following forced moves as the runner does, and the plan's steps left there. A forced move the plan
    does not name ends the plan. Returns (next public screen, pile size, remaining steps)."""
    w = base.clone()
    w.step(tuple(move), observe=False)
    steps = list(steps)
    while not w.finished:
        legal = [tuple(a) for a in w.legal_actions()]
        if len(legal) != 1:
            break
        if steps and steps[0]["move"] == legal[0]:
            steps.pop(0)
        else:
            steps = []
        w.step(legal[0], observe=False)
    if w.finished or not steps:
        return None, 0, []
    return public_screen(w), len(w.deck.deck), steps

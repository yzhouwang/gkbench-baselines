"""A search call without the reconciling step, or with it only while the worlds are together (PILOT.md addendum 5;
stage 2 of the frontier pilot, exploratory).

The frozen call (search.fan_root_vectors_p) searches every sampled world once after a candidate move and then
reconciles: wherever worlds show the same public screen they must play the same next move, and a world forced onto
a move its own line did not start with is searched again (a repair). On the tuned setting the reconciling step is
about 60 % of a call's CPU (frontier/results/recon.txt). Here:

  recon="none"   a candidate's score in a world is the world's own first search, nothing else
  recon="turn"   the frozen step while every unfinished world of the call shows one screen (the rest of the current
                 turn, until a draw separates them); a group that is only a part of the call's worlds keeps its
                 worlds' own lines

Nothing here reads or writes the decision cache (its key does not know the option), and neither is built together
with reuse, the majority rule or the line exchange (policy.check_params). search.py is not changed, so the cache's
namespace is the same as before.
"""
from __future__ import annotations

import time
from collections import Counter, defaultdict

_TURN_CLASS = None


def make_turn_class():
    from fbtune.search import make_search_class
    from shortlist_p3 import _check
    base = make_search_class()

    class TurnSearch(base):
        def collect(self, lines, results, log_inner, depth=0, whole=True):
            # perworld.WorldSearch.collect, plus WHOLE: the lines are every unfinished world of the call
            _check(self.deadline)
            if depth > 256:
                raise ValueError("Nonterminating public continuation")
            if len(lines) == 1 or all(x.path == lines[0].path for x in lines[1:]):
                for x in lines:
                    if results[x.world] is not None:
                        raise ValueError("Repeated terminal world")
                    results[x.world] = x.score
                return
            groups = defaultdict(list)
            alive = 0
            for x in lines:
                if x.session.finished:
                    if results[x.world] is not None:
                        raise ValueError("Repeated terminal world")
                    results[x.world] = x.score
                else:
                    alive += 1
                    groups[self.screen(x)].append(x)
            for group in groups.values():
                together = whole and len(group) == alive
                if not together or len(group) == 1 or all(x.path == group[0].path for x in group[1:]):
                    if not together and len(group) > 1:
                        self.stats["groups_left_alone"] += 1
                    for x in group:
                        if results[x.world] is not None:
                            raise ValueError("Repeated terminal world")
                        results[x.world] = x.score
                    continue
                counts = Counter(x.path[0] for x in group)
                self.stats["shared_decisions"] += 1
                self.stats["max_shared_depth"] = max(self.stats["max_shared_depth"], depth + 1)
                if len(counts) == 1:
                    children = self.after(group, group[0].path[0], clone=False)
                else:
                    self.stats["conflicting_decisions"] += 1
                    candidates = sorted(counts, key=lambda a: (-counts[a], a))[:2]
                    options = [self.after(group, a, clone=True) for a in sorted(candidates)]
                    children = max(options, key=lambda xs: sum(x.score for x in xs))
                self.collect(children, results, log_inner, depth + 1, True)

    return TurnSearch


def fan_root_vectors_nr(ctx, actions, threads, deadline, q, *, worlds, seed, on_complete=None):
    """search.fan_root_vectors_p with q["recon"] in ("none", "turn"); never cached."""
    global _TURN_CLASS
    from fbtune import search as SR
    from shortlist_p3 import _Expired, _check, canonical_world, decision_seed
    mode = q["recon"]
    if mode not in ("none", "turn"):
        raise ValueError("recon")
    if mode == "turn":
        if _TURN_CLASS is None:
            _TURN_CLASS = make_turn_class()
        cls = _TURN_CLASS
    else:
        if SR._SEARCH_CLASS is None:
            SR._SEARCH_CLASS = SR.make_search_class()
        cls = SR._SEARCH_CLASS
    legal = sorted(map(tuple, ctx.obs["legal"]))
    chosen = sorted(set(map(tuple, actions)))
    if not chosen or not set(chosen).issubset(legal):
        raise ValueError("Invalid candidate list")
    seed = decision_seed(ctx.obs) if seed is None else seed
    result: dict[tuple, tuple[int, ...]] = {}
    stats = {"native_searches": 0, "completed_roots": 0, "selected_roots": len(chosen), "legal_roots": len(legal),
             "worlds": worlds, "world_actions": 0, "root_values": []}
    search = None
    try:
        _check(deadline)
        base = canonical_world(ctx.worlds(1)[0], seed)
        if sorted(map(tuple, base.legal_actions())) != legal:
            raise ValueError("Masked actions differ")
        samples = SR.make_worlds_p(base, seed, worlds, q["prefix"], q["group"])
        search = cls(threads, worlds, deadline, q["transitions"], q["stabilization"], q["prior_scale"])
        for action in chosen:
            _check(deadline)
            vals = [None] * worlds
            lines = search.after(samples, action, clone=True)
            if mode == "none":
                for x in lines:
                    vals[x.world] = x.score
            else:
                search.collect(lines, vals, False)
            _check(deadline)
            if any(v is None or v < 0 for v in vals):
                raise ValueError("Invalid vector")
            result[action] = tuple(vals)
            if on_complete is not None:
                on_complete(result)
    except _Expired:
        stats["cutoff"] = 1
    if search is not None:
        stats.update(search.stats)
    stats.update(completed_roots=len(result), world_actions=worlds * len(result),
                 root_values=[(a, sum(vals)) for a, vals in result.items()])
    return result, stats

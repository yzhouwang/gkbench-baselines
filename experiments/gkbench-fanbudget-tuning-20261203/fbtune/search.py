"""The search of the parametrised FanBudget: sampled worlds, native search and one candidate-list call.

Everything here can change a search call's per-world scores, so the decision cache's namespace is this file's sha256
(plus the frozen sources'); the decision rules in policy.py can change without invalidating cached calls.
"""
from __future__ import annotations

import copy
import random
import time

# ---------------------------------------------------------------------------------------------- worlds

def make_worlds_p(canonical, seed, count, prefix, group):
    """scenario_policy.make_worlds(canonical, seed, "reverse", count) when prefix == 4 and group == 2."""
    from info_search import Line
    rng = random.Random(seed)
    if count % group:
        raise ValueError("world count must be a multiple of the group size")
    size = len(canonical.deck.deck)
    k = min(prefix, size)
    worlds = []
    for i in range(0, count, group):
        if group == 2:
            # frozen order of draws: state_a, order_a, state_b, order_b (order_b unused by "reverse")
            state_a, order_a, state_b, _order_b = [rng.getrandbits(32) for _ in range(4)]
            states = (state_a, state_b)
        else:
            state_a, order_a, state_b, state_c, state_d = [rng.getrandbits(32) for _ in range(5)]
            states = (state_a, state_b, state_c, state_d)
        perm = list(range(size))
        random.Random(order_a).shuffle(perm)
        rest = perm[k:]
        if group == 2:
            tails = (rest, rest[::-1])
        else:
            h = len(rest) // 2
            rot = rest[h:] + rest[:h]
            tails = (rest, rest[::-1], rot, rot[::-1])
        for j, (tail, state) in enumerate(zip(tails, states)):
            order = perm[:k] + tail
            child = canonical.clone()

            def reorder(view, order=order):
                pile = view.deck.deck
                pile[:] = [pile[x] for x in order]
            child.edit(reorder)
            child.deck.rng.state = state or 1
            worlds.append(Line(child, i + j))
    return worlds


# ---------------------------------------------------------------------------------------------- search

def scaled_table(table, scale):
    """A new prior table equal to TABLE with every weight times SCALE; TABLE is never written.

    Plan review P0-3 (2026-12-03): the UINet runtime's search memoises prior tables per process, keyed by (segment,
    battle seed, drinks held), and hands every caller the same objects; scaling them in place (this function's first
    version) would have changed every later search of the worker, the control's included. Found by
    fbtune/prior_probe.py before any tuning game; Step 0 played the control only (scale 1, which never wrote)."""
    import ctypes
    t0, arr0 = table
    t = type(t0)()
    ctypes.memmove(ctypes.addressof(t), ctypes.addressof(t0), ctypes.sizeof(t0))
    arr = (ctypes.c_double * len(arr0))(*(x * scale for x in arr0))
    t.card_w = ctypes.cast(arr, ctypes.POINTER(ctypes.c_double))
    for ph in range(4):
        t.end_w[ph] = t0.end_w[ph] * scale
    for k in range(t0.n_drink_keys):
        for ph in range(4):
            t.drink_w[k][ph] = t0.drink_w[k][ph] * scale
        for left in range(16):
            t.drink_wt[k][left] = t0.drink_wt[k][left] * scale     # NaN stays NaN (the core then falls back)
    return t, arr


def round_search_p(search, child, prior, scale):
    """fast_search._round_search, with the prior table scaled (scale 1: the frozen function itself)."""
    from fast_search import _prepare_lock, _round_search
    if scale == 1.0:
        return _round_search(search, child, prior)
    native = child.search_tables()
    try:
        with _prepare_lock:
            if scale == 0:
                table = search.prior_table(child, None, native)
            else:
                table = scaled_table(search.prior_table(child, prior, native), scale)
    finally:
        native.free()
    worker = copy.copy(search)
    worker._cache = None
    worker.prior_table = lambda *args: table
    worker.root_prior_table = worker.prior_table
    return worker


def native_line_p(worker, line, prior, transitions, stabilization):
    """info_search.native_line with the transition budget and stabilization as arguments."""
    session = line.session
    path, stats = worker.policy_search(session, transitions=transitions, seed=182 + line.world,
                                       prior=prior, stabilization=stabilization)
    if stats["status"] == 0 and path:
        return tuple(path), int(stats["best_score"]), 0
    from <engine package>.scenario.exam_session import greedy_policy
    child = session.clone()
    moves = []
    while not child.finished:
        chosen = greedy_policy(child, list(child.deck.hand))
        action = ("end",) if chosen is None else ("play", int(chosen))
        moves.append(action)
        child.step(action, observe=False)
    return tuple(moves), int(child.state.score), 1


def make_search_class():
    from perworld import WorldSearch
    from shortlist_p3 import _check

    class ParamWorldSearch(WorldSearch):
        """perworld.WorldSearch whose complete() uses the parametrised native line (_TimedSearch + Search)."""

        def __init__(self, threads, worlds, deadline, transitions, stabilization, prior_scale):
            super().__init__(threads, worlds, deadline)
            self.transitions, self.stabilization, self.prior_scale = transitions, stabilization, prior_scale

        def _complete(self, lines):                                     # info_search.Search.complete
            pending = []
            for line in lines:
                if line.session.finished:
                    line.score = int(line.session.state.score)
                    continue
                drinks = tuple(line.session.drinks)
                if drinks not in self.rounds:
                    self.rounds[drinks] = round_search_p(self.native, line.session, self.prior, self.prior_scale)
                job = self.pool.submit(native_line_p, self.rounds[drinks], line, self.prior, self.transitions,
                                       self.stabilization)
                pending.append((line, job))
            self.stats["native_searches"] += len(pending)
            for line, job in pending:
                line.path, line.score, fallback = job.result()
                self.stats["search_fallbacks"] += fallback

        def complete(self, lines):                                      # shortlist_p3._TimedSearch.complete
            _check(self.deadline)
            if self.deadline is None or self.deadline - time.monotonic() > 1.0:
                self._complete(lines)
            else:
                for offset in range(0, len(lines), self.threads):
                    _check(self.deadline)
                    self._complete(lines[offset:offset + self.threads])
            _check(self.deadline)

    return ParamWorldSearch


_SEARCH_CLASS = None


def fan_root_vectors_p(ctx, actions, threads, deadline, q, *, worlds, seed, on_complete=None, cache=None):
    """fusion_policy.fan_root_vectors (mode "reverse", log_inner False) with the parametrised worlds and search.

    CACHE (optional, fbtune.cache.DecisionCache) returns a stored result for identical inputs instead of searching."""
    global _SEARCH_CLASS
    from shortlist_p3 import _Expired, _check, canonical_world, decision_seed
    if _SEARCH_CLASS is None:
        _SEARCH_CLASS = make_search_class()
    legal = sorted(map(tuple, ctx.obs["legal"]))
    chosen = sorted(set(map(tuple, actions)))
    if not chosen or not set(chosen).issubset(legal):
        raise ValueError("Invalid candidate list")
    seed = decision_seed(ctx.obs) if seed is None else seed
    if cache is not None and deadline is None:
        hit = cache.get(ctx, chosen, worlds, seed, q)
        if hit is not None:
            result, stats = hit
            done = {}
            for action in chosen:
                done[action] = result[action]
                if on_complete is not None:
                    on_complete(dict(done))
            return result, stats
    result: dict[tuple, tuple[int, ...]] = {}
    stats = {"native_searches": 0, "completed_roots": 0, "selected_roots": len(chosen), "legal_roots": len(legal),
             "worlds": worlds, "world_actions": 0, "root_values": []}
    search = None
    t_cpu = time.process_time()
    try:
        _check(deadline)
        base = canonical_world(ctx.worlds(1)[0], seed)
        if sorted(map(tuple, base.legal_actions())) != legal:
            raise ValueError("Masked actions differ")
        samples = make_worlds_p(base, seed, worlds, q["prefix"], q["group"])
        search = _SEARCH_CLASS(threads, worlds, deadline, q["transitions"], q["stabilization"], q["prior_scale"])
        for action in chosen:
            _check(deadline)
            vals = [None] * worlds
            search.collect(search.after(samples, action, clone=True), vals, False)
            _check(deadline)
            if any(v is None or v < 0 for v in vals):
                raise ValueError("Invalid reconciled vector")
            result[action] = tuple(vals)
            if on_complete is not None:
                on_complete(result)
    except _Expired:
        stats["cutoff"] = 1
    if search is not None:
        stats.update(search.stats)
    stats.update(completed_roots=len(result), world_actions=worlds * len(result),
                 root_values=[(a, sum(vals)) for a, vals in result.items()])
    if cache is not None and deadline is None and len(result) == len(chosen) and not stats.get("cutoff"):
        cache.put(ctx, chosen, worlds, seed, q, result, stats, time.process_time() - t_cpu)
    return result, stats



"""Line transplant (frontier follow-up, FRONTIER.md 4.7): the candidates of one call share what their searches found.

The luck audit found that more than half of the variance of a comparison between two moves is the kernel's own luck,
uncorrelated between the candidates: in one world the search under one move happens on a good line, the search under
the other does not. Here, after every candidate has had its first search in a world, the line found under each other
candidate is replayed under this one (cards named by their identity, turns kept aligned, moves that are not legal
skipped, a greedy finish if the line runs out), once as it is and once with the other candidate's own first move
played in front; the world keeps the best of its own line and the replayed ones. A replayed line is a real line of
that world from that state, so every kept score is still one the world reaches; the reconciling step then runs from
the kept lines exactly as before.

Nothing here reads or writes a decision cache, and nothing here is used unless a setting says transplant=1.
"""
from __future__ import annotations

import time

_TP_CLASS = None


def ident(session, act):
    """What a move plays, in terms that survive a change of hand positions."""
    if act[0] == "play":
        return session.deck.hand[act[1]]["guid"]
    if act[0] == "drink":
        return repr(session.drinks[act[1]])
    return None


def annotate(session, path):
    """[(turn, kind, identity)] of PATH from SESSION, and the score it ends with (None if it does not end)."""
    s = session.clone()
    out = []
    for act in path:
        act = tuple(act)
        out.append((int(s.turn), act[0], ident(s, act)))
        s.step(act, observe=False)
    return out, (int(s.state.score) if s.finished else None)


def replay(session, ann, greedy, first=None):
    """Play the annotated line on a clone of SESSION (FIRST: a (kind, identity) to play before it, if legal). Returns
    the score, the moves made (a path of SESSION to the end), and how many of the line's moves were played, skipped
    and added at the end."""
    s = session.clone()
    made, used, skipped = [], 0, 0

    def do(act):
        s.step(act, observe=False)
        made.append(act)

    def find(kind, g):
        if kind == "play":
            for i, c in enumerate(s.deck.hand):
                if c["guid"] == g:
                    return ("play", i)
        elif kind == "drink":
            for i, d in enumerate(s.drinks):
                if repr(d) == g:
                    return ("drink", i)
        return None

    def can_end():
        return ("end",) in set(map(tuple, s.legal_actions()))

    if first is not None and not s.finished:
        act = find(*first)
        if act is not None and act in set(map(tuple, s.legal_actions())):
            do(act)
    for turn, kind, g in ann:
        if s.finished:
            break
        while not s.finished and int(s.turn) < turn and can_end():
            do(("end",))
        if s.finished or int(s.turn) < turn:
            break
        if int(s.turn) > turn:
            skipped += 1
            continue
        if kind == "end":
            if not can_end():
                break
            do(("end",))
            used += 1
            continue
        act = find(kind, g)
        if act is not None and act in set(map(tuple, s.legal_actions())):
            do(act)
            used += 1
        else:
            skipped += 1
    added = 0
    while not s.finished:
        chosen = greedy(s, list(s.deck.hand))
        do(("end",) if chosen is None else ("play", int(chosen)))
        added += 1
    return int(s.state.score), tuple(made), used, skipped, added


def improve(lines, rid, greedy, stats=None):
    """LINES: {root: [Line a world]} after the first searches; RID: {root: (kind, identity)}. Replaces, in place, the
    path and score of every line that a replayed line of another root beats. Donors are the lines as searched."""
    roots = list(lines)
    ann = {a: [None if x.session.finished else annotate(x.session, x.path)[0] for x in lines[a]] for a in roots}
    new = []
    for a in roots:
        for w, x in enumerate(lines[a]):
            if x.session.finished:
                continue
            best = None
            for b in roots:
                if b == a or ann[b][w] is None:
                    continue
                for first in (None, rid[b]):
                    score, path = replay(x.session, ann[b][w], greedy, first=first)[:2]
                    if stats is not None:
                        stats["transplants"] = stats.get("transplants", 0) + 1
                    if score > x.score and (best is None or score > best[0]):
                        best = (score, path)
            if best is not None:
                new.append((x, best))
    for x, (score, path) in new:
        x.path, x.score = path, score
    if stats is not None:
        stats["transplant_kept"] = stats.get("transplant_kept", 0) + len(new)


def fan_root_vectors_tp(ctx, actions, threads, deadline, q, *, worlds, seed, on_complete=None):
    """search.fan_root_vectors_p without a cache, with the transplant between the first searches and the reconciling
    step. With one candidate it is the same computation as fan_root_vectors_p."""
    global _TP_CLASS
    from fbtune.search import make_search_class, make_worlds_p
    from shortlist_p3 import _Expired, _check, canonical_world, decision_seed
    from <engine package>.scenario.exam_session import greedy_policy
    if _TP_CLASS is None:
        _TP_CLASS = make_search_class()
    legal = sorted(map(tuple, ctx.obs["legal"]))
    chosen = sorted(set(map(tuple, actions)))
    if not chosen or not set(chosen).issubset(legal):
        raise ValueError("Invalid candidate list")
    seed = decision_seed(ctx.obs) if seed is None else seed
    result: dict[tuple, tuple[int, ...]] = {}
    stats = {"native_searches": 0, "completed_roots": 0, "selected_roots": len(chosen), "legal_roots": len(legal),
             "worlds": worlds, "world_actions": 0, "root_values": [], "transplants": 0, "transplant_kept": 0}
    search = None
    try:
        _check(deadline)
        base = canonical_world(ctx.worlds(1)[0], seed)
        if sorted(map(tuple, base.legal_actions())) != legal:
            raise ValueError("Masked actions differ")
        samples = make_worlds_p(base, seed, worlds, q["prefix"], q["group"])
        search = _TP_CLASS(threads, worlds, deadline, q["transitions"], q["stabilization"], q["prior_scale"])
        rid = {a: (a[0], ident(base, a)) for a in chosen}
        lines = {}
        for action in chosen:
            _check(deadline)
            lines[action] = search.after(samples, action, clone=True)
        if len(chosen) > 1:
            t = time.process_time()
            improve(lines, rid, greedy_policy, stats)
            stats["transplant_cpu"] = time.process_time() - t
        for action in chosen:
            _check(deadline)
            vals = [None] * worlds
            search.collect(lines[action], vals, False)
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
    return result, stats

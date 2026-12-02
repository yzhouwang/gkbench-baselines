"""P3 with a common continuation action for each sampled public observation history.

Frozen December 2026 implementation of ``ghl-p3-public-history`` (Public-History P3).
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from gkbench.algos.base import Decision
from ghl_p3 import P3, _pool, _prepare_lock, _round_search, canonical_world, decision_seed


@dataclass
class Line:
    session: object
    world: int
    path: tuple = ()
    score: int = 0


def public_screen(session):
    """Full GKBench UI projection, omitting fields invariant inside a sibling group.

    The parent observation includes the prior public hand and the common action.
    Thus played-this-turn is uniquely determined by the new turn; fixed exam
    context and decision index also cannot differ between siblings.
    """
    from uinet.uiobs import from_session
    screen = from_session(session, {}, ())
    return json.dumps(screen, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def native_line(worker, line, prior):
    session = line.session
    path, stats = worker.policy_search(session, transitions=10_000, seed=182 + line.world,
                                       prior=prior, stabilization=3)
    if stats["status"] == 0 and path:
        return tuple(path), int(stats["best_score"]), 0
    # Preserve P3's fallback, including its actual route for consensus checks.
    from GakumasCLI.scenario.exam_session import greedy_policy
    child = session.clone()
    moves = []
    while not child.finished:
        chosen = greedy_policy(child, list(child.deck.hand))
        action = ("end",) if chosen is None else ("play", int(chosen))
        moves.append(action)
        child.step(action, observe=False)
    return tuple(moves), int(child.state.score), 1


class Search:
    def __init__(self, threads, worlds):
        from uinet import engine
        from uinet.teacher import search
        with _prepare_lock:
            self.native, self.prior = search(), engine.prior()
        self.pool = _pool(threads)
        self.rounds = {}
        self.worlds = worlds
        self.stats = Counter()

    def complete(self, lines):
        """Generate separate perfect-information proposals; only reconcile() accepts moves."""
        pending = []
        for line in lines:
            if line.session.finished:
                line.score = int(line.session.state.score)
                continue
            drinks = tuple(line.session.drinks)
            if drinks not in self.rounds:
                self.rounds[drinks] = _round_search(self.native, line.session, self.prior)
            job = self.pool.submit(native_line, self.rounds[drinks], line, self.prior)
            pending.append((line, job))
        self.stats["native_searches"] += len(pending)
        for line, job in pending:
            line.path, line.score, fallback = job.result()
            self.stats["search_fallbacks"] += fallback

    def after(self, lines, action, *, clone):
        """Advance the common action and repair the plans that proposed another move."""
        children = []
        repair = []
        for line in lines:
            session = line.session.clone() if clone else line.session
            session.step(action, observe=False)
            child = Line(session, line.world)
            if session.finished:
                child.score = int(session.state.score)
            elif line.path and line.path[0] == action:
                child.path, child.score = line.path[1:], line.score
                if not child.path:
                    raise ValueError("Native proposal exhausted before terminal state")
            else:
                repair.append(child)
            children.append(child)
        self.complete(repair)
        return children

    def screen(self, line):
        return public_screen(line.session)

    def reconcile(self, lines, depth=0):
        """Sum terminal values reachable by one policy on this finite set of worlds."""
        if depth > 256:
            raise ValueError("Nonterminating simulated game")
        # One shared remaining sequence forms a feasible policy regardless of the
        # future observations. A singleton can follow its proposed route freely.
        if len(lines) == 1 or all(line.path == lines[0].path for line in lines[1:]):
            return sum(line.score for line in lines)

        groups = defaultdict(list)
        total = 0
        for line in lines:
            if line.session.finished:
                total += line.score
            else:
                groups[self.screen(line)].append(line)
        for group in groups.values():
            if len(group) == 1 or all(line.path == group[0].path for line in group[1:]):
                total += sum(line.score for line in group)
                continue
            proposal_counts = Counter(line.path[0] for line in group)
            self.stats["shared_decisions"] += 1
            self.stats["max_shared_depth"] = max(self.stats["max_shared_depth"], depth + 1)
            if len(proposal_counts) == 1:
                children = self.after(group, group[0].path[0], clone=False)
            else:
                self.stats["conflicting_decisions"] += 1
                # Compare the two most-supported actions. Every member contributes
                # one score for each candidate, even if it proposed another move.
                # Deterministic action order decides ties in support and mean score.
                candidates = sorted(proposal_counts, key=lambda a: (-proposal_counts[a], a))[:2]
                alternatives = [(act, self.after(group, act, clone=True)) for act in sorted(candidates)]
                _, children = max(alternatives, key=lambda pair: sum(x.score for x in pair[1]))
            # Subsequent decisions remain constrained inside each history branch.
            # Worlds in different branches never merge if their observations later converge.
            total += self.reconcile(children, depth + 1)
        return total


class InfoP3(P3):
    name = "ghl-p3-public-history"
    title = "同观测一致搜索 / Public-History P3"
    about = {"family": name, "family_name": title, "sees": "screen",
             "summary": "公开观测历史相同的模拟牌局共用下一步。 / Simulated deals with identical public histories share a move."}

    def decide(self, ctx):
        from uinet.teacher import Teacher
        legal = sorted(tuple(a) for a in ctx.obs["legal"])
        if not legal or any(a[0] not in ("play", "drink", "end") for a in legal):
            raise ValueError(f"Unsupported legal actions {legal!r}")
        if len(legal) == 1:
            return Decision(legal[0], {"forced": True})
        seed = decision_seed(ctx.obs)
        canonical = canonical_world(ctx.worlds(1)[0], seed)
        if sorted(tuple(a) for a in canonical.legal_actions()) != legal:
            raise ValueError("Screen and scrubbed world legal actions differ")
        search = Search(self.threads, self.worlds)
        rng = random.Random(seed)
        teacher = Teacher(worlds=self.worlds, transitions=10_000, mode="ui")
        worlds = [Line(teacher._world(canonical, rng.getrandbits(32) or 1, rng.getrandbits(32)), k)
                  for k in range(self.worlds)]
        values = []
        for action in legal:
            children = search.after(worlds, action, clone=True)
            values.append(search.reconcile(children))
        best = max(range(len(legal)), key=values.__getitem__)
        return Decision(legal[best], {"worlds": self.worlds, "world_actions": self.worlds * len(legal),
                                     **search.stats})

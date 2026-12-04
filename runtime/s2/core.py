"""Shared native continuations from Public-History P3, with deterministic world/seed ordering."""
import copy
import hashlib
import json
import random
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache

from .screen import public_screen

_prepare_lock = threading.Lock()


@lru_cache(maxsize=4)
def _pool(threads):
    return ThreadPoolExecutor(max_workers=threads, thread_name_prefix="p3-world")


def _round_search(search, child, prior):
    # Build the teacher's prior tables in its original action/world order. They
    # can populate a mutable feature cache. The native workers read the frozen
    # table and never change the shared NativeSearch's single-root cache.
    native = child.search_tables()
    try:
        with _prepare_lock:
            table = search.prior_table(child, prior, native)
    finally:
        native.free()
    worker = copy.copy(search)
    worker._cache = None
    worker.prior_table = lambda *args: table
    worker.root_prior_table = worker.prior_table
    return worker


def decision_seed(obs):
    """Identify the public decision without any dependence on the hidden deal."""
    encoded = json.dumps(obs, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    digest = hashlib.sha256(("gkbench-p3-v1:" + encoded).encode()).digest()
    return int.from_bytes(digest[:8], "big")


def canonical_world(session, seed):
    """Restore GHL's pre-sampling order on a judge-supplied randomized world."""
    def order(card):
        number = card["number"]
        return isinstance(number, str), str(number).zfill(12)

    session.edit(lambda view: view.deck.deck.sort(key=order))
    session.deck.rng.state = random.Random(seed ^ 0x9E3779B97F4A7C15).getrandbits(32) or 1
    return session


@dataclass
class Line:
    session: object
    world: int
    path: tuple = ()
    score: int = 0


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


class _Expired(Exception):
    pass


def _check(deadline):
    if deadline is not None and time.monotonic() >= deadline:
        raise _Expired()


class TimedSearch(Search):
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

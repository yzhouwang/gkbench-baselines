"""Screen-only P3 exam search adapter for GKBench (P3 and P3-E64).

Frozen December 2026 implementation: ``fast_search.py`` (shared sampled worlds, parallel
native GNRPA searches) and ``policy.py`` (the GKBench adapter) of the local P3 study, merged
into one module. Behaviour, seeds and ordering are unchanged.
"""

from __future__ import annotations

import copy
import hashlib
import json
import random
import threading
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

from gkbench.algos.base import Algorithm, Decision

_prepare_lock = threading.Lock()


@lru_cache(maxsize=4)
def _pool(threads):
    return ThreadPoolExecutor(max_workers=threads, thread_name_prefix="p3-world")


def _run_search(search, child, k, prior):
    # NativeSearch makes a private native core copy of child for this call.
    _, stats = search.policy_search(
        child, transitions=10_000, seed=182 + k, prior=prior, stabilization=3
    )
    if stats["status"]:
        return None
    return max(int(stats["best_score"]), int(child.state.score))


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


def values(session, seed, legal, threads=4, worlds=16):
    """Score each action on the same worlds as Teacher.values, in the same order."""
    from uinet import engine
    from uinet.teacher import Teacher, _greedy_value, search

    if threads < 1 or worlds < 1:
        raise ValueError("threads and worlds must be positive")
    if not getattr(session, "native", False) or getattr(session, "shadow", None) is not None:
        raise ValueError("P3 parallel search requires a native session without a shadow")
    with _prepare_lock:
        reference = search()
        prior = engine.prior()
    rng = random.Random(seed)
    teacher = Teacher(worlds=worlds, transitions=10_000, mode="ui")
    possible = [
        teacher._world(session, rng.getrandbits(32) or 1, rng.getrandbits(32))
        for _ in range(worlds)
    ]
    matrix = [[None] * worlds for _ in legal]
    pending = []
    by_drinks = {}
    pool = _pool(threads)
    for i, action in enumerate(legal):
        for k, world in enumerate(possible):
            child = world.clone()
            child.step(tuple(action), observe=False)
            if child.finished:
                matrix[i][k] = int(child.state.score)
                continue
            # Within this decision the master, round, prior, and fake seed are
            # fixed. The remaining key of the teacher's cache is drinks held.
            drinks = tuple(child.drinks)
            if drinks not in by_drinks:
                by_drinks[drinks] = _round_search(reference, child, prior)
            future = pool.submit(_run_search, by_drinks[drinks], child, k, prior)
            pending.append((i, k, child, future))
    fallbacks = 0
    for i, k, child, future in pending:
        score = future.result()
        if score is None:
            fallbacks += 1
            score = _greedy_value(child)
        matrix[i][k] = score
    return matrix, fallbacks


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


class P3(Algorithm):
    name = "ghl-p3"
    title = "P3 多牌序路线搜索 / P3 Multi-World Route Search"
    needs_gkms = True
    worlds = 16
    about = {
        "family": "ghl-p3",
        "family_name": title,
        "sees": "screen",
        "summary": "从公开局面采样 16 个可能牌序，搜索每个动作的终局得分。 / Search 16 possible deals per legal move.",
        "detail": [
            "使用 GKBench 的已重随机化局面。每种合法动作在相同的 16 个采样牌序中各走一步，"
            "用 GKMS 原生 GNRPA 和官方学习先验各搜索 10,000 次状态转移，按平均终局分选动作。",
            "GHL's P3 uses the GKMSProject native GNRPA teacher and its learned prior. Each candidate plays first in "
            "the same 16 screen-consistent worlds. Every continuation gets 10,000 transitions and stabilization 3. "
            "Selection uses mean final score. Refused native searches use the teacher's greedy continuation.",
        ],
        "links": [{"title": "P3 方法 / Research method", "url":
                   "https://github.com/yzhouwang/gakumas-headless-lab/blob/4e6b5b11dc0562b9e51451339b4816de91ecdc3c/docs/integration/BATTLE_BAKEOFF.md"}],
    }

    def __init__(self, threads=4):
        self.threads = int(threads)
        if self.threads < 1:
            raise ValueError("threads must be positive")
        super().__init__(threads=self.threads, worlds=self.worlds, transitions=10000, stabilization=3)
        self.warmup()

    def warmup(self):
        from gkbench import engine
        engine.setup()
        engine.master()
        engine.native()
        engine.prior()

    def decide(self, ctx):
        legal = sorted(tuple(a) for a in ctx.obs["legal"])
        if not legal or any(a[0] not in ("play", "drink", "end") for a in legal):
            # P3 uses the engine's built-in picker inside step(). Its search has
            # no policy for an externally exposed pending picker.
            raise ValueError(f"P3 cannot search decision with legal actions {legal!r}")
        if len(legal) == 1:
            return Decision(legal[0], {"forced": True})
        seed = decision_seed(ctx.obs)
        world = canonical_world(ctx.worlds(1)[0], seed)
        if sorted(tuple(a) for a in world.legal_actions()) != legal:
            raise ValueError("Imported GKBench world and public screen disagree on legal actions")
        matrix, fallbacks = values(world, seed, legal, threads=self.threads, worlds=self.worlds)
        if len(matrix) != len(legal) or any(len(row) != self.worlds for row in matrix):
            raise ValueError("Search did not return the complete action-by-world matrix")
        totals = [sum(row) for row in matrix]
        index = max(range(len(legal)), key=totals.__getitem__)
        return Decision(legal[index], {"worlds": self.worlds, "search_fallbacks": fallbacks})


class P3E64(P3):
    name = "ghl-p3t-e64"
    title = "P3t-E64 考试路线搜索 / P3t-E64 Exam Route Search"
    worlds = 64
    about = {
        "family": "ghl-p3t-e64",
        "family_name": title,
        "sees": "screen",
        "summary": "从公开局面采样 64 个可能牌序，搜索每个动作的终局得分。 / Search 64 possible deals per legal move.",
        "detail": [
            "P3t-E64 的考试策略在 64 个相同的采样世界逐个比较合法动作。"
            "每个动作和世界用 GKMS 原生 GNRPA、官方学习先验和 10,000 次状态转移搜索，取平均终局分最高的动作。",
            "Exam policy of GHL's P3t-E64. It uses the same screen-only GNRPA continuations, learned prior, "
            "stabilization, refusal fallback and mean-score rule as P3, with 64 sampled worlds at each exam decision.",
        ],
        "links": [{"title": "P3t-E64 方法 / Research method", "url":
                   "https://github.com/yzhouwang/gakumas-headless-lab/blob/b72f1a5cca2f053c4b460ae290bd412cc90da765/docs/integration/ANOMALY_E64.md"}],
    }

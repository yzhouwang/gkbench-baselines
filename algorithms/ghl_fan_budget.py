"""FanBudget (``ghl-fan-entropy-allocation``): shared-prefix reverse Neural Top-Two with entropy allocation.

Frozen December 2026 implementation. UINet 2.1 shortlists two moves from the screen (three when the
decision is high-entropy and banked budget allows). Candidates are searched with native GNRPA on paired
worlds that share the next four draws and reverse the rest of the pile (``make_worlds`` mode ``reverse``).
Low-entropy decisions stop after 4+4 worlds when both blocks agree; the saved budget buys 24 or 32 worlds
on high-entropy decisions, where an empirical-Bayes shrinkage guards the third candidate.

Merged from the local study files ``scenarios/scenario_policy.py`` (``make_worlds``),
``estimators/perworld.py`` (``WorldSearch``), ``estimators/policies.py`` (``rule_scores``) and
``fusion/fusion_policy.py`` / ``hosted/hosted_algos.py`` (``FanBudget``). Behaviour, seeds and ordering
are unchanged.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import random
import statistics
import sys
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ghl_neural_top_two import Decision, _Expired, _TimedSearch, _check
from ghl_p3 import P3, canonical_world, decision_seed
from ghl_public_history_p3 import Line
from ghl_uinet_prior import PublicPolicy

WEIGHTS_PATH = ROOT / "ghl_fan_weights.json"
EARLY_STOP_DOMAIN_2 = 0x369DEA0F31A53F85
REMAINDER_DOMAIN = 0xC92F64C42AE35DE3
ALPHA = 2.0


def load_weights(key: str) -> dict:
    return json.loads(WEIGHTS_PATH.read_text())[key]


def make_worlds(canonical, seed, mode, count=16):
    """Sample ``count`` worlds: ``iid``, or paired ``reverse`` / ``independent_tail`` fans."""
    from uinet.teacher import Teacher
    rng = random.Random(seed)
    teacher = Teacher(worlds=count, transitions=10_000, mode="ui")
    if mode == "iid":
        return [Line(teacher._world(canonical, rng.getrandbits(32) or 1, rng.getrandbits(32)), i)
                for i in range(count)]
    if mode not in ("reverse", "independent_tail") or count % 2:
        raise ValueError("Unknown scenario fan or odd world count")
    # Use the same first member, prefix and RNG states for the two paired arms.
    # The oracle SDK's draw pile is an unordered multiset on screen. Core draws index zero.
    size = len(canonical.deck.deck)
    k = min(4, size)
    worlds = []
    for i in range(0, count, 2):
        state_a, order_a, state_b, order_b = [rng.getrandbits(32) for _ in range(4)]
        perm = list(range(size))
        random.Random(order_a).shuffle(perm)
        rest = perm[k:]
        if mode == "reverse":
            rest.reverse()
        else:
            random.Random(order_b).shuffle(rest)
        for idx, order, state in ((i, perm, state_a), (i + 1, perm[:k] + rest, state_b)):
            child = canonical.clone()
            def reorder(view):
                pile = view.deck.deck
                pile[:] = [pile[j] for j in order]
            child.edit(reorder)
            child.deck.rng.state = state or 1
            worlds.append(Line(child, idx))
    return worlds


class WorldSearch(_TimedSearch):
    def collect(self, lines, results, log_inner, depth=0):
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
        for x in lines:
            if x.session.finished:
                if results[x.world] is not None:
                    raise ValueError("Repeated terminal world")
                results[x.world] = x.score
            else:
                groups[self.screen(x)].append(x)
        for group in groups.values():
            if len(group) == 1 or all(x.path == group[0].path for x in group[1:]):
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
                if log_inner:
                    children = max(options, key=lambda xs: sum(math.log1p(x.score) for x in xs))
                else:
                    children = max(options, key=lambda xs: sum(x.score for x in xs))
            self.collect(children, results, log_inner, depth + 1)


def root_vectors(ctx, actions, threads, deadline, *, worlds=16, seed=None, log_inner=False, on_complete=None):
    """World index is paired across actions; each completed action is an entire reconciliation."""
    from uinet.teacher import Teacher
    legal = sorted(map(tuple, ctx.obs["legal"]))
    chosen = sorted(set(map(tuple, actions)))
    if not chosen or not set(chosen).issubset(legal):
        raise ValueError("Invalid candidate list")
    seed = decision_seed(ctx.obs) if seed is None else seed
    result = {}
    stats = {"native_searches": 0, "completed_roots": 0, "selected_roots": len(chosen), "legal_roots": len(legal),
             "worlds": worlds, "world_actions": 0, "root_values": []}
    search = None
    try:
        _check(deadline)
        base = canonical_world(ctx.worlds(1)[0], seed)
        if sorted(map(tuple, base.legal_actions())) != legal:
            raise ValueError("Masked actions differ")
        teacher = Teacher(worlds=worlds, transitions=10_000, mode="ui")
        rng = random.Random(seed)
        samples = [Line(teacher._world(base, rng.getrandbits(32) or 1, rng.getrandbits(32)), i) for i in range(worlds)]
        search = WorldSearch(threads, worlds, deadline)
        for action in chosen:
            _check(deadline)
            vals = [None] * worlds
            search.collect(search.after(samples, action, clone=True), vals, log_inner)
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


def catoni(d, alpha=ALPHA):
    lo, hi = min(d), max(d)
    for _ in range(32):
        mid = (lo + hi) / 2
        t = [alpha * (v - mid) for v in d]
        score = sum(math.copysign(math.log1p(abs(x) + x * x / 2), x) for x in t)
        if score > 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def rule_scores(vectors, logits, mode, weights=None):
    if not vectors:
        return {}
    base = min(vectors, key=lambda a: (-logits[a], a))
    result = {}
    for a, vals in vectors.items():
        if mode == "arithmetic":
            result[a] = sum(vals)
            continue
        d = [math.log1p(v) - math.log1p(b) for v, b in zip(vals, vectors[base])]
        estimate = catoni(d) if "catoni" in mode else statistics.mean(d)
        if mode.startswith("eb"):
            estimate = weights["lambda"] * estimate + (1 - weights["lambda"]) * weights["gamma"] * (logits[a] - logits[base])
        result[a] = estimate
    return result


def fan_root_vectors(
    ctx,
    actions,
    threads,
    deadline,
    *,
    worlds: int = 16,
    seed: int | None = None,
    mode: str = "reverse",
    log_inner: bool = False,
    on_complete=None,
):
    """Evaluate candidate root actions over shared sampled worlds and return per-world scores."""
    legal = sorted(map(tuple, ctx.obs["legal"]))
    chosen = sorted(set(map(tuple, actions)))
    if not chosen or not set(chosen).issubset(legal):
        raise ValueError("Invalid candidate list")
    seed = decision_seed(ctx.obs) if seed is None else seed
    result: dict[tuple, tuple[int, ...]] = {}
    stats = {
        "native_searches": 0,
        "completed_roots": 0,
        "selected_roots": len(chosen),
        "legal_roots": len(legal),
        "worlds": worlds,
        "world_actions": 0,
        "root_values": [],
    }
    search = None
    try:
        _check(deadline)
        base = canonical_world(ctx.worlds(1)[0], seed)
        if sorted(map(tuple, base.legal_actions())) != legal:
            raise ValueError("Masked actions differ")
        samples = make_worlds(base, seed, mode, count=worlds)
        search = WorldSearch(threads, worlds, deadline)
        for action in chosen:
            _check(deadline)
            vals = [None] * worlds
            search.collect(search.after(samples, action, clone=True), vals, log_inner)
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
    stats.update(
        completed_roots=len(result),
        world_actions=worlds * len(result),
        root_values=[(a, sum(vals)) for a, vals in result.items()],
    )
    return result, stats


class _FanAllocatedBase(P3):
    mode = "reverse"
    log_inner = False
    estimator_mode = "arithmetic"
    weight_key = "log_mean"
    always_regularize = False

    def __init__(self, threads: int = 2):
        super().__init__(threads=threads)
        self.net = PublicPolicy(threads=threads)
        self.weights = load_weights(self.weight_key)
        self.bank = 0

    def begin(self, ctx):
        self.bank = 0

    def propose(self, obs, legal):
        p = self.net.probabilities(obs)
        chosen = sorted(range(len(p)), key=lambda i: (-p[i], legal[i]))[:3]
        return [legal[i] for i in chosen], dict(zip(legal, map(float, p)))

    def decide(self, ctx):
        legal = list(map(tuple, ctx.obs["legal"]))
        if len(legal) == 1:
            return Decision(legal[0], dict(forced=True, native_searches=0, world_actions=0))
        menu, p = self.propose(ctx.obs, legal)
        neff = math.exp(-sum(v * math.log(v) for v in p.values() if v > 0))
        logits = {a: math.log(max(v, 1e-30)) for a, v in p.items()}
        available = self.bank + 32
        meta = dict(
            initial_credit=self.bank,
            neff=neff,
            native_searches=0,
            world_actions=0,
            cutoff=0,
            early_stop=0,
            sampling_mode=self.mode,
            estimator_mode=self.estimator_mode,
        )
        record = getattr(ctx, "record_incumbent", None)
        choice = menu[0]
        if record:
            record(choice)
        deadline = getattr(ctx, "deadline", None)
        if deadline is None and getattr(ctx, "budget", 0):
            deadline = time.monotonic() + ctx.budget
        if deadline is not None:
            deadline -= 0.12
        block_count = 0
        totals: dict[tuple, tuple[int, ...]] = {}
        world = ctx.worlds(1)[0]
        wrapped = SimpleNamespace(obs=ctx.obs, worlds=lambda n: [world.clone()] if n == 1 else [])

        def evaluate(roots, w, subseed, regularize=False):
            nonlocal block_count, choice

            def incumbent(vectors):
                nonlocal choice
                if len(vectors) != len(roots):
                    return
                allvals = {a: tuple(totals.get(a, ())) + v for a, v in vectors.items()}
                lengths = {len(v) for v in allvals.values()}
                if len(allvals) != len(roots) or len(lengths) != 1:
                    return
                n_w = next(iter(lengths))
                if regularize or self.always_regularize:
                    scales = dict(self.weights)
                    noise = scales["batch_noise_variance"] * 16 / n_w
                    scales["lambda"] = scales["tau2"] / (scales["tau2"] + noise)
                    mode_name = self.estimator_mode if self.always_regularize else "eb"
                    scores = rule_scores(allvals, logits, mode_name, scales)
                else:
                    scores = {a: sum(v) for a, v in allvals.items()}
                choice = min(scores, key=lambda a: (-scores[a], a))
                if record:
                    record(choice)

            values, stats = fan_root_vectors(
                wrapped,
                roots,
                self.threads,
                deadline,
                worlds=w,
                seed=subseed,
                mode=self.mode,
                log_inner=self.log_inner,
                on_complete=incumbent,
            )
            block_count += 1
            meta["native_searches"] += stats["native_searches"]
            meta["cutoff"] |= int(bool(stats.get("cutoff")))
            meta["world_actions"] += len(roots) * w
            for a, v in values.items():
                totals[a] = tuple(totals.get(a, ())) + v
            return values

        seed = decision_seed(ctx.obs)
        if neff < 1.25:
            roots = menu[:2]
            evidence = []
            for domain in (0, EARLY_STOP_DOMAIN_2):
                val = evaluate(roots, 4, seed ^ domain, regularize=self.always_regularize)
                if len(val) == 2:
                    x, y = (sum(val[a]) for a in roots)
                    evidence.append((x - y) / max(x, y, 1))
                if meta["cutoff"]:
                    break
            can_stop = len(evidence) == 2 and min(evidence) > 0.02
            if self.always_regularize:
                can_stop = can_stop and (choice == roots[0])
            if can_stop:
                meta["early_stop"] = 1
            elif not meta["cutoff"]:
                evaluate(roots, 8, seed ^ REMAINDER_DOMAIN, regularize=self.always_regularize)
            sampled_worlds = len(totals[roots[0]]) if roots[0] in totals else 0
            meta.update(allocation="screen", width=len(roots), sampled_worlds=sampled_worlds, pilot_margins=evidence)
        else:
            rich = neff > 2.5 and available >= 24 * len(menu)
            roots = menu if rich else menu[:2]
            want = min(32, available // len(roots))
            worlds = (32 if want >= 32 else 24) if rich else 16
            evaluate(roots, worlds, seed, regularize=rich or self.always_regularize)
            meta.update(allocation="expanded" if rich else "ordinary", width=len(roots), sampled_worlds=worlds)

        self.bank = available - meta["world_actions"]
        assert self.bank >= 0
        meta.update(
            final_credit=self.bank,
            blocks=block_count,
            selected_roots=meta["width"],
            completed_roots=len(totals),
            root_values=[(a, sum(v)) for a, v in totals.items()],
        )
        return Decision(choice, meta)


class FanBudget(_FanAllocatedBase):
    name = "ghl-fan-entropy-allocation"
    title = "共前缀反序双选＋熵分配 / FanTopTwo + Entropy Allocation"
    log_inner = False
    estimator_mode = "arithmetic"
    weight_key = "log_mean"
    always_regularize = False
    about = {
        "family": "ghl-fan-entropy-allocation",
        "family_name": title,
        "sees": "screen",
        "summary": ("UINet 2.1 从公开局面提名两招；在共享前四张、尾部反序的成对牌序上用原生 GNRPA 搜索；"
                    "低熵局面 4+4 牌序早停，省下的预算投给高熵局面的 24/32 牌序。 / "
                    "UINet 2.1 shortlists two moves from the screen. Both are searched with native GNRPA on paired "
                    "deals that share the next four draws and reverse the tail. Low-entropy decisions stop after "
                    "4+4 deals when both blocks agree; the saved budget buys 24 or 32 deals on high-entropy ones."),
        "detail": [
            "基于 GHL 的神经双选（Neural Top-Two P3）：UINet 2.1 固定模型提名候选，每个候选在相同的模拟牌序上续走，"
            "原生 GNRPA 每次 10,000 次状态转移，按平均终局分选招。牌序由裁判按公开画面重采样，算法看不到真实牌序。",
            "Built on GHL's Neural Top-Two P3 with the fixed UINet 2.1 model. Worlds are the referee's "
            "screen-consistent resamples; each continuation gets 10,000 native GNRPA transitions and the move "
            "with the higher mean final score is played.",
        ],
    }

    def __init__(self, threads: int = 2):
        super().__init__(threads=threads)
        self.params.update(shortlist=2, sampling="shared-prefix-reverse", allocation="entropy",
                           early_stop_worlds=8, rich_worlds=[24, 32])


FanBudgetHosted = FanBudget

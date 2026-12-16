"""FanBudget Pro's decision loop written around a configuration (the study's arms).

``ProMax(cfg)`` with the default configuration is the released S2 search move for move (checked by pmx/parity.py);
every other value of a switch is an arm of the study. The released modules are imported, not copied: worlds, public
screens, partitioning, plan merging and the native calls are theirs. Re-written here: ``decide`` (policy.py),
``root_vectors`` (plan.py) and, for the inner switch only, ``PlanSearch.collect``.
"""
from __future__ import annotations

import math
import statistics
import time
from collections import Counter, defaultdict

from gkbench.algos.base import Decision

from runtime.s2 import core as s2core
from runtime.s2.core import _check, _Expired, canonical_world, decision_seed
from runtime.s2.plan import PLAN_DEPTH, PlanSearch, merge, predict
from runtime.s2.policy import S2
from runtime.s2.race import mix_post
from runtime.s2.tree import search_class
from runtime.s2.worlds import make_worlds

DEFAULT = dict(
    chooser="sum",            # sum | log: the unit of the root comparison (final pick, race, screen z)
    inner="sum",              # sum | log: the comparison of two continuation moves at a public conflict
    floor=100,                # a world's score is floored here before a log (a zero is never rewarded)
    transitions=10_000, stabilization=3,
    solver_seed=182,          # the native solver's seed base (probe F: the solver's own share of the noise)
    block=8, race_blocks=3, screen_blocks=2, menu=3, neff_screen=1.25, z_stop=2.0,
    gamma=0.024, drink_shift=0.019, end_shift=0.0, w=0.79, t1=0.044, t2=0.226,
    keep_sd=0.5, keep_max=2,  # a rival stays while it is within keep_sd posterior deviations; at most keep_max stay
    stop_loss=None,           # arm W: with a value, the race goes on past a look only while the model's bound on
                              # the expected loss of the current pick is at least this (fraction of the mean score)
    min_blocks=1,             # arm W: looks before stop_loss may end the race
    max_searches=0,           # arm W: no further block if the decision's native searches so far plus the next
                              # block's predicted searches would pass this (0: off). Deterministic.
    time_guard=0.0,           # arm W, only under a clock: no further block if now + time_guard x the next block's
                              # predicted wall time would pass the deadline (0: off)
    plan_min=16, reuse=True,
    trace=False,              # keep every root's per-world scores in the decision's meta
)

_DOMAINS = (0, 0x369DEA0F31A53F85, 0xC92F64C42AE35DE3)


def seed_domain(block: int) -> int:
    """The released three block domains, then a fixed sequence for further blocks."""
    if block < len(_DOMAINS):
        return _DOMAINS[block]
    x = (0x9E3779B97F4A7C15 * (block + 1)) & 0xFFFFFFFFFFFFFFFF
    x ^= x >> 30
    x = (x * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
    x ^= x >> 27
    x = (x * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
    return x ^ (x >> 31)


_NATIVE = None


def install_native(transitions: int, stabilization: int, solver_seed: int = 182):
    """Point the released completion at another native budget (process-wide; one native budget a process)."""
    global _NATIVE
    if _NATIVE is not None and _NATIVE != (transitions, stabilization, solver_seed):
        raise RuntimeError(f"this process already runs the native budget {_NATIVE}: one budget a process")
    _NATIVE = (transitions, stabilization, solver_seed)
    if _NATIVE == (10_000, 3, 182):
        return

    def native_line(worker, line, prior):
        session = line.session
        path, stats = worker.policy_search(session, transitions=transitions, seed=solver_seed + line.world,
                                           prior=prior, stabilization=stabilization)
        if stats["status"] == 0 and path:
            return tuple(path), int(stats["best_score"]), 0
        from GakumasCLI.scenario.exam_session import greedy_policy
        child = session.clone()
        moves = []
        while not child.finished:
            chosen = greedy_policy(child, list(child.deck.hand))
            action = ("end",) if chosen is None else ("play", int(chosen))
            moves.append(action)
            child.step(action, observe=False)
        return tuple(moves), int(child.state.score), 1

    s2core.native_line = native_line


def log_plan_search(floor):
    """PlanSearch whose conflict step compares the two options by the sum of log scores (the released collect with
    that one line changed)."""

    def util(xs):
        return sum(math.log(max(x.score, floor)) for x in xs)

    class LogPlanSearch(PlanSearch):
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
                    children = max(options, key=util)
                    k = next(i for i, option in enumerate(options) if option is children)
                    step = dict(move=tuple(order[k]), n=len(group), kind="compared",
                                votes={tuple(a): c for a, c in counts.items()},
                                sums={tuple(a): sum(x.score for x in o) for a, o in zip(order, options)})
                if whole:
                    step["screen"] = key
                    plan.append(step)
                self.collect(children, results, log_inner, depth + 1, plan if whole else None)

    return LogPlanSearch


def root_vectors(world, legal, actions, threads, deadline, seed, on_complete, *, worlds=8, base_cls=PlanSearch,
                 timed_search=None):
    """The released plan.root_vectors with the block size and the search class as arguments."""
    chosen = sorted(set(map(tuple, actions)))
    if not chosen or not set(chosen).issubset(legal):
        raise ValueError("Invalid candidate list")
    result, plans = {}, {}
    stats = {"native_searches": 0, "completed_roots": 0, "selected_roots": len(chosen), "legal_roots": len(legal),
             "worlds": worlds, "world_actions": 0, "root_values": []}
    search = None
    try:
        _check(deadline)
        base = canonical_world(world.clone(), seed)
        if sorted(map(tuple, base.legal_actions())) != legal:
            raise ValueError("Masked actions differ")
        samples = make_worlds(base, seed, worlds)
        cls = search_class(base_cls) if deadline is None else (timed_search or base_cls)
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


class ProMax(S2):
    name = "ghl-pmx"
    title = name

    def __init__(self, threads=1, model_path=None, cfg=None):
        self.cfg = dict(DEFAULT)
        unknown = set(cfg or ()) - set(DEFAULT)
        if unknown:
            raise ValueError(f"unknown switches: {sorted(unknown)}")
        self.cfg.update(cfg or {})
        c = self.cfg
        if c["chooser"] not in ("sum", "log") or c["inner"] not in ("sum", "log"):
            raise ValueError("chooser and inner are sum or log")
        if c["block"] % 2 or c["block"] <= 0:
            raise ValueError("block is a positive even number")
        install_native(c["transitions"], c["stabilization"], c["solver_seed"])
        self.base_cls = PlanSearch if c["inner"] == "sum" else log_plan_search(c["floor"])
        super().__init__(threads=threads, model_path=model_path)

    # ---- the root's unit
    def u(self, v):
        if self.cfg["chooser"] == "sum":
            return v
        return math.log(max(v, self.cfg["floor"]))

    def race_look(self, alive, totals, logits):
        """The released race.race_look in the chooser's unit. In sum units the paired difference is divided by the
        mean score (a relative gain); in log units it is the mean log ratio, the same quantity for small gaps."""
        c = self.cfg
        ref = alive[0]
        n = len(totals[ref])
        if c["chooser"] == "sum":
            scale = max(statistics.fmean(sum(totals[a]) / n for a in alive), 1.0)
            val = totals
        else:
            scale = 1.0
            val = {a: tuple(self.u(v) for v in totals[a]) for a in alive}
        post, var = {ref: 0.0}, {ref: 0.0}
        for a in alive[1:]:
            dd = [(val[a][i] + val[a][i + 1] - val[ref][i] - val[ref][i + 1]) / 2 / scale for i in range(0, n, 2)]
            se2 = statistics.variance(dd) / len(dd) if len(dd) > 1 else 1e9
            mu0 = c["gamma"] * (logits[a] - logits[ref])
            if ref[0] == "play" and a[0] == "drink":
                mu0 -= c["drink_shift"]
            elif ref[0] == "drink" and a[0] == "play":
                mu0 += c["drink_shift"]
            elif ref[0] == "play" and a[0] == "end":
                mu0 -= c["end_shift"]
            elif ref[0] == "end" and a[0] == "play":
                mu0 += c["end_shift"]
            post[a], var[a] = mix_post(statistics.fmean(dd), se2, mu0, c["w"], c["t1"], c["t2"])
        lead = max(alive, key=lambda a: (post[a], -alive.index(a)))
        keep = []
        for a in alive:
            s2 = math.sqrt(var[a] + var[lead])
            if a == lead or s2 <= 0 or (post[lead] - post[a]) / s2 < c["keep_sd"]:
                keep.append(a)
        if len(keep) > c["keep_max"]:
            rest = sorted((a for a in keep if a != lead),
                          key=lambda a: (-post[a], alive.index(a)))[:c["keep_max"] - 1]
            keep = [a for a in alive if a == lead or a in rest]
        return lead, keep, post, var

    @staticmethod
    def pick_loss(lead, rivals, post, var):
        """A bound on the model's expected loss of picking LEAD among RIVALS (the moves in the look, before any is
        dropped): the sum over rivals of E[(rival - lead)+], the gap taken as N(post[lead] - post[rival], var[lead] +
        var[rival]) (the released race's own shortcut: each posterior collapsed to two moments, the two taken as
        independent). The sum is at least the expected loss against the best rival, so the rule stops later than the
        exact quantity would, never earlier. A stopping statistic, tuned by play; not an estimate of a gain."""
        total = 0.0
        for a in rivals:
            if a == lead:
                continue
            v = var[a] + var[lead]
            if v <= 0:
                continue
            s, m = math.sqrt(v), post[lead] - post[a]
            total += s * math.exp(-0.5 * (m / s) ** 2) / math.sqrt(2 * math.pi) - m * 0.5 * math.erfc(m / s / math.sqrt(2))
        return total

    def decide(self, ctx):
        c = self.cfg
        B = c["block"]
        legal = list(map(tuple, ctx.obs["legal"]))
        if not legal:
            raise ValueError("No legal actions")
        if len(legal) == 1:
            return Decision(legal[0], dict(forced=True, native_searches=0, world_actions=0))
        weights = self.net.probabilities(ctx.obs)
        if len(weights) != len(legal):
            raise ValueError("UINet and GKBench disagree on the number of legal actions")
        p = dict(zip(legal, map(float, weights)))
        menu = sorted(legal, key=lambda action: (-p[action], action))[:c["menu"]]
        neff = math.exp(-sum(v * math.log(v) for v in p.values() if v > 0))
        logits = {action: math.log(max(v, 1e-30)) for action, v in p.items()}
        choice = menu[0]
        record = getattr(ctx, "record_incumbent", None)
        if record:
            record(choice)
        deadline = getattr(ctx, "deadline", None)
        if deadline is None and getattr(ctx, "budget", 0):
            deadline = time.monotonic() + ctx.budget
        if deadline is not None:
            deadline -= 0.12

        world = ctx.worlds(1)[0]
        seed = decision_seed(ctx.obs)
        base = canonical_world(world.clone(), seed)
        why, planned = self._continuation(base, legal)
        if planned and (not c["reuse"] or planned[0]["n"] < c["plan_min"]):
            why, planned = ("off" if not c["reuse"] else "min"), None
        self.plan, self.plan_why = None, ""
        meta = dict(initial_credit=self.bank, neff=neff, native_searches=0, world_actions=0,
                    cutoff=0, early_stop=0, sampling_mode="reverse",
                    estimator_mode="arithmetic" if c["chooser"] == "sum" else "log",
                    cache_hits=0, cache_cpu=0.0, plan=-1 if planned is None else 1,
                    plan_n=planned[0]["n"] if planned else 0,
                    plan_kind=planned[0]["kind"] if planned else "", plan_why=why)
        if c["trace"]:
            meta["menu"] = [(a, p[a]) for a in menu]
            meta["n_legal"] = len(legal)
        if planned:
            choice = planned[0]["move"]
            self.plan = predict(base, choice, planned[1:])
            meta.update(allocation="reused", width=0, sampled_worlds=0, final_credit=self.bank,
                        blocks=0, selected_roots=0, completed_roots=0, root_values=[],
                        pick_rank=menu.index(choice) if choice in menu else -1)
            return Decision(choice, meta)

        totals, call_plans = {}, []
        ordered_legal = sorted(legal)
        fallbacks = 0

        def evaluate(roots, block):
            nonlocal fallbacks

            def incumbent(vectors):
                nonlocal choice
                if len(vectors) != len(roots):
                    return
                values = {a: totals.get(a, ()) + v for a, v in vectors.items()}
                if len({len(v) for v in values.values()}) != 1:
                    return
                choice = min(values, key=lambda a: (-sum(map(self.u, values[a])), a))
                if record:
                    record(choice)

            values, stats, plans = root_vectors(world, ordered_legal, roots, self.threads, deadline,
                                                seed ^ seed_domain(block), incumbent, worlds=B,
                                                base_cls=self.base_cls, timed_search=self.timed_search)
            call_plans.append(plans)
            meta["native_searches"] += stats["native_searches"]
            fallbacks += stats.get("search_fallbacks", 0)
            meta["cutoff"] |= int(bool(stats.get("cutoff")))
            meta["world_actions"] += len(roots) * B
            for action, scores in values.items():
                totals[action] = totals.get(action, ()) + scores

        if neff < c["neff_screen"]:
            roots = menu[:2]
            z = 0.0
            for block in range(c["screen_blocks"]):
                evaluate(roots, block)
                if meta["cutoff"] or any(a not in totals for a in roots):
                    break
                if block < c["screen_blocks"] - 1:
                    a, b = (tuple(map(self.u, totals[r])) for r in roots)
                    diff = [sum(a[i:i + 2]) - sum(b[i:i + 2]) for i in range(0, len(a), 2)]
                    mean, sd = statistics.fmean(diff), statistics.stdev(diff)
                    z = mean / (sd / math.sqrt(len(diff))) if sd else (math.copysign(math.inf, mean) if mean else 0.0)
                    if abs(z) >= c["z_stop"]:
                        meta["early_stop"] = 1
                        break
            margin = z if math.isfinite(z) else ("+inf" if z > 0 else "-inf")
            meta.update(allocation="screen", width=len(roots), sampled_worlds=len(totals.get(roots[0], ())),
                        pilot_margins=[margin])
        else:
            alive = menu
            trace, losses, why = [], [], "blocks"
            for block in range(c["race_blocks"]):
                before, used, t0 = alive, meta["native_searches"], time.monotonic()
                evaluate(alive, block)
                done = (block + 1) * B
                if meta["cutoff"] or any(len(totals.get(a, ())) != done for a in alive):
                    why = "cutoff"
                    break
                choice, alive, post, var = self.race_look(alive, totals, logits)
                trace.append(len(alive))
                if record:
                    record(choice)
                if len(alive) == 1:
                    why = "single"
                    break
                if c["stop_loss"] is not None:
                    losses.append(round(self.pick_loss(choice, before, post, var), 6))
                    if block + 1 >= c["min_blocks"] and losses[-1] < c["stop_loss"]:
                        why = "loss"
                        break
                if block + 1 == c["race_blocks"]:
                    break
                # the next block's cost, predicted from this one's (the same roots less the dropped ones)
                share = len(alive) / len(before)
                if c["max_searches"] and \
                        meta["native_searches"] + (meta["native_searches"] - used) * share > c["max_searches"]:
                    why = "cap"
                    break
                if c["time_guard"] and deadline is not None and \
                        time.monotonic() + c["time_guard"] * (time.monotonic() - t0) * share > deadline:
                    why = "time"
                    break
            meta.update(early_stop=int(bool(trace) and len(trace) < c["race_blocks"]),
                        allocation="expanded" if len(menu) >= 3 else "ordinary", width=len(menu),
                        sampled_worlds=len(totals.get(choice, ())), race_alive=trace, race_stop=why)
            if c["trace"] and losses:
                meta["race_loss"] = losses

        self.bank = max(self.bank + 64 - meta["world_actions"], 0)
        own = [plans[choice] for plans in call_plans if choice in plans]
        steps = merge(own) if not meta["cutoff"] else []
        self.plan = predict(base, choice, steps) if steps else None
        self.plan_why = "" if steps else "cutoff" if meta["cutoff"] else "blocks" if own and all(own) else "split"
        meta.update(final_credit=self.bank, blocks=len(call_plans), selected_roots=meta["width"],
                    completed_roots=len(totals), root_values=[(a, sum(v)) for a, v in totals.items()],
                    pick_rank=menu.index(choice) if choice in menu else -1, fallbacks=fallbacks)
        if c["trace"]:
            meta["vectors"] = [(a, list(v)) for a, v in totals.items()]
        return Decision(choice, meta)

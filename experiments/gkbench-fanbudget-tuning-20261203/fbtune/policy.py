"""FanBudget with every constant exposed (the tuning study's player).

With DEFAULTS it must play exactly as the frozen `gkbench-six-20261201/fusion/fusion_policy.py::FanBudget`
(Step 0 checks the scores and moves against E2's recorded `fan21`). The frozen modules are imported, never edited;
what had to change is re-written here next to the frozen line it replaces:

- in search.py: `make_worlds` (scenarios/scenario_policy.py): prefix length and pairs or groups of four;
  `Search.complete` (gkbench-p3-full-20261201/info_search.py) and `native_line`: transitions, stabilization and
  the prior table's scale (gkbench-p3-20261201/fast_search.py::_round_search builds the table);
  `fan_root_vectors` (fusion_policy.py): the world source and search above, plus an optional decision cache;
- `_FanAllocatedBase.decide` (fusion_policy.py): gates, block sizes, early-stop rule, menu width, world counts,
  bank income and the estimator.
"""
from __future__ import annotations

import math
import statistics
import sys
import time
from pathlib import Path
from types import SimpleNamespace

DEFAULTS = dict(
    # low-entropy ("screen") path
    low_gate=1.25,          # neff below this takes the screen path
    low_rule="blocks",      # "blocks": two blocks, stop if both margins exceed low_margin; "seq": paired z test
    low_block=4,            # worlds a block
    low_rest=8,             # worlds added when the blocks do not stop
    low_margin=0.02,
    seq_z=2.0,              # "seq": stop once |z| of the pair differences reaches this (at least seq_min pairs)
    seq_min=4,
    seq_cap=16,             # "seq": most worlds a candidate
    # rich ("expanded") path
    rich_gate=2.5,
    rich_width=3,
    rich_lo=24,
    rich_hi=32,
    # ordinary path and the bank
    ord_worlds=16,
    income=32,
    # worlds
    prefix=4,               # shared draws within a group
    group=2,                # 2: pairs, tail reversed; 4: four tails (rest, reversed, rotated by half, rotated reversed)
    # native search
    transitions=10_000,
    stabilization=3,
    prior_scale=1.0,        # 0: no prior table (the core's own built-in bias); else every prior weight times this
    # comparison of candidates on the ordinary and screen paths
    estimator="sum",        # "sum": sum of world scores; "logpair": sum over pairs of log(pair mean)
)

EARLY_STOP_DOMAIN_2 = 0x369DEA0F31A53F85      # fusion_policy.py
REMAINDER_DOMAIN = 0xC92F64C42AE35DE3         # fusion_policy.py
SEQ_DOMAINS = (0, EARLY_STOP_DOMAIN_2, REMAINDER_DOMAIN, 0x5D1B0F7A2E6C4B93, 0xA47E19C3D85F2061,
               0x1F3C5E7092B4D6F8, 0xE2C4A6B8D0F21436, 0x7B9D1F3A5C7E9024)


def setup_paths(workspace: Path):
    study = workspace / "gkbench-six-20261201"
    for d in (study / "scenarios", study / "estimators", study / "allocation", study / "fusion",
              workspace / "gkbench-selective-20261201", workspace / "gkbench-selective-20261201/shortlist",
              workspace / "gkbench-p3-full-20261201", workspace / "gkbench-p3-20261201"):
        if str(d) not in sys.path:
            sys.path.insert(0, str(d))


def check_params(p):
    unknown = set(p) - set(DEFAULTS)
    if unknown:
        raise ValueError(f"unknown parameters {sorted(unknown)}")
    q = dict(DEFAULTS, **p)
    if q["group"] not in (2, 4) or q["low_rule"] not in ("blocks", "seq") or q["estimator"] not in ("sum", "logpair"):
        raise ValueError("bad mode")
    g = q["group"]
    counts = [q["ord_worlds"], q["rich_lo"], q["rich_hi"], q["low_block"]]
    if q["low_rule"] == "blocks":
        counts.append(q["low_rest"])
    if any(c <= 0 or c % g for c in counts) or (q["low_rule"] == "seq" and q["seq_cap"] % q["low_block"]):
        raise ValueError("world counts must be positive multiples of the group size")
    if q["low_rule"] == "seq":
        first_test = -(-q["seq_min"] * g // q["low_block"]) * q["low_block"]      # worlds at the first look
        if first_test >= q["seq_cap"]:
            raise ValueError("the sequential rule could never stop early (first look at the cap)")
    screen_max = 2 * (2 * q["low_block"] + q["low_rest"]) if q["low_rule"] == "blocks" else 2 * q["seq_cap"]
    if q["income"] < max(2 * q["ord_worlds"], screen_max):
        raise ValueError("income below the cost of an ordinary or screen decision: the bank would go negative")
    if q["rich_width"] < 2 or q["rich_lo"] > q["rich_hi"]:
        raise ValueError("bad rich path")
    return q


# ---------------------------------------------------------------------------------------------- policy

def pair_log_score(vals, group):
    """Sum over groups of log(group mean): the geometric criterion of a candidate's world scores."""
    return sum(math.log(max(sum(vals[i:i + group]) / group, 1.0)) for i in range(0, len(vals), group))


def make_policy(params=None, threads=1, net=None, cache=None):
    """A FanBudget-like player with PARAMS (missing keys take DEFAULTS); NET replaces the proposer (ProposerNet)."""
    from policies import rule_scores
    from fbtune.search import fan_root_vectors_p
    from screen_policy import PublicPolicy
    from shortlist_p3 import P3, Decision, decision_seed

    q = check_params(dict(params or {}))

    class TunedFanBudget(P3):
        name = "fbtune-fan-budget"

        def __init__(self):
            super().__init__(threads=threads)
            self.net = net if net is not None else PublicPolicy(threads=threads)
            from fusion_policy import load_weights
            self.weights = load_weights("log_mean")
            self.bank = 0
            self.q = q
            self.cache = cache

        def begin(self, ctx):
            self.bank = 0

        def propose(self, obs, legal):
            p = self.net.probabilities(obs)
            width = max(3, q["rich_width"])
            chosen = sorted(range(len(p)), key=lambda i: (-p[i], legal[i]))[:width]
            return [legal[i] for i in chosen], dict(zip(legal, map(float, p)))

        def decide(self, ctx):
            legal = list(map(tuple, ctx.obs["legal"]))
            if len(legal) == 1:
                return Decision(legal[0], dict(forced=True, native_searches=0, world_actions=0))
            full_menu, p = self.propose(ctx.obs, legal)
            rich_menu = full_menu[:q["rich_width"]]
            neff = math.exp(-sum(v * math.log(v) for v in p.values() if v > 0))
            logits = {a: math.log(max(v, 1e-30)) for a, v in p.items()}
            available = self.bank + q["income"]
            meta = dict(initial_credit=self.bank, neff=neff, native_searches=0, world_actions=0, cutoff=0,
                        early_stop=0, sampling_mode="reverse", estimator_mode="arithmetic", cache_hits=0,
                        cache_cpu=0.0)
            record = getattr(ctx, "record_incumbent", None)
            choice = full_menu[0]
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
            wrapped = SimpleNamespace(obs=ctx.obs, worlds=lambda n: [world.clone()] if n == 1 else [],
                                      blob_key=getattr(ctx, "blob_key", None))
            group = q["group"]

            def plain_score(v):
                return sum(v) if q["estimator"] == "sum" else pair_log_score(v, group)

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
                    if regularize:
                        scales = dict(self.weights)
                        noise = scales["batch_noise_variance"] * 16 / n_w
                        scales["lambda"] = scales["tau2"] / (scales["tau2"] + noise)
                        scores = rule_scores(allvals, logits, "eb", scales)
                    else:
                        scores = {a: plain_score(v) for a, v in allvals.items()}
                    choice = min(scores, key=lambda a: (-scores[a], a))
                    if record:
                        record(choice)

                values, stats = fan_root_vectors_p(wrapped, roots, self.threads, deadline, q, worlds=w,
                                                   seed=subseed, on_complete=incumbent, cache=self.cache)
                block_count += 1
                meta["native_searches"] += stats["native_searches"]
                meta["cutoff"] |= int(bool(stats.get("cutoff")))
                meta["world_actions"] += len(roots) * w
                if stats.get("cache_hit"):
                    meta["cache_hits"] += 1
                    meta["cache_cpu"] += stats.get("cache_cpu", 0.0)
                for a, v in values.items():
                    totals[a] = tuple(totals.get(a, ())) + v
                return values

            seed = decision_seed(ctx.obs)
            if neff < q["low_gate"]:
                roots = full_menu[:2]
                evidence = []
                if q["low_rule"] == "blocks":
                    for domain in (0, EARLY_STOP_DOMAIN_2):
                        val = evaluate(roots, q["low_block"], seed ^ domain)
                        if len(val) == 2:
                            x, y = (sum(val[a]) for a in roots)
                            evidence.append((x - y) / max(x, y, 1))
                        if meta["cutoff"]:
                            break
                    if len(evidence) == 2 and min(evidence) > q["low_margin"]:
                        meta["early_stop"] = 1
                    elif not meta["cutoff"]:
                        evaluate(roots, q["low_rest"], seed ^ REMAINDER_DOMAIN)
                else:
                    # Plan review P1 (amendment 1): the per-group difference is in the estimator's own utility (raw
                    # group sums for "sum", log of the group mean for "logpair"), so the sign of z is the sign of the
                    # choice's score difference; |z| >= seq_z is a heuristic threshold, not a 5 % test; an early stop
                    # is counted only when it saves a block.
                    z = 0.0
                    n_blocks = q["seq_cap"] // q["low_block"]
                    for b in range(n_blocks):
                        evaluate(roots, q["low_block"], seed ^ SEQ_DOMAINS[b])
                        if meta["cutoff"] or any(a not in totals for a in roots):
                            break
                        va, vb = totals[roots[0]], totals[roots[1]]
                        d = []
                        for i in range(0, len(va), group):
                            pa, pb = sum(va[i:i + group]), sum(vb[i:i + group])
                            if q["estimator"] == "sum":
                                d.append(pa - pb)
                            else:
                                d.append(math.log(max(pa / group, 1.0)) - math.log(max(pb / group, 1.0)))
                        if len(d) >= q["seq_min"] and b < n_blocks - 1:
                            m = statistics.fmean(d)
                            s = statistics.stdev(d)
                            z = (m / (s / math.sqrt(len(d)))) if s > 0 else (math.inf if m > 0 else -math.inf if m < 0 else 0.0)
                            if abs(z) >= q["seq_z"]:
                                meta["early_stop"] = 1
                                break
                    evidence = [z]
                sampled = len(totals[roots[0]]) if roots[0] in totals else 0
                meta.update(allocation="screen", width=len(roots), sampled_worlds=sampled, pilot_margins=evidence)
            else:
                rich = neff > q["rich_gate"] and available >= q["rich_lo"] * len(rich_menu)
                roots = rich_menu if rich else full_menu[:2]
                want = min(q["rich_hi"], available // len(roots))
                worlds = (q["rich_hi"] if want >= q["rich_hi"] else q["rich_lo"]) if rich else q["ord_worlds"]
                evaluate(roots, worlds, seed, regularize=rich)
                meta.update(allocation="expanded" if rich else "ordinary", width=len(roots), sampled_worlds=worlds)

            self.bank = available - meta["world_actions"]
            assert self.bank >= 0
            meta.update(final_credit=self.bank, blocks=block_count, selected_roots=meta["width"],
                        completed_roots=len(totals), root_values=[(a, sum(v)) for a, v in totals.items()])
            return Decision(choice, meta)

    return TunedFanBudget()

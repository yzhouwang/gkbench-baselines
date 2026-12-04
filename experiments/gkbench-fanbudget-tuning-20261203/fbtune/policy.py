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
    # frontier pilot (2026-12-04, PILOT.md): what replaces the ordinary and rich paths above the low gate
    ord_rule="plain",       # "plain": the frozen paths; "race": a race over the first race_width moves, in blocks
    race_width=3,           # moves that enter the race (the proposer's first)
    race_block=16,          # worlds a block
    race_blocks=2,          # most blocks a move gets
    race_z=1.0,             # a move leaves when the leader is ahead of it by this many posterior deviations
    race_gamma=0.024,       # prior mean of a move's advantage over the first: gamma x difference of log probability
    race_drink=-0.019,      # added to the prior mean of a drink compared with a card (subtracted the other way)
    race_w=0.79,            # two-scale prior around that mean: weight of the narrow part
    race_tau1=0.044,        # its deviation (advantages are fractions of the moves' mean score)
    race_tau2=0.226,        # the wide part's deviation
    race_keep=0,            # PILOT.md addendum 4: at most this many moves stay after a look (0: no bound)
    # frontier pilot, addendum 1: the next decisions of a turn, taken from the search already made (fbtune/plan.py)
    reuse="off",            # "plan": play the recorded move instead of searching; "shadow": search, and record
                            # whether the recorded move is the one the search picks (the game is unchanged)
    reuse_min=16,           # fewest worlds behind a recorded move for it to be played
    reuse_when="all",       # "sel": play the recorded move only when it is the proposer's first move or lies outside
                            # the moves a search would evaluate here; when it is another of those, search again
    reuse_log=0,            # 1: keep every vote the reconciliation compared (plan.py's votelog) in the decision's meta
    reuse_strict=0,         # 1 (review pass 1, P1-1; off in the pilot's five arms): a recorded move is played only if
                            # the game's screen equals the screen recorded at the search's own node, and a run of
                            # "agreed" steps ends at a draw or a turn boundary
    recon_majority=0.0,     # reconciliation: follow the most-voted move without trying the second when its share of
                            # the node's worlds is at least this (0: always compare the two, the frozen rule)
    reuse_probe=0,          # shadow only: when the recorded move is not the search's pick, compare the two on this
                            # many new worlds (a third sample; the game is unchanged) and record the difference
    # frontier follow-up (FRONTIER.md 4.7): the candidates of a call share the lines their first searches found
    transplant=0,           # 1: fbtune/transplant.py between the first searches and the reconciling step
    # PILOT.md addendum 5 (stage 2): the reconciling step itself (fbtune/norecon.py)
    recon="full",           # "none": a world's own first search is its score; "turn": reconcile only while every
                            # world of the call shows one screen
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
    if q["ord_rule"] not in ("plain", "race") or q["reuse"] not in ("off", "plan", "shadow"):
        raise ValueError("bad mode")
    if q["reuse_when"] not in ("all", "sel"):
        raise ValueError("bad reuse_when")
    if q["reuse_strict"] not in (0, 1):
        raise ValueError("reuse_strict is 0 or 1")
    if not (q["recon_majority"] == 0 or 0.5 < q["recon_majority"] <= 1):
        raise ValueError("recon_majority is 0 or a share above one half")
    if q["reuse_probe"] and (q["reuse"] != "shadow" or q["reuse_probe"] % g):
        raise ValueError("the probe belongs to the shadow mode")
    if q["transplant"] not in (0, 1) or (q["transplant"] and (q["reuse"] != "off" or q["recon_majority"] > 0)):
        raise ValueError("transplant is 0 or 1, and is not built together with reuse or the majority rule")
    if q["recon"] not in ("full", "none", "turn") or (q["recon"] != "full" and (
            q["reuse"] != "off" or q["recon_majority"] > 0 or q["transplant"] or q["estimator"] != "sum")):
        raise ValueError("recon is full, none or turn; none and turn are not built with reuse, the majority rule, "
                         "the line exchange or another estimator")
    if q["ord_rule"] == "race":
        if q["group"] != 2 or q["estimator"] != "sum":
            raise ValueError("the race is defined for pairs and the sum estimator")
        if q["race_block"] <= 0 or q["race_block"] % g or not 1 <= q["race_blocks"] <= len(SEQ_DOMAINS):
            raise ValueError("bad race blocks")
        if q["race_width"] < 2 or q["race_z"] <= 0 or not 0 <= q["race_w"] <= 1 or min(q["race_tau1"], q["race_tau2"]) <= 0:
            raise ValueError("bad race")
        if q["race_keep"] != 0 and not (isinstance(q["race_keep"], int) and q["race_keep"] >= 2):
            raise ValueError("race_keep is 0 or an integer of at least 2")
    return q


# ---------------------------------------------------------------------------------------------- policy

def pair_log_score(vals, group):
    """Sum over groups of log(group mean): the geometric criterion of a candidate's world scores."""
    return sum(math.log(max(sum(vals[i:i + group]) / group, 1.0)) for i in range(0, len(vals), group))


def mix_post(dhat, se2, mu0, w, t1, t2):
    """Posterior mean and variance of an advantage measured as DHAT (variance SE2) under the two-scale normal prior
    w N(MU0, t1^2) + (1 - w) N(MU0, t2^2). frontier/sim.py::mix_post."""
    ms, vs, ws = [], [], []
    for wc, t in ((w, t1), (1 - w, t2)):
        v = t * t + se2
        ws.append(wc * math.exp(-0.5 * (dhat - mu0) ** 2 / v) / math.sqrt(v))
        k = t * t / v
        ms.append(mu0 + k * (dhat - mu0))
        vs.append(k * se2)
    tot = ws[0] + ws[1]
    if tot <= 0:
        return ms[1], vs[1]
    p1 = ws[0] / tot
    m = p1 * ms[0] + (1 - p1) * ms[1]
    return m, p1 * (vs[0] + (ms[0] - m) ** 2) + (1 - p1) * (vs[1] + (ms[1] - m) ** 2)


def race_look(alive, totals, logits, q):
    """One look of the race (frontier/sim.py::mrace). ALIVE: moves in the proposer's order; TOTALS: their world
    scores so far (equal lengths, pairs adjacent). A move's advantage over the first alive move is the mean over
    pairs of the pair-mean score difference, as a fraction of the alive moves' mean score; its prior mean is
    race_gamma x the difference of log probability (plus race_drink for a drink against a card, minus it the other
    way). Returns (leader, moves kept in the proposer's order, {move: posterior mean}, {move: posterior variance});
    the leader is the highest posterior mean (the earlier move on a tie); a move is kept unless the leader is ahead
    of it by race_z deviations of the difference; with race_keep at most that many moves are kept."""
    ref = alive[0]
    n = len(totals[ref])
    scale = max(statistics.fmean(sum(totals[a]) / n for a in alive), 1.0)
    post, var = {ref: 0.0}, {ref: 0.0}
    for a in alive[1:]:
        dd = [(totals[a][i] + totals[a][i + 1] - totals[ref][i] - totals[ref][i + 1]) / 2 / scale
              for i in range(0, n, 2)]
        se2 = statistics.variance(dd) / len(dd) if len(dd) > 1 else 1e9
        mu0 = q["race_gamma"] * (logits[a] - logits[ref])
        if ref[0] == "play" and a[0] == "drink":
            mu0 += q["race_drink"]
        elif ref[0] == "drink" and a[0] == "play":
            mu0 -= q["race_drink"]
        post[a], var[a] = mix_post(statistics.fmean(dd), se2, mu0, q["race_w"], q["race_tau1"], q["race_tau2"])
    lead = max(alive, key=lambda a: (post[a], -alive.index(a)))
    keep = []
    for a in alive:
        s2 = math.sqrt(var[a] + var[lead])
        if a == lead or s2 <= 0 or (post[lead] - post[a]) / s2 < q["race_z"]:
            keep.append(a)
    if q["race_keep"] and len(keep) > q["race_keep"]:
        # the leader and the next by posterior mean (the earlier move on a tie), in the proposer's order
        rest = sorted((a for a in keep if a != lead), key=lambda a: (-post[a], alive.index(a)))[:q["race_keep"] - 1]
        keep = [a for a in alive if a == lead or a in rest]
    return lead, keep, post, var


def make_policy(params=None, threads=1, net=None, cache=None):
    """A FanBudget-like player with PARAMS (missing keys take DEFAULTS); NET replaces the proposer (ProposerNet)."""
    from policies import rule_scores
    from fbtune.search import fan_root_vectors_p
    from screen_policy import PublicPolicy
    from shortlist_p3 import P3, Decision, decision_seed      # noqa: F401

    q = check_params(dict(params or {}))

    class TunedFanBudget(P3):
        name = "fbtune-fan-budget"

        def __init__(self):
            super().__init__(threads=threads)
            self.net = net if net is not None else PublicPolicy(threads=threads)
            from fusion_policy import load_weights
            self.weights = load_weights("log_mean")
            self.bank = 0
            self.plan = None            # reuse: (predicted screen, pile size, steps) for the next decision
            self.plan_why = ""          # why there is none ("first", "cutoff", "split", "blocks")
            self.q = q
            # a cached call has no plan to record, and the cache's key does not know recon_majority
            self.use_plan = q["reuse"] != "off" or q["recon_majority"] > 0
            self.use_tp = bool(q["transplant"])     # its calls are not cached either (the key does not know it)
            self.use_nr = q["recon"] != "full"      # nor are these (fbtune/norecon.py)
            self.cache = None if self.use_plan or self.use_tp or self.use_nr else cache

        def begin(self, ctx):
            self.bank = 0
            self.plan = None
            self.plan_why = ""

        def propose(self, obs, legal):
            p = self.net.probabilities(obs)
            width = max(3, q["rich_width"], q["race_width"] if q["ord_rule"] == "race" else 0)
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
            call_plans: list[dict] = []
            base_now = None
            planned = None
            if self.use_plan:
                from fbtune import plan as PL
            if q["reuse"] != "off":
                from info_search import public_screen
                from shortlist_p3 import canonical_world
                base_now = canonical_world(world.clone(), decision_seed(ctx.obs))
                why = self.plan_why or "first"      # why no recorded move can be played here ("" when one can)
                if self.plan is not None:
                    screen, pile, steps = self.plan
                    if not steps:
                        why = "ended"               # the plan ran out, or a forced move it did not name
                    elif pile != len(base_now.deck.deck):
                        why = "pile"                # cards were drawn or returned: the worlds no longer agree
                    elif screen != public_screen(base_now):
                        why = "screen"
                    elif q["reuse_strict"] and steps[0].get("screen") not in (None, screen):
                        why = "node"                # the search's own node showed another screen
                    elif steps[0]["move"] not in legal:
                        why = "illegal"
                    elif steps[0]["n"] < q["reuse_min"]:
                        why = "min"
                    else:
                        why, planned = "", steps
                if planned is not None and q["reuse"] == "plan" and q["reuse_when"] == "sel":
                    menu = full_menu[:q["race_width"]] if q["ord_rule"] == "race" else full_menu[:2]
                    if planned[0]["move"] != full_menu[0] and planned[0]["move"] in menu:
                        why, planned = "second", None       # the last search and the proposer disagree: search
                self.plan, self.plan_why = None, ""
                meta.update(plan=-1 if planned is None else 1, plan_n=0 if planned is None else planned[0]["n"],
                            plan_kind="" if planned is None else planned[0]["kind"], plan_why=why)
            if planned is not None and q["reuse"] == "plan":
                choice = planned[0]["move"]
                self.plan = PL.predict(base_now, choice, planned[1:], strict=bool(q["reuse_strict"]))
                meta.update(allocation="reused", width=0, sampled_worlds=0, final_credit=self.bank, blocks=0,
                            selected_roots=0, completed_roots=0, root_values=[],
                            pick_rank=full_menu.index(choice) if choice in full_menu else -1)
                return Decision(choice, meta)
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

                if self.use_plan:
                    values, stats, plans = PL.fan_root_vectors_plan(wrapped, roots, self.threads, deadline, q,
                                                                    worlds=w, seed=subseed, on_complete=incumbent)
                    call_plans.append(plans)
                elif self.use_tp:
                    from fbtune import transplant as TP
                    values, stats = TP.fan_root_vectors_tp(wrapped, roots, self.threads, deadline, q, worlds=w,
                                                           seed=subseed, on_complete=incumbent)
                    meta["transplants"] = meta.get("transplants", 0) + stats.get("transplants", 0)
                    meta["transplant_kept"] = meta.get("transplant_kept", 0) + stats.get("transplant_kept", 0)
                    meta["transplant_cpu"] = meta.get("transplant_cpu", 0.0) + stats.get("transplant_cpu", 0.0)
                elif self.use_nr:
                    from fbtune import norecon as NR
                    values, stats = NR.fan_root_vectors_nr(wrapped, roots, self.threads, deadline, q, worlds=w,
                                                           seed=subseed, on_complete=incumbent)
                else:
                    values, stats = fan_root_vectors_p(wrapped, roots, self.threads, deadline, q, worlds=w,
                                                       seed=subseed, on_complete=incumbent, cache=self.cache)
                block_count += 1
                if "votelog" in stats:
                    meta.setdefault("votelog", []).extend(stats["votelog"])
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
            elif q["ord_rule"] == "race":
                # frontier pilot (PILOT.md): blocks of race_block worlds for every move still in the race; the
                # world source and search are the screen path's (one call a block, its own seed domain). The bank
                # plays no part (nothing here is gated by it).
                alive = list(full_menu[:q["race_width"]])
                trace = []
                for b in range(q["race_blocks"]):
                    evaluate(alive, q["race_block"], seed ^ SEQ_DOMAINS[b])
                    done = (b + 1) * q["race_block"]
                    if meta["cutoff"] or any(len(totals.get(a, ())) != done for a in alive):
                        break
                    choice, alive, _post, _var = race_look(alive, totals, logits, q)
                    trace.append(len(alive))
                    if record:
                        record(choice)
                    if len(alive) == 1:
                        break
                meta["early_stop"] = int(bool(trace) and len(trace) < q["race_blocks"])
                meta.update(allocation="expanded" if min(len(full_menu), q["race_width"]) >= 3 else "ordinary",
                            width=min(len(full_menu), q["race_width"]),
                            sampled_worlds=len(totals.get(choice, ())), race_alive=trace)
            else:
                rich = neff > q["rich_gate"] and available >= q["rich_lo"] * len(rich_menu)
                roots = rich_menu if rich else full_menu[:2]
                want = min(q["rich_hi"], available // len(roots))
                worlds = (q["rich_hi"] if want >= q["rich_hi"] else q["rich_lo"]) if rich else q["ord_worlds"]
                evaluate(roots, worlds, seed, regularize=rich)
                meta.update(allocation="expanded" if rich else "ordinary", width=len(roots), sampled_worlds=worlds)

            self.bank = available - meta["world_actions"]
            if q["ord_rule"] == "race":
                self.bank = max(self.bank, 0)
            assert self.bank >= 0
            meta["pick_rank"] = full_menu.index(choice) if choice in full_menu else -1
            if q["reuse"] != "off":
                if planned is not None:                 # shadow: the search was made anyway
                    meta["plan"] = int(planned[0]["move"] == choice)
                    meta["plan_in_menu"] = int(planned[0]["move"] in totals)
                if q["reuse_log"] and len(totals) == 2 and call_plans:
                    # do the two candidates lead into each other (a then b, b then a)? Then their order is all
                    # that the search compares. [a's next is b, b's next is a (1 all worlds, 2 compared, 0 no),
                    # z of the paired difference, relative difference of the sums, worlds]
                    ra, rb = sorted(totals)

                    def nxt(root, other):
                        st = PL.merge([cp[root] for cp in call_plans if root in cp])
                        return 0 if not st or st[0]["move"] != other else 2 if st[0]["kind"] == "compared" else 1
                    dd = [totals[ra][i] + totals[ra][i + 1] - totals[rb][i] - totals[rb][i + 1]
                          for i in range(0, len(totals[ra]) - 1, 2)]
                    sd = statistics.stdev(dd) if len(dd) > 1 else 0.0
                    meta["xlog"] = [nxt(ra, rb), nxt(rb, ra),
                                    round(statistics.fmean(dd) / (sd / math.sqrt(len(dd))), 3) if sd > 0 else 0.0,
                                    round(sum(totals[ra]) / max(sum(totals[rb]), 1) - 1, 5), len(totals[ra]),
                                    int(choice == ra)]
                own = [cp[choice] for cp in call_plans if choice in cp]
                steps = PL.merge(own) if not meta["cutoff"] else []
                self.plan = PL.predict(base_now, choice, steps, strict=bool(q["reuse_strict"])) if steps else None
                self.plan_why = ("" if steps else "cutoff" if meta["cutoff"]
                                 else "blocks" if own and all(own) else "split")
                if planned is not None and q["reuse_probe"] and planned[0]["move"] != choice and not meta["cutoff"]:
                    other = planned[0]["move"]
                    pv, pstats, _plans = PL.fan_root_vectors_plan(wrapped, [other, choice], self.threads, deadline, q,
                                                                  worlds=q["reuse_probe"], seed=seed ^ SEQ_DOMAINS[7])
                    if len(pv) == 2:
                        a, b = sum(pv[other]), sum(pv[choice])
                        meta.update(probe=(a - b) / max(b, 1), probe_wa=2 * q["reuse_probe"],
                                    probe_searches=int(pstats["native_searches"]))
            meta.update(final_credit=self.bank, blocks=block_count, selected_roots=meta["width"],
                        completed_roots=len(totals), root_values=[(a, sum(v)) for a, v in totals.items()])
            return Decision(choice, meta)

    return TunedFanBudget()

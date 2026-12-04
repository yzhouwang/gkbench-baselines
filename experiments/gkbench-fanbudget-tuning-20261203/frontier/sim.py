"""sim.py: play decision rules on the bank's stored per-world scores, without a new game.

A state of the bank has, for every legal move, the evaluator's terminal score in each of 128 or more worlds (the same
worlds for every move). A rule sees a random part of those worlds, as FanBudget's sampler would draw them (pairs that
share the next four draws; for a hidden pile of five cards or fewer, a random pile order with two deck seeds), spends
world-actions, and picks a move. Its pick is valued on worlds it never saw (the judge), the same judge worlds for every
rule, so two rules are compared on the same footing and the comparison carries no winner's curse.

    fan (pile > 5):       chooser = a random 32 of the 64 pairs, in random order; judge = the other 32 pairs.
    enumerated:           a pair = one pile order with two deck seeds (the pile is too short for a tail to reverse).
                          Chooser = pairs drawn without replacement from part of the deck-seed replicates; judge =
                          every pile order on the other replicates. With two replicates an order (120 orders): the
                          orders are split in two halves instead.

What this is not: the judge is the same evaluator family (clairvoyant continuation after the next turn), so a gain
here is a gain in the evaluator's own terms; the fair-judge study found those shrink to about a third in real play,
least for play-against-play choices. The per-world scores were reconciled jointly over the full world set, not over a
rule's smaller sample. Costs are world-actions, and CPU as world-actions times the state's own measured CPU a
world-action.
"""
from __future__ import annotations

import collections
import math
import pickle
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
MAXP = 32                      # pairs a chooser can use (64 worlds a move)
EB = dict(batch_noise_variance=0.0012190601249213472, gamma=0.04991990855491552, tau2=0.036149989625644405)


def load(arms="BD"):
    bank = pickle.load(open(REPO / "out/frontier/bank.pkl", "rb"))
    rows = [r for r in bank if r["arm"] in arms and r["all_moves"] and len(r["moves"]) >= 2]
    # CPU a world-action: the state's own (standard tier); exact-tier states take their phase's mean
    by_tl = collections.defaultdict(list)
    for r in rows:
        if r["tier"] == "standard":
            r["c"] = r["oracle_cpu"] / (r["n"] * len(r["moves"]))
            by_tl[min(r["turns_left"], 12)].append(r["c"])
    for r in rows:
        if "c" not in r:
            r["c"] = float(np.mean(by_tl[min(r["turns_left"], 12)]))
    fitfile = REPO / "out/frontier/mixfit.json"
    if fitfile.exists():
        import json
        half = json.load(open(fitfile))["half_of_question"]
        for r in rows:
            r["half"] = half[r["q"]]
    games = collections.defaultdict(list)
    for r in rows:
        games[(r["arm"], r["panel"], r["q"], r["deal"])].append(r)
    for g in games.values():
        g.sort(key=lambda r: r["step"])
        # a decision that follows another in the same turn with nothing new revealed (the pile is unchanged): the
        # previous decision's search has already compared this decision's moves on its own worlds
        g[0]["cont"] = False
        for a, b in zip(g, g[1:]):
            b["cont"] = bool(b["step"] == a["step"] + 1 and b["turns_left"] == a["turns_left"]
                             and b["pile"] == a["pile"] and a["action"][0] != "end")
    return rows, games


class Draw:
    """One random presentation of a state's worlds: chooser pairs (in order) and judge means."""

    def __init__(self, r, rng):
        x = r["x"]
        self.r = r
        if r["mode"] == "fan":
            P = r["n"] // 2
            order = rng.permutation(P)
            ch, ju = order[:P // 2][:MAXP], order[P // 2:]
            self.idx = np.stack([2 * ch, 2 * ch + 1], axis=1)                    # MAXP x 2 world indices
            jw = np.concatenate([2 * ju, 2 * ju + 1])
            self.judge = x[:, jw].mean(axis=1)
        else:
            K = int(r["orders"])
            R = r["n"] // K
            grid = np.arange(R * K).reshape(R, K)                                # world = rep * K + order
            need = -(-MAXP // K)                                                 # pairs an order must supply
            if R - 2 * need >= 1:
                # split the deck-seed replicates: the chooser's pairs are (order, two of its replicates), drawn
                # without replacement; the judge is every order on the other replicates
                n_c = max(2 * need, 2 * ((R // 2) // 2))
                reps = rng.permutation(R)
                cr, jr = reps[:n_c], reps[n_c:]
                units = [(grid[cr[2 * k], o], grid[cr[2 * k + 1], o]) for o in range(K) for k in range(n_c // 2)]
                self.judge = x[:, grid[jr].ravel()].mean(axis=1)
            else:
                # two or three replicates an order: split the orders instead
                orders = rng.permutation(K)
                n_o = max(K // 2, min(MAXP, K - 8))
                co, jo = orders[:n_o], orders[n_o:]
                units = []
                for o in co:
                    a2 = rng.permutation(R)[:2]
                    units.append((grid[a2[0], o], grid[a2[1], o]))
                self.judge = x[:, grid[:, jo].ravel()].mean(axis=1)
            units = np.array(units)
            take = rng.permutation(len(units))
            if len(take) < MAXP:                                                 # never with the bank's layouts
                take = np.concatenate([take, rng.integers(0, len(units), size=MAXP - len(take))])
            self.idx = units[take[:MAXP]]
        self.wa = 0

    def vals(self, move, lo, hi):
        """Scores of MOVE (index in UINet's order) in the chooser's worlds lo..hi-1 (pairs are consecutive)."""
        w = self.idx.reshape(-1)[lo:hi]
        return self.r["x"][move, w].astype(np.float64)

    def spend(self, n):
        self.wa += n


# ------------------------------------------------------------------------------------------------- rules
# A rule is f(draw, state, ctx) -> move index (UINet order). ctx is a dict that lives for one game (the bank).

def r_top1(d, r, ctx):
    return 0


def fix(k, n):
    def f(d, r, ctx):
        kk = min(k, len(r["moves"]))
        s = [d.vals(m, 0, n).sum() for m in range(kk)]
        d.spend(kk * n)
        ctx["n_last"] = n
        return int(np.argmax(s))
    f.__name__ = f"fix-top{k}-{n}"
    return f


def pair_z(a, b, group=2):
    """z of the pair-sum differences (the unit FanBudget's sequential rule uses)."""
    da = a.reshape(-1, group).sum(axis=1) - b.reshape(-1, group).sum(axis=1)
    m = da.mean()
    s = da.std(ddof=1) if len(da) > 1 else 0.0
    if s > 0:
        return m / (s / math.sqrt(len(da)))
    return math.inf if m > 0 else -math.inf if m < 0 else 0.0


def eb_scores(vals, logits, n_w):
    """policies.rule_scores(..., "eb") with lambda rescaled to the world count (fusion_policy / fbtune.policy)."""
    lam = EB["tau2"] / (EB["tau2"] + EB["batch_noise_variance"] * 16 / n_w)
    base = 0
    out = []
    for m, v in enumerate(vals):
        dd = np.log1p(v) - np.log1p(vals[base])
        out.append(lam * dd.mean() + (1 - lam) * EB["gamma"] * (logits[m] - logits[base]))
    return out


def fanbudget(q, rich_sum=False, count=None):
    """The parametrised FanBudget of fbtune.policy (paths, blocks, the sequential rule, the bank), on a Draw.
    RICH_SUM compares the rich path's candidates by plain sums instead of the shrunk log rule."""
    def f(d, r, ctx):
        nm = len(r["moves"])
        p = r["probs"]
        neff = r["neff"]
        bank = ctx.get("bank", 0)
        available = bank + q["income"]
        used = 0
        if neff < q["low_gate"]:
            roots = [0, 1]
            tot = {0: np.zeros(0), 1: np.zeros(0)}
            pos = 0
            if q["low_rule"] == "blocks":
                ev = []
                for _ in range(2):
                    v = [d.vals(m, pos, pos + q["low_block"]) for m in roots]
                    pos += q["low_block"]
                    used += 2 * q["low_block"]
                    for m in roots:
                        tot[m] = np.concatenate([tot[m], v[m]])
                    x, y = v[0].sum(), v[1].sum()
                    ev.append((x - y) / max(x, y, 1))
                if not (min(ev) > q["low_margin"]):
                    v = [d.vals(m, pos, pos + q["low_rest"]) for m in roots]
                    used += 2 * q["low_rest"]
                    for m in roots:
                        tot[m] = np.concatenate([tot[m], v[m]])
            else:
                nb = q["seq_cap"] // q["low_block"]
                for b in range(nb):
                    v = [d.vals(m, pos, pos + q["low_block"]) for m in roots]
                    pos += q["low_block"]
                    used += 2 * q["low_block"]
                    for m in roots:
                        tot[m] = np.concatenate([tot[m], v[m]])
                    if len(tot[0]) // 2 >= q["seq_min"] and b < nb - 1 and abs(pair_z(tot[0], tot[1])) >= q["seq_z"]:
                        break
            choice = 0 if tot[0].sum() >= tot[1].sum() else 1
        else:
            width = min(q["rich_width"], nm)
            rich = neff > q["rich_gate"] and available >= q["rich_lo"] * width and width >= 2
            roots = list(range(width)) if rich else [0, 1]
            want = min(q["rich_hi"], available // len(roots))
            n = (q["rich_hi"] if want >= q["rich_hi"] else q["rich_lo"]) if rich else q["ord_worlds"]
            v = [d.vals(m, 0, n) for m in roots]
            used = len(roots) * n
            if rich and not rich_sum:
                sc = eb_scores(v, [math.log(max(p[m], 1e-30)) for m in roots], n)
            else:
                sc = [x.sum() for x in v]
            choice = int(np.argmax(sc))
        ctx["bank"] = available - used
        d.spend(used)
        ctx["n_last"] = used // len(roots)
        return choice
    return f


DEFAULTS = dict(low_gate=1.25, low_rule="blocks", low_block=4, low_rest=8, low_margin=0.02, seq_z=2.0, seq_min=4,
                seq_cap=16, rich_gate=2.5, rich_width=3, rich_lo=24, rich_hi=32, ord_worlds=16, income=32)
TUNED = dict(DEFAULTS, low_rule="seq", ord_worlds=32, income=64, low_block=8, low_rest=16, rich_lo=48, rich_hi=64)
ORD32 = dict(DEFAULTS, ord_worlds=32, income=64, low_block=8, low_rest=16, rich_lo=48, rich_hi=64)
ORD8 = dict(DEFAULTS, ord_worlds=8, income=16, low_block=2, low_rest=4, rich_lo=12, rich_hi=16)
ORD12 = dict(DEFAULTS, ord_worlds=12)


def sh(k, n1, n2, pmin=0.0):
    """Sequential halving with the proposer's order: top-k (those with probability >= pmin, at least two) on n1
    worlds, the best two on n2."""
    def f(d, r, ctx):
        kk = max(2, min(k, len(r["moves"]), sum(1 for x in r["probs"] if x >= pmin)))
        s = np.array([d.vals(m, 0, n1).sum() for m in range(kk)])
        d.spend(kk * n1)
        if n2 <= n1:
            return int(np.argmax(s))
        keep = list(np.argsort(-s, kind="stable")[:2])
        t = [d.vals(m, 0, n2).sum() for m in keep]
        d.spend(2 * (n2 - n1))
        return int(keep[int(np.argmax(t))])
    f.__name__ = f"sh-top{k}-{n1}-{n2}" + (f"-p{pmin}" if pmin else "")
    return f


def race(k, looks, z, pmin=0.0, tie=None):
    """Successive elimination: top-k start; at each look (worlds a move so far) drop every move whose pair-sum z
    against the leader is <= -z; stop when one is left or at the last look. TIE (a share of the leader's mean): also
    stop when the leader's margin over every survivor is within TIE with |z| below 1 (a practical tie)."""
    def f(d, r, ctx):
        kk = max(2, min(k, len(r["moves"]), sum(1 for x in r["probs"] if x >= pmin)))
        alive = list(range(kk))
        prev = 0
        for n in looks:
            d.spend(len(alive) * (n - prev))
            prev = n
            v = {m: d.vals(m, 0, n) for m in alive}
            lead = max(alive, key=lambda m: (v[m].sum(), -m))
            if n == looks[-1]:
                return lead
            zs = {m: pair_z(v[m], v[lead]) for m in alive if m != lead}
            alive = [lead] + [m for m in alive if m != lead and zs[m] > -z]
            if len(alive) == 1:
                return lead
            if tie is not None:
                mean_lead = v[lead].mean()
                if all(abs(zs[m]) < 1 and (mean_lead - v[m].mean()) <= tie * mean_lead for m in alive if m != lead):
                    return lead
        return lead
    f.__name__ = f"race-top{k}-{'/'.join(map(str, looks))}-z{z}" + (f"-p{pmin}" if pmin else "") + (f"-tie{tie}" if tie else "")
    return f


# ------------------------------------------------------------------------------------------- more rules

def gated(k_hi, n_hi, n_lo, gate, by="neff"):
    """top-k_hi on n_hi worlds where the proposer is unsure (neff, or the third move's probability, above GATE),
    else the top two on n_lo."""
    def f(d, r, ctx):
        p = r["probs"]
        v = r["neff"] if by == "neff" else (p[2] if len(p) > 2 else 0.0)
        k, n = (k_hi, n_hi) if v > gate else (2, n_lo)
        kk = min(k, len(r["moves"]))
        s = [d.vals(m, 0, n).sum() for m in range(kk)]
        d.spend(kk * n)
        return int(np.argmax(s))
    return f


def pmenu(pmin, kmax, n, budget=None):
    """Every move with probability >= pmin (at least two, at most kmax) on n worlds; with BUDGET, the worlds a move
    are BUDGET // width (rounded down to pairs) instead."""
    def f(d, r, ctx):
        p = r["probs"]
        kk = max(2, min(kmax, len(r["moves"]), sum(1 for x in p if x >= pmin)))
        nn = n if budget is None else max(2, min(2 * MAXP, 2 * (budget // kk // 2)))
        s = [d.vals(m, 0, nn).sum() for m in range(kk)]
        d.spend(kk * nn)
        return int(np.argmax(s))
    return f


def sh3(k1, n1, k2, n2, n3, pmin=0.0):
    """Three rounds: top-k1 on n1 worlds, the best k2 on n2, the best two on n3."""
    def f(d, r, ctx):
        kk = max(2, min(k1, len(r["moves"]), sum(1 for x in r["probs"] if x >= pmin)))
        alive = list(range(kk))
        prev = 0
        for keep, n in ((k2, n1), (2, n2), (1, n3)):
            if n > prev:
                d.spend(len(alive) * (n - prev))
                prev = n
            s = np.array([d.vals(m, 0, prev).sum() for m in alive])
            order = np.argsort(-s, kind="stable")
            alive = [alive[i] for i in order[:keep]]
            if len(alive) == 1:
                return int(alive[0])
        return int(alive[0])
    return f


def skip(theta, inner):
    """No search when the proposer's first probability is at least THETA."""
    def f(d, r, ctx):
        if r["probs"][0] >= theta:
            return 0
        return inner(d, r, ctx)
    return f


def est(n, kind, k=2):
    """Top-k on n worlds, compared by another statistic than the sum."""
    def f(d, r, ctx):
        kk = min(k, len(r["moves"]))
        v = [d.vals(m, 0, n) for m in range(kk)]
        d.spend(kk * n)
        if kind == "logpair":
            s = [np.log(np.maximum(x.reshape(-1, 2).mean(axis=1), 1.0)).sum() for x in v]
        elif kind == "log":
            s = [np.log1p(x).sum() for x in v]
        elif kind == "median":
            s = [np.median(x) for x in v]
        elif kind == "trim":                       # 12.5 % trimmed on each side
            t = max(1, n // 8)
            s = [np.sort(x)[t:-t].mean() for x in v]
        elif kind == "sign":                       # paired sign test against the first move, ties to the first
            s = [0.0] + [float(np.sign(x - v[0]).sum()) - 0.5 for x in v[1:]]
        elif kind == "winsor-diff":                # winsorised paired difference (pair sums), ties to the first
            s = [0.0]
            for x in v[1:]:
                dd = (x - v[0]).reshape(-1, 2).sum(axis=1)
                lo, hi = np.quantile(dd, [0.125, 0.875])
                s.append(float(np.clip(dd, lo, hi).mean()))
        else:
            raise ValueError(kind)
        return int(np.argmax(s))
    return f


def shrink(n, gamma, tau, k=2):
    """Posterior mean of each move's relative advantage over the first: a normal prior with mean GAMMA * (logit
    difference) and sd TAU (both as shares of the mean score), the sample's own pair-sum standard error."""
    def f(d, r, ctx):
        kk = min(k, len(r["moves"]))
        v = [d.vals(m, 0, n) for m in range(kk)]
        d.spend(kk * n)
        p = r["probs"]
        scale = max(np.mean([x.mean() for x in v]), 1.0)
        best, arg = 0.0, 0
        for m in range(1, kk):
            dd = (v[m] - v[0]).reshape(-1, 2).mean(axis=1) / scale
            se2 = dd.var(ddof=1) / len(dd) if len(dd) > 1 else 1e9
            prior = gamma * (math.log(max(p[m], 1e-30)) - math.log(max(p[0], 1e-30)))
            post = (dd.mean() * tau * tau + prior * se2) / (tau * tau + se2) if tau > 0 else prior
            if post > best:
                best, arg = post, m
        return arg
    return f


def phased(table, k=2):
    """World count by turns left: TABLE is a list of (turns_left at least, worlds), first match wins."""
    def f(d, r, ctx):
        n = next(w for t, w in table if r["turns_left"] >= t)
        kk = min(k, len(r["moves"]))
        s = [d.vals(m, 0, n).sum() for m in range(kk)]
        d.spend(kk * n)
        return int(np.argmax(s))
    return f


def brace(k, looks, z, gamma, tau, pmin=0.0):
    """A race on shrunk scores. Every alive move's advantage over the most probable alive move gets the normal
    posterior of shrink(); a move is dropped when the leader is ahead of it by Z posterior standard deviations;
    the pick is the highest posterior mean."""
    def f(d, r, ctx):
        p = r["probs"]
        kk = max(2, min(k, len(r["moves"]), sum(1 for x in p if x >= pmin)))
        logit = [math.log(max(p[m], 1e-30)) for m in range(kk)]
        alive = list(range(kk))
        prev = 0
        lead = 0
        for n in looks:
            d.spend(len(alive) * (n - prev))
            prev = n
            v = {m: d.vals(m, 0, n) for m in alive}
            scale = max(float(np.mean([x.mean() for x in v.values()])), 1.0)
            ref = alive[0]
            post, sd = {ref: 0.0}, {ref: 0.0}
            for m in alive[1:]:
                dd = (v[m] - v[ref]).reshape(-1, 2).mean(axis=1) / scale
                se2 = dd.var(ddof=1) / len(dd) if len(dd) > 1 else 1e9
                pr = gamma * (logit[m] - logit[ref])
                post[m] = (dd.mean() * tau * tau + pr * se2) / (tau * tau + se2)
                sd[m] = math.sqrt(tau * tau * se2 / (tau * tau + se2))
            lead = max(alive, key=lambda m: (post[m], -m))
            if n == looks[-1]:
                return lead
            keep = [lead]
            for m in alive:
                if m != lead:
                    s2 = math.sqrt(sd[m] ** 2 + sd[lead] ** 2)
                    if s2 <= 0 or (post[lead] - post[m]) / s2 < z:
                        keep.append(m)
            alive = sorted(keep)
            if len(alive) == 1:
                return lead
        return lead
    return f


def mix_post(dhat, se2, mu0, par):
    """Posterior mean and variance of an advantage with the two-scale prior PAR = (w, tau1, tau2) around MU0."""
    w, t1, t2 = par
    out_m, out_v, ws = [], [], []
    for wc, t in ((w, t1), (1 - w, t2)):
        v = t * t + se2
        ws.append(wc * math.exp(-0.5 * (dhat - mu0) ** 2 / v) / math.sqrt(v))
        k = t * t / v
        out_m.append(mu0 + k * (dhat - mu0))
        out_v.append(k * se2)
    tot = ws[0] + ws[1]
    if tot <= 0:
        return out_m[1], out_v[1]
    p1 = ws[0] / tot
    m = p1 * out_m[0] + (1 - p1) * out_m[1]
    v = p1 * (out_v[0] + (out_m[0] - m) ** 2) + (1 - p1) * (out_v[1] + (out_m[1] - m) ** 2)
    return m, v


def mrace(k, looks, z, fits, lmin=None, drop_first=True, keep_max=None):
    """A race on the two-scale posterior. FITS maps a half of the questions (0, 1) to the prior fitted on the other
    half (cross-fitting), or is one prior for every state. Menu: the proposer's first K moves, or with LMIN every
    move whose log probability is within LMIN of the first's (at least two, at most K). A move is dropped when the
    leader's posterior mean is ahead of its own by Z posterior standard deviations; the pick is the highest
    posterior mean. With KEEP_MAX at most that many moves stay after a look (the leader and the next by posterior
    mean): it bounds a decision's largest cost."""
    def f(d, r, ctx):
        par = fits[r["half"]] if isinstance(fits, dict) and 0 in fits else fits
        g, off, pr = par["gamma"], par["drink_offset"], (par["w"], par["tau1"], par["tau2"])
        p = r["probs"]
        nm = len(r["moves"])
        logit = [math.log(max(x, 1e-30)) for x in p]
        kk = min(k, nm)
        if lmin is not None:
            kk = max(2, min(kk, sum(1 for x in logit if x >= logit[0] - lmin)))
        kk = max(2, kk) if nm >= 2 else 1
        alive = list(range(kk))
        prev = 0
        lead = 0
        for n in looks:
            d.spend(len(alive) * (n - prev))
            prev = n
            v = {m: d.vals(m, 0, n) for m in alive}
            scale = max(float(np.mean([x.mean() for x in v.values()])), 1.0)
            ref = alive[0]
            post, var = {ref: 0.0}, {ref: 0.0}
            for m in alive[1:]:
                dd = (v[m] - v[ref]).reshape(-1, 2).mean(axis=1) / scale
                se2 = dd.var(ddof=1) / len(dd) if len(dd) > 1 else 1e9
                mu0 = g * (logit[m] - logit[ref])
                if r["moves"][ref][0] == "play" and r["moves"][m][0] == "drink":
                    mu0 += off
                elif r["moves"][ref][0] == "drink" and r["moves"][m][0] == "play":
                    mu0 -= off
                post[m], var[m] = mix_post(float(dd.mean()), float(se2), mu0, pr)
            lead = max(alive, key=lambda m: (post[m], -m))
            ctx["n_last"] = n
            if n == looks[-1]:
                return lead
            keep = [lead]
            for m in alive:
                if m != lead:
                    s2 = math.sqrt(var[m] + var[lead])
                    if s2 <= 0 or (post[lead] - post[m]) / s2 < z:
                        keep.append(m)
            if keep_max is not None and len(keep) > keep_max:
                keep = [lead] + sorted((m for m in keep if m != lead), key=lambda m: (-post[m], m))[:keep_max - 1]
            alive = sorted(keep)
            if len(alive) == 1:
                return lead
        return lead
    return f


def carry(inner, fresh=0, stats=None, vote_k=2, min_n=0):
    """Turn-plan reuse. A search call reconciles the worlds of a root move: where they share a public screen they
    must share the next move, chosen between the two moves most of their own lines start with, by the sum of their
    scores (info_search.reconcile). When the game then reaches that screen (the next decision of the same turn,
    nothing new revealed), that comparison has been made already, on the worlds of the previous decision. Here such
    a decision takes the comparison instead of a new search: among the state's stored worlds (as many as the
    previous pick was evaluated on) each world votes for its best move, the two most voted are compared by their
    sums, at no cost. FRESH adds that many new worlds for the two (cost 2 x FRESH). Other decisions go to INNER.
    The stored scores are reconciled root scores; the real comparison uses each world's own line (less reconciled),
    and the votes of a real line come from one search, not from one search a move: the emulation is the kinder."""
    def f(d, r, ctx):
        n0 = ctx.get("n_last", 0)
        if not r.get("cont") or n0 < max(2, min_n):
            return inner(d, r, ctx)
        n0 = min(n0, 2 * MAXP - fresh)
        M = len(r["moves"])
        V = np.stack([d.vals(m, 0, n0) for m in range(M)])
        votes = np.bincount(V.argmax(axis=0), minlength=M)
        cand = sorted(range(M), key=lambda m: (-votes[m], m))[:vote_k]
        cand = [c for c in cand if votes[c] > 0]
        if stats is not None:
            stats["carried"] += 1
            stats["unanimous"] += len(cand) == 1
            stats["vote_top_in_proposer_top2"] += cand[0] < 2
            stats["pair_is_proposer_top2"] += sorted(cand) == [0, 1]
        if len(cand) == 1 and not fresh:
            return cand[0]
        tot = {c: V[c].sum() for c in cand}
        if fresh:
            if len(cand) == 1:                       # a second opinion needs a second move: the proposer's best other
                cand.append(0 if cand[0] != 0 else 1)
                tot[cand[1]] = V[cand[1]].sum()
            for c in cand:
                tot[c] += d.vals(c, n0, n0 + fresh).sum()
            d.spend(len(cand) * fresh)
        return max(cand, key=lambda c: (tot[c], -c))
    return f


def votemenu(n, k=2, add_first=False, fits=None, z=None, looks=None):
    """The root as a reconciliation node. One search a world from the decision itself gives every world's own line
    (N searches); the K moves most lines start with are the candidates (with ADD_FIRST the proposer's first move
    too); each is scored on all N worlds, a world reusing its own line where it starts with that move, so a
    candidate costs N minus its votes. The pick is the best sum (with FITS, the best posterior mean under the
    two-scale prior, advantages measured against the most voted move). Votes here are each world's best stored
    move (one search a move), kinder than one search a world."""
    def f(d, r, ctx):
        M = len(r["moves"])
        V = np.stack([d.vals(m, 0, n) for m in range(M)])
        votes = np.bincount(V.argmax(axis=0), minlength=M)
        cand = [c for c in sorted(range(M), key=lambda m: (-votes[m], m))[:k] if votes[c] > 0]
        if add_first and 0 not in cand:
            cand.append(0)
        d.spend(n + sum(n - int(votes[c]) for c in cand))
        ctx["n_last"] = n
        if len(cand) == 1:
            return cand[0]
        if fits is None:
            return max(cand, key=lambda c: (V[c].sum(), -c))
        par = fits[r["half"]] if isinstance(fits, dict) and 0 in fits else fits
        g, off, pr = par["gamma"], par["drink_offset"], (par["w"], par["tau1"], par["tau2"])
        logit = [math.log(max(x, 1e-30)) for x in r["probs"]]
        ref = min(cand)                                   # the most probable candidate
        scale = max(float(np.mean([V[c].mean() for c in cand])), 1.0)
        post = {ref: 0.0}
        for m in cand:
            if m == ref:
                continue
            dd = (V[m] - V[ref]).reshape(-1, 2).mean(axis=1) / scale
            se2 = dd.var(ddof=1) / len(dd)
            mu0 = g * (logit[m] - logit[ref])
            if r["moves"][ref][0] == "play" and r["moves"][m][0] == "drink":
                mu0 += off
            elif r["moves"][ref][0] == "drink" and r["moves"][m][0] == "play":
                mu0 -= off
            post[m], _v = mix_post(float(dd.mean()), float(se2), mu0, pr)
        return max(cand, key=lambda m: (post[m], -m))
    return f


def with_screen(inner, q=None):
    """The tuned setting's own screen path where the proposer is sure (neff below its gate), INNER elsewhere."""
    q = dict(TUNED if q is None else q)
    screen = fanbudget(q)

    def f(d, r, ctx):
        if r["neff"] < q["low_gate"]:
            return screen(d, r, ctx)
        return inner(d, r, ctx)
    return f


def kind(a):
    return a[0]


# ------------------------------------------------------------------------------------------------- run

def run(rules, reps=8, seed=1, arms="BD", types_ref=None):
    """Play every rule on every state REPS times. Returns the states, the rule names, mean world-actions and mean
    judged value a state and rule, and (with TYPES_REF) the judged gain over that rule's pick split by the kind of
    change (reference's move kind > rule's move kind), as a sum over states of the mean over repetitions of
    100 * (judge[rule] - judge[ref]) / judge[ref], with the number of changed picks."""
    rows, games = load(arms)
    rng = np.random.default_rng(seed)
    names = list(rules)
    S = len(rows)
    pos = {id(r): i for i, r in enumerate(rows)}
    wa = np.zeros((len(names), S))
    val = np.zeros((len(names), S))
    types = [collections.defaultdict(lambda: [0.0, 0.0]) for _ in names]
    j0 = names.index(types_ref) if types_ref else None
    for g in games.values():
        for rep in range(reps):
            ctxs = [dict() for _ in names]
            for r in g:
                base = Draw(r, rng)
                i = pos[id(r)]
                picks = []
                for j, nm in enumerate(names):
                    base.wa = 0
                    c = rules[nm](base, r, ctxs[j])
                    wa[j, i] += base.wa / reps
                    val[j, i] += base.judge[c] / reps
                    picks.append(c)
                if j0 is not None:
                    c0 = picks[j0]
                    for j, c in enumerate(picks):
                        if c != c0:
                            t = types[j][kind(r["moves"][c0]) + ">" + kind(r["moves"][c])]
                            t[0] += 100 * (base.judge[c] - base.judge[c0]) / max(base.judge[c0], 1.0) / reps
                            t[1] += 1 / reps
    return rows, names, wa, val, [dict(t) for t in types]


def table(rows, names, wa, val, ref="control", boot=2000, seed=7, strata=None):
    """Mean cost and gain against REF, with a bootstrap over questions (the cluster) for the gain."""
    j0 = names.index(ref)
    c = np.array([r["c"] for r in rows])
    qs = sorted({r["q"] for r in rows})
    qi = np.array([qs.index(r["q"]) for r in rows])
    sel = np.ones(len(rows), bool) if strata is None else np.array([strata(r) for r in rows])
    rng = np.random.default_rng(seed)
    out = []
    g = 100 * (val / val[j0] - 1)                     # % of the reference pick's judged value, a decision
    # question sums for the cluster bootstrap
    Q = len(qs)
    cnt = np.bincount(qi[sel], minlength=Q).astype(float)
    draws = rng.integers(0, Q, size=(boot, Q))
    for j, nm in enumerate(names):
        gs = np.bincount(qi[sel], weights=g[j][sel], minlength=Q)
        bs = gs[draws].sum(axis=1) / np.maximum(cnt[draws].sum(axis=1), 1)
        out.append(dict(rule=nm, wa=wa[j][sel].mean(), wa_x=wa[j][sel].mean() / wa[j0][sel].mean(),
                        cpu_x=(wa[j][sel] * c[sel]).sum() / (wa[j0][sel] * c[sel]).sum(),
                        gain=g[j][sel].mean(), lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5)))
    return out


def show(tab, title=""):
    if title:
        print(title)
    print(f"{'rule':44s} {'wa/dec':>7s} {'wa x':>6s} {'CPU x':>6s} {'gain % a decision [95 %]':>30s}")
    for t in tab:
        print(f"{t['rule']:44s} {t['wa']:7.1f} {t['wa_x']:6.2f} {t['cpu_x']:6.2f} "
              f"{t['gain']:+8.3f} [{t['lo']:+.3f}, {t['hi']:+.3f}]")

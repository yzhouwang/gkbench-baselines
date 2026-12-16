"""The two-action searches of PLAN.md section 2, as one player with switches.

Every decision starts from the network's top move a0; the only challenger is its second move a1 (ties to the lower
legal tuple). Modes:

  cv    Candidate A: W_EST paired worlds to the canonical leaf give the value difference; when the budget table
        affords M >= M_MIN more worlds, those are played to the end too and correct it (a control variate):
            d = mean(dV, W_EST worlds) + mean(dG - dV, M worlds),   var = s2(dV)/W_EST + s2(dG - dV)/M
            switch iff d - t(1-alpha, Welch nu) * sqrt(var) - beta * log(p(a0)/p(a1)) > delta
        otherwise the value-only rule: switch iff mean(dV) - beta * log(p(a0)/p(a1)) > tau[stratum]
        (no tau for the stratum: no value-only switch).
  v     the value-only rule at every opened screen (no rollouts).
  roll  Arch 4, the value-free control: M paired worlds played to the end,
            switch iff mean(dG) - t(1-alpha, M-1) * sd/sqrt(M) - beta * log(p(a0)/p(a1)) > delta.

The root gate (no evaluation spent, so no selection into the estimates): search only if p(a0) < theta and
p(a1) >= pmin. Worlds of the two batches come from different streams of the screen's hash ("est", "cv"); "eval"
and "coin" are further streams. Costs are counted in network evaluations; ``cap`` evaluations a decision is a hard
limit past which the decision is a0 (deterministic, no clock). ``soft`` wall seconds does the same by the clock
(timed replays only; a trigger is counted).

Persistence (single-factor arms): ``one_per_turn`` allows one applied switch a turn. ``fort`` keeps, after an applied
switch, the challenger's estimated value and the hash of the next public screen; while the screens that follow in
the same turn match the prediction (no draw), a new switch must also show a fresh value above the kept one. With a
top-move continuation the kept line's next move is the network's top move there, so the incumbent itself does not
change (EXECUTION.md section 2).

Controls: ``null`` computes everything and never switches; ``shuffle`` flips the sign of every world's value
difference by a coin (a value with no information); ``p_swap`` applies an accepted switch with that probability.
"""
from __future__ import annotations

import hashlib
import json
import math
import time
from dataclasses import asdict, dataclass, field

import numpy as np

from rls import core as C
from rls.core import G


@dataclass
class Cfg:
    mode: str = "cv"
    theta: float = 0.90
    pmin: float = 0.02
    w_est: int = 16
    m_max: int = 16
    m_min: int = 4
    m_fixed: int = 0                 # roll: this many worlds whatever the table says (0: the table)
    budget: int = 450                # evaluations a decision the tables plan for
    cap: int = 650                   # evaluations a decision, hard
    beta: float = 0.03
    delta: float = 0.0
    alpha: float = 0.10
    tau: dict = field(default_factory=dict)       # stratum -> threshold of the value-only rule
    cost_leaf: dict = field(default_factory=dict)  # turns left -> evaluations a paired world to the leaf
    cost_end: dict = field(default_factory=dict)   # turns left -> evaluations a paired world from the leaf on
    one_per_turn: bool = False
    fort: bool = False
    null: bool = False
    shuffle: bool = False
    p_swap: float = 1.0
    eval_worlds: int = 0             # D0-3: worlds of the "eval" stream that read an accepted switch's advantage
    soft: float = 0.0                # wall seconds a decision (0: no clock)
    batch: int = 16
    logit_scale: float = 1.0         # an exported proposer file's scale (1: a PyTorch checkpoint)

    @staticmethod
    def load(path_or_dict, **over):
        d = dict(path_or_dict) if isinstance(path_or_dict, dict) else json.loads(open(path_or_dict).read())
        d.update(over)
        for k in ("cost_leaf", "cost_end"):
            d[k] = {int(t): float(v) for t, v in (d.get(k) or {}).items()}
        return Cfg(**d)

    def digest(self):
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True).encode()).hexdigest()[:16]


def stratum(tl, a0, a1):
    return ("late" if tl <= 3 else "early") + "/" + ("card" if C.kind(a0) == C.kind(a1) == "card" else "timing")


def _cost(table, tl, default):
    if tl in table:
        return table[tl]
    if not table:
        return default
    near = min(table, key=lambda t: (abs(t - tl), t))
    return table[near]


class Player:
    def __init__(self, net, cfg: Cfg):
        self.net, self.cfg = net, cfg
        self.runner = C.Runner(net, batch=cfg.batch)
        self.begin()

    def begin(self):
        self.turn_switched = None        # the turn of the last applied switch
        self.kept = None                 # fort: (hash of the predicted next screen, value kept)
        self.n_applied = 0               # applied switches so far in this game
        self.log = []

    # -- how many paired worlds the tables afford at this screen
    def m_for(self, tl):
        c = self.cfg
        leaf = _cost(c.cost_leaf, tl, 4.0)
        full = leaf + _cost(c.cost_end, tl, 6.0 * tl)
        if c.mode == "roll":
            return c.m_fixed or max(0, min(c.m_max, int(c.budget // full)))
        return max(0, min(c.m_max, int((c.budget - c.w_est * leaf) // full)))

    def _predict(self, b, move, world):
        """Hash of the next public screen if MOVE reveals nothing (same turn, pile unchanged), else None."""
        ln = C.Line(b, world.clone(), move)
        if ln.bad or ln.x.finished or ln.drew or ln.x.session.turn != ln.root_turn:
            return None
        return C.screen_hash(ln.x.obs())

    def decide(self, b, legal):
        """-> (move, record of the decision)."""
        c, run = self.cfg, self.runner
        t0 = time.monotonic()
        obs = b.obs()
        run.trim()
        start = run.evals
        order, p, _v = C.root_policy(self.net, obs, legal, c.logit_scale)
        run.evals += 1
        a0, a1 = legal[order[0]], legal[order[1]]
        p0, p1 = float(p[order[0]]), float(p[order[1]])
        tl, turn = C.turns_left(obs), int(obs["exam"]["turn"])
        rec = dict(tl=tl, p0=round(p0, 4), p1=round(p1, 4), st=stratum(tl, a0, a1), open=0, sw=0, ap=0,
                   prior=self.n_applied, inturn=int(self.turn_switched == turn))
        kept = self.kept if (c.fort and self.kept and self.kept[0] == C.screen_hash(obs)) else None
        self.kept = None

        def out(move):
            rec["evals"] = run.evals - start
            if c.fort and kept and move == a0 and not rec.get("ap"):        # the kept line goes on: carry its value
                h = self._predict(b, a0, C.worlds(b, obs, "fort", 1)[0])
                self.kept = (h, kept[1]) if h else None
            return move, rec

        if not (p0 < c.theta and p1 >= c.pmin):
            return out(a0)
        if c.one_per_turn and self.turn_switched == turn:
            rec["held"] = 1
            return out(a0)
        rec["open"] = 1
        run.limit = start + c.cap
        run.deadline = (t0 + c.soft) if c.soft else None      # the rollouts stop at the soft clock
        prior = math.log(max(p0, 1e-12) / max(p1, 1e-12))
        value_ch = None
        try:
            dv = res = dg = None
            if c.mode in ("cv", "v"):
                first = C.pairs(b, C.worlds(b, obs, "est", c.w_est), [a0, a1])
                flat = first[0] + first[1]
                run.to_leaf(flat)
                if run.cut or any(ln.bad or ln.over or ln.v is None for ln in flat):
                    rec["abstain"] = "clock" if run.cut_clock else "cut" if run.cut else "line"
                    return out(a0)
                dv = np.asarray([y.v - x.v for x, y in zip(*first)])
                if c.shuffle:
                    coin = C.stream(obs, "placebo")
                    dv = dv * np.asarray([1.0 if coin.random() < 0.5 else -1.0 for _ in dv])
                value_ch = float(np.mean([y.v for y in first[1]]))
            m = self.m_for(tl) if c.mode != "v" else 0
            if c.soft and time.monotonic() - t0 > c.soft:
                rec["abstain"] = "clock"
                return out(a0)
            if c.mode == "roll" or (c.mode == "cv" and m >= c.m_min):
                second = C.pairs(b, C.worlds(b, obs, "cv", m), [a0, a1])
                flat = second[0] + second[1]
                if c.mode == "cv":
                    run.to_leaf(flat)
                    dv2 = np.asarray([(y.v if y.v is not None else 0.0) - (x.v if x.v is not None else 0.0)
                                      for x, y in zip(*second)])
                    if c.shuffle:
                        dv2 = dv2 * np.asarray([1.0 if coin.random() < 0.5 else -1.0 for _ in dv2])
                run.to_end(flat)
                if run.cut or any(ln.bad or ln.over or not ln.x.finished for ln in flat):
                    rec["abstain"] = "clock" if run.cut_clock else "cut" if run.cut else "line"
                    return out(a0)
                dg = np.asarray([C.log_score(y.x.score) - C.log_score(x.x.score) for x, y in zip(*second)])
                if c.mode == "roll":
                    d, var, nu = float(dg.mean()), float(dg.var(ddof=1) / m) if m > 1 else 0.0, m - 1
                    value_ch = float(np.mean([C.log_score(y.x.score) for y in second[1]]))
                else:
                    res = dg - dv2
                    v1, v2 = float(dv.var(ddof=1) / len(dv)), float(res.var(ddof=1) / m) if m > 1 else 0.0
                    d, var = float(dv.mean() + res.mean()), v1 + v2
                    nu = var ** 2 / max(v1 ** 2 / (len(dv) - 1) + v2 ** 2 / max(m - 1, 1), 1e-300) if var > 0 else 1
                    value_ch += float(np.mean([C.log_score(y.x.score) - y.v for y in second[1] if y.v is not None]))
                bound = C.t_quantile(1 - c.alpha, nu) * math.sqrt(var) if (var > 0 and c.alpha < 0.5) else 0.0
                stat = d - bound - c.beta * prior
                rec.update(rule="cv" if c.mode == "cv" else "roll", m=m, d=round(d, 5), se=round(math.sqrt(var), 5),
                           stat=round(stat, 5))
                switch = stat > c.delta
            else:
                tau = c.tau.get(rec["st"], c.tau.get("all"))
                stat = float(dv.mean()) - c.beta * prior
                rec.update(rule="v", d=round(float(dv.mean()), 5), stat=round(stat, 5))
                switch = tau is not None and stat > tau
            if c.soft and time.monotonic() - t0 > c.soft:
                rec["abstain"] = "clock"
                return out(a0)
            if switch and kept is not None and not (value_ch is not None and value_ch > kept[1] + c.delta):
                rec["fort_held"] = 1
                switch = False
            rec["sw"] = int(switch)
            if switch and c.eval_worlds:                  # D0-3: the switch's advantage on worlds it did not see
                ev = C.pairs(b, C.worlds(b, obs, "eval", c.eval_worlds), [a0, a1])
                keep_limit, run.limit = run.limit, None
                run.to_end(ev[0] + ev[1])
                run.limit = keep_limit
                ok = [(x, y) for x, y in zip(*ev) if x.x.finished and y.x.finished and not (x.bad or y.bad)]
                if ok:
                    rec["adv"] = round(float(np.mean([C.log_score(y.x.score) - C.log_score(x.x.score)
                                                      for x, y in ok])), 5)
            apply = switch and not c.null and (c.p_swap >= 1.0 or C.stream(obs, "coin").random() < c.p_swap)
            if apply:
                rec["ap"] = 1
                self.turn_switched = turn
                self.n_applied += 1
                if c.fort and value_ch is not None:
                    h = self._predict(b, a1, C.worlds(b, obs, "fort", 1)[0])
                    self.kept = (h, value_ch) if h else None
                return out(a1)
            return out(a0)
        finally:
            run.limit, run.cut = None, False
            run.deadline, run.cut_clock = None, False

    def play(self, unit):
        b = G.battle(unit["question"], unit["seed"])
        self.begin()
        moves, n_dec, n_forced, dcpu, dwall = [], 0, 0, [], []
        e0 = self.runner.evals
        while not b.finished:
            legal = [tuple(x) for x in b.legal()]
            if len(legal) == 1:
                a = legal[0]
                n_forced += 1
            else:
                t, w = time.process_time(), time.monotonic()
                a, rec = self.decide(b, legal)
                dcpu.append(time.process_time() - t)
                dwall.append(time.monotonic() - w)
                self.log.append(rec)
                n_dec += 1
            b.step(a)
            moves.append(list(a))
            if len(moves) > 1024:
                raise ValueError("more than 1024 steps")
        L = self.log
        return dict(score=int(b.score), decisions=n_dec, forced=n_forced,
                    opened=sum(r["open"] for r in L), switches=sum(r["sw"] for r in L),
                    applied=sum(r["ap"] for r in L), abstain=sum(1 for r in L if "abstain" in r),
                    by_rule={k: sum(1 for r in L if r.get("rule") == k) for k in ("cv", "v", "roll")},
                    evals=self.runner.evals - e0, evals_max=max((r["evals"] for r in L), default=0),
                    dec_cpu_max=round(max(dcpu, default=0.0), 3), dec_wall_max=round(max(dwall, default=0.0), 3),
                    over_wall=sum(1 for x in dwall if x >= 10.0),
                    opens=[{k: r[k] for k in ("tl", "st", "p0", "p1", "rule", "m", "d", "se", "stat", "sw", "ap",
                                              "adv", "abstain", "fort_held", "evals", "prior", "inturn") if k in r}
                           for r in L if r["open"]],
                    moves=hashlib.sha1(json.dumps(moves).encode()).hexdigest())

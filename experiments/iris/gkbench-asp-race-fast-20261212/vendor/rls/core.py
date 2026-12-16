"""Shared pieces of the RL-native search (PLAN.md section 2).

Everything here reads public information only. A decision's worlds come from ``rl.rollout.public_worlds``: the draw
pile is sorted (the true order is gone), then the SDK's public sampler redraws the order and the random state with
numbers from a hash of the public screen and a stream tag. The SDK's sampler pins no position, so the plan's
"pinned positions" is the empty set here; the hosted context gives the screen and not the history, so the screen is
the seed's input, as in the released search (``decision_seed(ctx.obs)``).

Value: the checkpoint's public quantile head predicts log(max(score, floor)) - 13 at quantiles .1 .25 .5 .75 .9
(rl/ppo.py). ``value_of`` integrates the five by the trapezoid rule with constant tails and adds the 13 back, so a
leaf value and a finished game's ``log_score`` are on one scale.

The canonical leaf of a move in a world (PLAN.md section 2, Candidate A point 2): the move is played, the network's
top move plays the rest of the current turn, and the leaf is the first decision (two or more legal moves) after that
turn has ended, which is after the next turn's draw, or the end of the game. The value head was trained on decisions
only (the trainer plays forced moves itself), so a screen with one legal move is never a leaf.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import random
import sys
import time
from pathlib import Path

import numpy as np

PRL = Path(os.environ.get("PRL_REPO") or Path(__file__).resolve().parents[2] / "gkbench-policy-rl-20261208")
if str(PRL) not in sys.path:
    sys.path.append(str(PRL))

from rl import game as G          # noqa: E402
from rl import rollout as R       # noqa: E402

FLOOR = 100
SHIFT = 13.0
QW = np.array([0.175, 0.2, 0.25, 0.2, 0.175])


def value_of(q) -> float:
    return float(np.dot(np.asarray(q, np.float64), QW)) + SHIFT


def log_score(score) -> float:
    return math.log(max(int(score), FLOOR))


def obs_text(obs) -> str:
    return json.dumps(obs, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def stream(obs, tag) -> random.Random:
    """The random numbers of one stream of a decision: a function of the public screen and the tag alone."""
    return random.Random(hashlib.sha256(f"rls-v1:{tag}:{obs_text(obs)}".encode()).hexdigest())


def screen_hash(obs) -> str:
    return hashlib.sha256(obs_text(obs).encode()).hexdigest()[:24]


def turns_left(obs) -> int:
    """Turns still to play, the current one included."""
    return int(obs["exam"]["limit"]) - int(obs["exam"]["turn"]) + 1


def kind(move) -> str:
    return "card" if move[0] == "play" else "timing"          # timing: end the turn, or a drink


def root_policy(net, obs, legal, scale=1.0):
    """-> (order of legal indexes by the network, probabilities by legal index, value of the screen).
    SCALE: what the file's logits were multiplied by at export (a proposer file of the released search); the
    probabilities are the network's own, softmax(logits / scale)."""
    logits, v = net.forward([net.compact(obs)])
    row = np.asarray(logits[0][:len(legal)], np.float64) / scale
    p = np.exp(row - row.max())
    p /= p.sum()
    order = sorted(range(len(legal)), key=lambda i: (-float(row[i]), legal[i]))
    return order, p, value_of(v[0])


class Line:
    """One simulated continuation: a battle on a sampled world, with the search's counters."""
    __slots__ = ("x", "root_turn", "bad", "leaf", "v", "evals", "drew", "over", "pend")

    def __init__(self, b, world, move):
        self.x = R._line(b, world)
        self.root_turn = b.session.turn
        self.bad = False
        self.leaf = False        # stopped at its canonical leaf (or the game's end)
        self.v = None            # the leaf's value on the log-score scale
        self.evals = 0           # network evaluations spent on this line
        self.drew = False        # the pile changed inside the root's turn (a draw before the leaf)
        self.over = False        # more in-turn decisions than the depth cap
        self.pend = None         # the leaf's legal moves and logits, kept for to_end
        self.step(move)

    def step(self, move):
        x = self.x
        try:
            pile = len(x.session.deck.deck)
            x.step(move)
            if not x.finished and x.session.turn == self.root_turn and len(x.session.deck.deck) != pile:
                self.drew = True
        except Exception as e:
            if not R._refused(e):
                raise
            self.bad = True

    @property
    def done(self):
        return self.bad or self.x.finished

    def past_turn(self):
        return self.x.finished or self.x.session.turn != self.root_turn


class Runner:
    """Greedy continuation of many lines in lockstep; counts every network evaluation (the search's cost unit)."""

    def __init__(self, net, batch=16, depth_cap=40):
        self.net, self.batch, self.depth_cap = net, int(batch), int(depth_cap)
        self.evals = 0
        self.limit = None            # stop (and set cut) before the evaluation count passes this
        self.cut = False
        self.deadline = None         # wall clock (time.monotonic) after which a rollout stops and sets cut
        self.cut_clock = False
        self.max_rows = 40000

    def trim(self):
        table = self.net.enc.table
        if len(table.rows) > self.max_rows:
            table.reset()
            if hasattr(self.net, "_emb"):
                self.net._emb = None

    def forward(self, obs_list):
        out_l, out_v = [], []
        for lo in range(0, len(obs_list), self.batch):
            self.trim()
            part = [self.net.enc.compact(o) for o in obs_list[lo:lo + self.batch]]
            logits, v = self.net.forward(part)
            out_l.extend(logits)
            out_v.extend(v)
        self.evals += len(obs_list)
        return out_l, out_v

    def _ask(self, lines):
        """Play forced moves; -> the lines that stand at a decision, with its legal moves and screen."""
        asked = []
        for ln in lines:
            x = ln.x
            try:
                while not x.finished:
                    legal = [tuple(a) for a in x.legal()]
                    if len(legal) > 1:
                        break
                    ln.step(legal[0])
                    if ln.bad:
                        break
                if ln.bad or x.finished:
                    continue
                asked.append((ln, legal, self.observation(x)))
            except Exception as e:
                if not R._refused(e):
                    raise
                ln.bad = True
        return asked

    @staticmethod
    def observation(battle):
        return battle.obs()

    def to_leaf(self, lines):
        """Every line to its canonical leaf; sets line.v. A line over the depth cap is marked and stops."""
        live = [ln for ln in lines if not ln.done]
        depth = 0
        while live:
            asked = self._ask(live)
            if not asked:
                break
            if self.deadline is not None and time.monotonic() > self.deadline:
                self.cut = self.cut_clock = True
                break
            if self.limit is not None and self.evals + len(asked) > self.limit:
                self.cut = True
                break
            logits, vals = self.forward([o for _, _, o in asked])
            nxt = []
            for (ln, legal, _o), row, v in zip(asked, logits, vals):
                ln.evals += 1
                if ln.past_turn():
                    ln.leaf, ln.v, ln.pend = True, value_of(v), (legal, row)
                    continue
                if depth >= self.depth_cap:
                    ln.over = True
                    continue
                ln.step(legal[G.greedy_index(np.asarray(row[:len(legal)], np.float64), legal)])
                if not ln.done:
                    nxt.append(ln)
            live = nxt
            depth += 1
        for ln in lines:
            if not ln.bad and ln.x.finished and ln.v is None:
                ln.leaf, ln.v = True, log_score(ln.x.score)

    def to_end(self, lines):
        """Every line to the end of its game with the network's top move (a leaf's own evaluation is reused)."""
        live = []
        for ln in lines:
            if ln.done or ln.over:
                continue
            if ln.pend is not None:
                legal, row = ln.pend
                ln.pend = None
                ln.step(legal[G.greedy_index(np.asarray(row[:len(legal)], np.float64), legal)])
                if ln.done:
                    continue
            live.append(ln)
        while live:
            asked = self._ask(live)
            if not asked:
                break
            if self.deadline is not None and time.monotonic() > self.deadline:
                self.cut = self.cut_clock = True
                break
            if self.limit is not None and self.evals + len(asked) > self.limit:
                self.cut = True
                break
            logits, _ = self.forward([o for _, _, o in asked])
            nxt = []
            for (ln, legal, _o), row in zip(asked, logits):
                ln.evals += 1
                ln.step(legal[G.greedy_index(np.asarray(row[:len(legal)], np.float64), legal)])
                if not ln.done:
                    nxt.append(ln)
            live = nxt


def worlds(b, obs, tag, count):
    return R.public_worlds(b.session, stream(obs, tag), count)


def pairs(b, ws, moves):
    """Lines of every move on every world: out[j][i] is move j on world i (each on its own copy)."""
    return [[Line(b, w.clone(), m) for w in ws] for m in moves]


# -- Student's t quantile without SciPy (the switch rule's Welch bound)

def _betacf(a, b, x):
    tiny, c, d = 1e-300, 1.0, 1.0 - (a + b) * x / (a + 1.0)
    d = 1.0 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((a + m2 - 1) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (a + b + m) * x / ((a + m2) * (a + m2 + 1))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-13:
            break
    return h


def _betainc(a, b, x):
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    ln = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x)
    if x < (a + 1.0) / (a + b + 2.0):
        return math.exp(ln) * _betacf(a, b, x) / a
    return 1.0 - math.exp(ln) * _betacf(b, a, 1.0 - x) / b


def t_cdf(t, nu):
    x = nu / (nu + t * t)
    tail = 0.5 * _betainc(nu / 2.0, 0.5, x)
    return 1.0 - tail if t >= 0 else tail


def t_quantile(p, nu):
    """The P quantile (0.5 < P < 1) of Student's t with NU degrees of freedom (NU may be fractional)."""
    nu = max(float(nu), 1.0)
    lo, hi = 0.0, 1.0
    while t_cdf(hi, nu) < p:
        hi *= 2.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if t_cdf(mid, nu) < p:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)

"""Test B (PLAN.md sections 9 and 25.3): a public rollout search with the network as the continuation.

At a decision with two or more legal moves the network's top TOP moves are the candidates. W hidden worlds are made
from the public state alone: the draw pile is put in a canonical order (by card number, as the released search does
with the judge's scrubbed world), then the SDK's public sampler (``gkbench.worlds.sample_world``) redraws the pile's
order and the game's random state, with random numbers that come from a hash of the public screen. The same W worlds
serve every candidate. In each world the candidate is played and then the network plays its own top move to the end
of the game, reading only that world's public screen. The candidate with the highest mean log score is played (the
board's number is a geometric mean over deals; a score under 100 counts as 100, the floor of rl/stats.py);
``objective="mean"`` takes the highest mean score instead. A tie goes to the move the network ranks higher.

A world in which the engine refuses a state (NativeUnsupported) is left out for every candidate; with no world left
the network's top move is played.

No value head, no cut depth, no clock: this is the first form of the plan. CPU seconds of each decision are recorded.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import time

import numpy as np

from rl import game as G


FLOOR = 100


def _refused(e) -> bool:
    return type(e).__name__ == "NativeUnsupported"


def _order(card):
    number = card["number"]
    return isinstance(number, str), str(number).zfill(12)


def public_worlds(session, rng, count):
    """COUNT worlds that are a function of the public state and RNG alone (the true order is sorted away first)."""
    from gkbench.worlds import sample_world
    base = session.clone()
    base.edit(lambda view: view.deck.deck.sort(key=_order))
    return [sample_world(base, rng) for _ in range(count)]


def _line(b, session):
    """A battle on SESSION with B's public bookkeeping (the round's fixed context, the cards played this turn)."""
    x = object.__new__(type(b))
    x.loadout, x.meta, x.exam = b.loadout, b.meta, b.exam
    x.session = session
    x.played = list(b.played)
    x._turn, x.steps = b._turn, b.steps
    x.bad = False
    return x


def screen_seed(obs) -> str:
    text = json.dumps(obs, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(("prl-rollout-v1:" + text).encode()).hexdigest()


class RolloutPlayer:
    def __init__(self, net, worlds=8, top=3, objective="log", batch=64, check=False):
        if objective not in ("mean", "log"):
            raise ValueError("objective is mean or log")
        self.net, self.worlds, self.top, self.objective, self.batch = net, int(worlds), int(top), objective, int(batch)
        self.check = check
        self.steps = 0
        self.max_rows = 40000

    # The encoder memoises a table row for every distinct thing it has seen (a card that grows adds rows), and a
    # compact sample holds row numbers. The table is therefore emptied only between batches, never inside one.
    def _trim(self):
        table = self.net.enc.table
        if len(table.rows) > self.max_rows:
            table.reset()
            if hasattr(self.net, "_emb"):
                self.net._emb = None

    def _compact(self, obs):
        return self.net.enc.compact(obs)

    # -- the continuation: every line to its end with the network's top move, in lockstep
    def _advance(self, lines):
        live = [x for x in lines if not x.finished and not x.bad]
        while live:
            self._trim()
            ask, asked = [], []
            for x in live:
                try:
                    legal = [tuple(a) for a in x.legal()]
                    while len(legal) == 1:
                        x.step(legal[0])
                        if x.finished:
                            break
                        legal = [tuple(a) for a in x.legal()]
                    if x.finished:
                        continue
                    ask.append(self._compact(x.obs()))
                    asked.append((x, legal))
                except Exception as e:
                    if not _refused(e):
                        raise
                    x.bad = True
            for lo in range(0, len(ask), self.batch):
                logits, _v = self.net.forward(ask[lo:lo + self.batch])
                for (x, legal), row in zip(asked[lo:lo + self.batch], logits):
                    row = np.asarray(row[:len(legal)], np.float64)
                    try:
                        x.step(legal[G.greedy_index(row, legal)])
                    except Exception as e:
                        if not _refused(e):
                            raise
                        x.bad = True
                    self.steps += 1
            live = [x for x, _ in asked if not x.finished and not x.bad]

    def decide(self, b, legal):
        """-> (move, its rank in the network's order, worlds used)."""
        obs = b.obs()
        self._trim()
        logits, _v = self.net.forward([self._compact(obs)])
        row = np.asarray(logits[0][:len(legal)], np.float64)
        order = sorted(range(len(legal)), key=lambda i: (-float(row[i]), legal[i]))
        menu = [legal[i] for i in order[:self.top]]
        worlds = public_worlds(b.session, random.Random(screen_seed(obs)), self.worlds)
        if self.check:
            seen = _line(b, worlds[0]).obs()
            if seen != obs:
                raise AssertionError("a sampled world shows another screen than the game")
        lines = []
        for m in menu:
            for w in worlds:
                x = _line(b, w.clone())
                try:
                    x.step(m)
                except Exception as e:
                    if not _refused(e):
                        raise
                    x.bad = True
                lines.append(x)
        self._advance(lines)
        n = self.worlds
        good = [i for i in range(n) if not any(lines[j * n + i].bad for j in range(len(menu)))]
        if not good:
            return menu[0], 0, 0
        vals = []
        for j in range(len(menu)):
            sc = [int(lines[j * n + i].score) for i in good]
            vals.append(sum(sc) / len(sc) if self.objective == "mean"
                        else sum(math.log(max(s, FLOOR)) for s in sc) / len(sc))
        best = max(range(len(menu)), key=lambda j: (vals[j], -j))
        return menu[best], best, len(good)

    def play(self, unit):
        b = G.battle(unit["question"], unit["seed"])
        moves, n_dec, n_forced, changed, lost, dcpu = [], 0, 0, 0, 0, []
        self.steps = 0
        while not b.finished:
            legal = [tuple(x) for x in b.legal()]
            if len(legal) == 1:
                a = legal[0]
                n_forced += 1
            else:
                t = time.process_time()
                a, rank, used = self.decide(b, legal)
                dcpu.append(round(time.process_time() - t, 2))
                changed += rank != 0
                lost += self.worlds - used
                n_dec += 1
            b.step(a)
            moves.append(list(a))
            if len(moves) > 1024:
                raise ValueError("more than 1024 steps")
        return dict(score=int(b.score), decisions=n_dec, forced=n_forced, changed=changed, lost_worlds=lost,
                    steps=self.steps, dec_cpu_max=max(dcpu, default=0.0), dcpu=dcpu,
                    moves=hashlib.sha1(json.dumps(moves).encode()).hexdigest())

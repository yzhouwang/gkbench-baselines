#!/usr/bin/env python3
"""A racing early rule as a test arm of the cross (PLAN.md section 11; the probe is search/headroom.py).

    cd TREE/gkbench-rl-search-20261208 && PRL_REPO=TREE/gkbench-policy-rl-20261208 PMX_REPO=... env/run.sh HOST \
        /ABS/search/race.py --host HOST --panel rls-dev-hif --kmin 4 --arm NAME --ckpt aug.pt --model aug.ta.onnx \
        --late pmx:wl2 --cfg params/roll8-1turn.json --k 3 --out DIR --shard I/N [--race '{"cap": 64}'] [--clock 10]

Without --race the game is the installed cross itself (rls/cross.py's CrossPlayer, nothing changed): the
comparison arm, on the same shards. With --race (a JSON of the fields of Race below; '{}' is the default rule) the
decisions with LO to HI turns left are made by the race and every other decision as in the cross (its own early
rule further from the end, the late search in the last K turns).

The race at a screen (the rule search/headroom_read.py calls "capped race", read on the probe's rows):
  - the candidates are the network's first K legal moves; the network's first move is the incumbent
  - worlds come in blocks of BLOCK public worlds (stream "race<n>" of the screen's hash), every candidate still in
    plays every world of the block to the end of the game with the network's top move (rls/core.py Runner.to_end)
  - after a block, with w worlds played: a candidate whose paired mean lies more than Z standard errors behind the
    leader's is dropped; of two candidates with the same result on every world so far the network's later one is
    dropped
  - the budget is CAP_EVALS network evaluations a decision (and at most CAP lines): before the first block a line
    is taken to cost SLOPE[plan] x turns-left evaluations, afterwards what the lines so far cost on average; when
    the budget left does not cover every candidate still in, the incumbent and the best others by mean so far
    stay; under two candidates' worth of budget left, or WMAX worlds played, or one candidate left, the race ends.
    A block that would take the decision past HARD x CAP_EVALS is cut by the runner and not used (the race ends)
  - the move is the network's preferred one among the candidates still in (so the network's first move is left
    only when it was dropped by the margin)
  - a world on which a line fails is left out for every candidate; with a soft clock (--clock) a block the clock
    cut is not used and the race ends there
No seed is read by the rule: worlds are functions of the public screen. Rows are the cross's own ledger rows with
the race's counters added (race_*), one a game; a rerun skips the keys already there.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

REPO = Path(os.environ["RLS_REPO"])
sys.path.insert(0, str(REPO))

from rls import core as C                          # noqa: E402
from rls.core import G                             # noqa: E402
from rls.cross import CrossPlayer, Late            # noqa: E402
from rls.play import panel_units                   # noqa: E402
from rls.search import Cfg, stratum                # noqa: E402


@dataclass
class Race:
    lo: int = 4              # the race decides at screens with LO to HI turns left
    hi: int = 6
    k: int = 6               # candidates: the network's first K legal moves
    z: float = 1.0           # a candidate more than Z standard errors behind the leader is dropped
    block: int = 8           # worlds a block
    cap: int = 192           # lines a decision, at most
    cap_evals: int = 700     # network evaluations a decision, at most (0: lines only)
    hard: float = 1.25       # the runner cuts a block that takes the decision past HARD x CAP_EVALS
    slope: dict = field(default_factory=lambda: {"4": 4.0, "3": 3.0, "2": 3.4})   # exam.plan -> evaluations a line a turn left
    wmax: int = 32           # worlds a decision, at most
    batch: int = 48          # the rollouts' batch

    def digest(self):
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True).encode()).hexdigest()[:16]


class RacePlayer(CrossPlayer):
    def __init__(self, net, cfg, late, k, race: Race, clock=0.0):
        super().__init__(net, cfg, late, k, clock)
        self.race = race

    def decide(self, b, legal):
        obs = b.obs()
        tl = C.turns_left(obs)
        if not (self.race.lo <= tl <= self.race.hi):
            return super().decide(b, legal)
        return self.race_decide(b, legal, obs, tl)

    def race_decide(self, b, legal, obs, tl):
        c, r, run = self.cfg, self.race, self.runner
        t0, c0 = time.monotonic(), time.process_time()
        run.trim()
        start = run.evals
        order, p, _v = C.root_policy(self.net, obs, legal, c.logit_scale)
        run.evals += 1
        cand = [legal[i] for i in order[:r.k]]
        p0, p1 = float(p[order[0]]), float(p[order[1]])
        turn = int(obs["exam"]["turn"])
        rec = dict(tl=tl, p0=round(p0, 4), p1=round(p1, 4), st=stratum(tl, cand[0], cand[1]), open=1, sw=0, ap=0,
                   prior=self.n_applied, inturn=int(self.turn_switched == turn), race=1)
        self.kept = None
        alive = list(range(len(cand)))
        S = {j: [] for j in alive}                      # log scores by candidate, the same worlds in the same order
        used = w = n_block = 0
        e_prior = float(r.slope.get(str(obs["exam"].get("plan")), 4.0)) * tl
        run.batch = r.batch
        run.deadline = (t0 + c.soft) if c.soft else None
        if r.cap_evals:
            run.limit = start + 1 + int(r.hard * r.cap_evals)
        try:
            while n_block * r.block < r.wmax and len(alive) > 1:
                fit = (r.cap - used) // r.block
                if r.cap_evals:
                    spent = run.evals - start - 1
                    e = max(spent / used, 0.5) if used else e_prior
                    fit = min(fit, int((r.cap_evals - spent) // (r.block * e)))
                if fit < 2:
                    break
                if fit < len(alive):
                    rest = sorted(alive[1:], key=lambda j: (-float(np.mean(S[j])) if w else 0.0, j))
                    alive = sorted([alive[0]] + rest[:fit - 1])
                lines = C.pairs(b, C.worlds(b, obs, f"race{n_block}", r.block), [cand[j] for j in alive])
                n_block += 1
                run.to_end([ln for row in lines for ln in row])
                used += len(alive) * r.block
                if run.cut:                             # the clock or the hard limit: this block is not used
                    rec["cut"] = 1
                    rec["cut_by"] = "clock" if run.cut_clock else "limit"
                    break
                ok = [i for i in range(r.block)
                      if all(row[i].x.finished and not row[i].bad and not row[i].over for row in lines)]
                for row, j in zip(lines, alive):
                    S[j].extend(C.log_score(row[i].x.score) for i in ok)
                w += len(ok)
                if w < 2:
                    continue
                lead = min(alive, key=lambda j: (-float(np.mean(S[j])), j))
                keep = []
                for j in alive:
                    if j == lead:
                        keep.append(j)
                        continue
                    d = np.asarray(S[lead]) - np.asarray(S[j])
                    if not d.any():                     # the same result on every world so far
                        if j < lead:                    # keep the network's preferred one of the two
                            keep = [x for x in keep if x != lead] + [j]
                            lead = j
                        continue
                    if float(d.mean()) > r.z * float(d.std(ddof=1)) / math.sqrt(w):
                        continue
                    keep.append(j)
                if lead not in keep:
                    keep.append(lead)
                alive = sorted(keep)
        finally:
            run.limit, run.cut = None, False
            run.deadline, run.cut_clock = None, False
            run.batch = c.batch
        j = alive[0]
        if j != 0:
            rec["sw"] = rec["ap"] = 1
            self.n_applied += 1
        rec.update(pick=j, lines=used, w=w, left=len(alive), cands=len(cand), evals=run.evals - start,
                   cpu=round(time.process_time() - c0, 3), wall=round(time.monotonic() - t0, 3))
        return cand[j], rec

    def play(self, unit):
        row = super().play(unit)
        R = [x for x in self.log if x.get("race")]
        row.update(race_n=len(R), race_sw=sum(x["ap"] for x in R), race_lines=sum(x["lines"] for x in R),
                   race_evals=sum(x["evals"] for x in R), race_cut=sum(x.get("cut", 0) for x in R),
                   race_cpu=round(sum(x["cpu"] for x in R), 2), race_cpu_max=round(max((x["cpu"] for x in R), default=0.0), 2),
                   races=[[x["tl"], x["cands"], x["lines"], x["w"], x["left"], x["pick"], x["p0"], x["evals"], x["cpu"]]
                          for x in R])
        return row


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--panel", required=True)
    p.add_argument("--arm", required=True)
    p.add_argument("--ckpt", required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--cfg", required=True)
    p.add_argument("--race", default=None, help="a JSON of Race's fields ('{}': the default rule); omitted: the cross itself")
    p.add_argument("--k", type=int, default=3)
    p.add_argument("--clock", type=float, default=0.0)
    p.add_argument("--late", default="s2")
    p.add_argument("--host", default=None)
    p.add_argument("--out", required=True)
    p.add_argument("--kmin", type=int, default=0)
    p.add_argument("--kmax", type=int, default=None)
    p.add_argument("--shard", default="0/1")
    p.add_argument("--limit", type=int, default=None)
    a = p.parse_args()
    cfg = Cfg.load(a.cfg, soft=a.clock - 2.0) if a.clock else Cfg.load(a.cfg)
    race = Race(**json.loads(a.race)) if a.race is not None else None
    if race is not None:
        assert race.lo > a.k and race.k >= 2 and race.block >= 2 and race.cap >= 2 * race.block, race
        assert not race.cap_evals or race.hard >= 1.0, race
    if a.clock:
        a.arm = f"{a.arm}-c{a.clock:g}"
    ckpt = Path(a.ckpt).resolve(strict=True)
    model = Path(a.model).resolve(strict=True)
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    i, n = (int(x) for x in a.shard.split("/"))
    units = [u for u in panel_units(a.panel) if a.kmin <= u["k"] and (a.kmax is None or u["k"] < a.kmax)][i::n]
    if a.limit:
        units = units[:a.limit]
    path = out / f"{a.panel}.{a.arm}.{i}of{n}.jsonl"
    done = set()
    if path.exists():
        for line in path.read_text().splitlines():
            try:
                done.add(json.loads(line)["key"])
            except Exception:
                pass
    G.setup()
    import torch
    torch.set_num_threads(1)
    late = Late(a.host, model, a.late) if a.k > 0 else None
    net = G.Net(ckpt)
    player = RacePlayer(net, cfg, late, a.k, race, a.clock) if race is not None else CrossPlayer(net, cfg, late, a.k, a.clock)
    extra = dict(model=ckpt.name, proposer=model.name, cfg=cfg.digest(), mode=cfg.mode,
                 race=race.digest() if race is not None else None)
    if late:
        extra.update(model_sha=late.info["model_sha"], s2_code=late.info["code_sha"], late=a.late)
    if not done:
        (out / f"{a.panel}.{a.arm}.cfg.json").write_text(json.dumps(
            dict(asdict(cfg), late_k=a.k, race=asdict(race) if race is not None else None), indent=1, sort_keys=True) + "\n")
    n_ok = n_ref = 0
    t_all = time.perf_counter()
    for u in units:
        if u["key"] in done:
            continue
        row = {k: u[k] for k in ("key", "panel", "set", "question", "family", "part", "k", "seed")}
        row["arm"] = a.arm
        c0 = time.process_time()
        try:
            row.update(status="ok", **player.play(u))
            n_ok += 1
        except Exception as e:
            if type(e).__name__ != "NativeUnsupported":
                raise
            row.update(status=f"refused:{str(e)[:160]}")
            n_ref += 1
        row["cpu"] = round(time.process_time() - c0 + row.get("helper_cpu", 0.0), 3)
        row.update(extra)
        with open(path, "a") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    if late:
        late.close()
    print(f"SHARD-DONE {a.panel} {a.arm} {i}/{n} games={n_ok} refused={n_ref} already={len(done)} "
          f"wall={time.perf_counter() - t_all:.0f}s", flush=True)


if __name__ == "__main__":
    sys.exit(main())

"""The early x late cross (EXECUTION.md sections 6 to 8): an RL-native arm at decisions with more than K turns left,
the released search with the network as proposer in the last K turns (as step0/s2mix.py --phase late plays them).

    env/run.sh mac rls/cross.py --panel P --arm NAME --ckpt CKPT.pt --model FILE.ta.onnx --cfg params/ARM.json
        --host mac|ws|lap [--k 3] --out DIR [--kmin K] [--kmax K] [--shard I/N] [--limit N]

No interpreter here has PyTorch and the released search's packages together, so the released search runs in a
helper process (rls/late_server.py under PRL_PY=ort, started through the policy-RL study's env/HOST.sh) that
follows the game on its own SDK referee: every move is sent to it, the legal moves are compared at each of its
decisions and the scores at the end; a difference is an error. One of the two processes works at a time.
--k 0 never asks the helper (the game is the RL-native arm's own); --cfg params/top.json with --k 3 is the arm
`late`. Rows: the RL-native player's fields for the early decisions, the mixer's for the late ones (s2_decisions,
off_top); cpu and dec_cpu_max include the helper's search time.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path

REPO = Path(os.environ.get("RLS_REPO") or Path(__file__).resolve().parents[1])
sys.path.insert(0, str(REPO))

from rls import core as C                 # noqa: E402
from rls.core import G                    # noqa: E402
from rls.play import panel_units          # noqa: E402
from rls.search import Cfg, Player        # noqa: E402



class NativeUnsupported(Exception):
    """A deal the helper's kernel refuses; the name is the one the main loop writes as a refused row."""


class Late:
    """The helper process and its line protocol."""

    def __init__(self, host, model, kind="s2"):
        env = dict(os.environ, PRL_PY="ort", RLS_REPO=str(REPO))
        launcher = C.PRL / "env" / f"{host}_ort.sh"            # the laptop's onnxruntime environment has its own file
        if not launcher.exists():
            launcher = C.PRL / "env" / f"{host}.sh"
        if kind.startswith("pmx:"):                            # the Pro Max study's search, by its own launcher
            pmx = Path(os.environ.get("PMX_REPO") or REPO.parent / "gkbench-pro-max-20261208")
            launcher = pmx / "env" / f"{host}.sh"
            env["PMX_MODEL_FILE"] = str(model)
        self.kind = kind
        self.p = subprocess.Popen([str(launcher), str(REPO / "rls/late_server.py"), str(model), kind],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env, text=True, bufsize=1)
        self.info = self._read()
        if not self.info.get("ready"):
            raise RuntimeError(f"the helper did not start: {self.info}")

    def _read(self):
        line = self.p.stdout.readline()
        if not line:
            raise RuntimeError("the helper ended")
        r = json.loads(line)
        if "error" in r:
            raise ValueError(f"helper: {r['error']}")
        if "refused" in r:                                     # the helper's kernel refuses this deal (EXECUTION.md 11.4)
            raise NativeUnsupported(r["refused"])
        return r

    def ask(self, **m):
        self.p.stdin.write(json.dumps(m) + "\n")
        self.p.stdin.flush()
        return self._read()

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(timeout=20)
        except Exception:
            self.p.kill()


class CrossPlayer(Player):
    def __init__(self, net, cfg, late, k, clock=0.0, grouped=False):
        super().__init__(net, cfg)
        self.late, self.k, self.clock = late, int(k), float(clock)
        self.grouped = grouped
        if grouped:
            from rls.grouped_rollout import GroupedRunner
            self.runner = GroupedRunner(net, cfg.batch)

    def decide(self, battle, legal):
        if self.grouped:
            self.runner.cache.clear()
        return super().decide(battle, legal)

    def play(self, unit):
        qid, seed = unit["question"], int(unit["seed"])
        late = self.late
        b = G.battle(qid, seed)
        if late:
            late.ask(op="begin", q=qid, seed=seed)
        self.begin()
        moves, n_dec, n_forced, dcpu, dwall = [], 0, 0, [], []
        n_early = n_s2 = n_diff = fresh = n_cut = 0
        helper_cpu = 0.0
        e0 = self.runner.evals
        while not b.finished:
            legal = [tuple(x) for x in b.legal()]
            if len(legal) == 1:
                a = legal[0]
                n_forced += 1
            else:
                tl = C.turns_left(b.obs())
                t, w = time.process_time(), time.monotonic()
                if tl > self.k:
                    a, rec = self.decide(b, legal)
                    self.log.append(rec)
                    n_early += 1
                    dcpu.append(time.process_time() - t)
                else:
                    r = late.ask(op="decide", legal=[list(x) for x in legal], clock=self.clock)
                    n_cut += r.get("cut", 0)
                    a = tuple(r["a"])
                    fresh += r["fresh"]
                    n_s2 += 1
                    n_diff += bool(r["top"]) and a != tuple(r["top"])
                    helper_cpu += r["cpu"]
                    dcpu.append(time.process_time() - t + r["cpu"])
                dwall.append(time.monotonic() - w)
                n_dec += 1
            b.step(a)
            if late:
                late.ask(op="step", a=list(a))
            moves.append(list(a))
            if len(moves) > 1024:
                raise ValueError("more than 1024 steps")
        if late:
            end = late.ask(op="end")
            if not end["finished"] or int(end["score"]) != int(b.score):
                raise ValueError(f"the two paths end differently on {unit['key']}")
        L = self.log
        return dict(score=int(b.score), decisions=n_dec, forced=n_forced, early=n_early,
                    opened=sum(r["open"] for r in L), switches=sum(r["sw"] for r in L),
                    applied=sum(r["ap"] for r in L),
                    evals=self.runner.evals - e0, evals_max=max((r["evals"] for r in L), default=0),
                    dec_cpu_max=round(max(dcpu, default=0.0), 3), dec_wall_max=round(max(dwall, default=0.0), 3),
                    over_wall=sum(1 for x in dwall if x >= (self.clock or 10.0)),
                    over_host=sum(1 for x in dwall if x > self.clock * 1.2 + 0.05) if self.clock else 0,
                    clock=self.clock, clock_abstain=sum(1 for r in L if r.get("abstain") == "clock"), late_cut=int(n_cut),
                    s2_decisions=n_s2, off_top=n_diff, fresh=int(fresh), late_k=self.k,
                    helper_cpu=round(helper_cpu, 3),
                    moves=hashlib.sha1(json.dumps(moves).encode()).hexdigest())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--panel", required=True)
    p.add_argument("--arm", required=True)
    p.add_argument("--ckpt", required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--cfg", required=True)
    p.add_argument("--k", type=int, default=3)
    p.add_argument("--clock", type=float, default=0.0, help="wall seconds a decision (the hosted rule); early rollouts stop 2 s before")
    p.add_argument("--late", default="s2", help="the late search: s2 (the released one) or pmx:ARM (a Pro Max arm)")
    p.add_argument("--group-rollouts", action="store_true", help="use the Pro public projection and share identical rollout screens")
    p.add_argument("--fast-early", action="store_true", help="use fused attention and prune final-layer queries, with stock inference at roots and near ties")
    p.add_argument("--host", default=None, help="mac, ws or lap: whose env/HOST.sh starts the helper (needed if k > 0)")
    p.add_argument("--out", required=True)
    p.add_argument("--kmin", type=int, default=0)
    p.add_argument("--kmax", type=int, default=None)
    p.add_argument("--shard", default="0/1")
    p.add_argument("--limit", type=int, default=None)
    a = p.parse_args()
    if a.group_rollouts:
        a.arm += "-grouped"
    if a.fast_early:
        a.arm += "-fast"
    cfg = Cfg.load(a.cfg, soft=a.clock - 2.0) if a.clock else Cfg.load(a.cfg)
    if a.clock:                      # a timed replay: its own arm label, not reproducible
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
    net_class = G.Net
    if a.fast_early:
        from rls.fast_net import GuardedCrossNet
        net_class = GuardedCrossNet
    player = CrossPlayer(net_class(ckpt), cfg, late, a.k, a.clock, grouped=a.group_rollouts)
    extra = dict(model=ckpt.name, proposer=model.name, cfg=cfg.digest(), mode=cfg.mode)
    if late:
        extra.update(model_sha=late.info["model_sha"], s2_code=late.info["code_sha"], late=a.late)
    if not done:
        (out / f"{a.panel}.{a.arm}.cfg.json").write_text(
            json.dumps(dict(asdict(cfg), late_k=a.k), indent=1, sort_keys=True) + "\n")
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

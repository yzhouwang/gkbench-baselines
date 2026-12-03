"""FanBudget-copy labels for the size pilot (PILOT.md §1): FanBudget's own move at every decision of its own play.

    gen_d.py UNITS.json OUT.jsonl.gz --workers W [--limit N] [--reverse] [--peer-file PEER.txt] [--recycle R]

A unit is one fresh deal of one question (seed from the unit key). Frozen FanBudget (UINet 2.1 proposer, one thread,
fixed work, bank reset per game) plays it from the start. Every decision with two or more legal moves is recorded:
no world is drawn for a label and nothing recorded sees the deal beyond what FanBudget's own play used. Two machines
share one unit list as in gen_r.py (--reverse on one, OUT.started, env/peer_sync.sh, expiring claims, the closing
sweep); OUT.manifest.json pins the units, the code and FanBudget's freeze, and a resumed run with others is refused.

One gzip JSON line per unit:
  {"key", "idx", "origin" (question), "collection", "family", "split", "seed", "final", "cpu_fan", "moves",
   "decisions": [{"i", "obs", "a" (FanBudget's move, index into obs["legal"]), "move", "p21" (2.1's probabilities),
   "fan" (FanBudget's meta: neff, allocation, width, sampled_worlds, initial_credit, final_credit, early_stop)}]}
"""
from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import sys
import time
from pathlib import Path

import common as C

_W: dict = {}


def _init(started, peer):
    C.setup_engine()
    _W.update(fan=C.fan(threads=1), net21=C.ProposerNet(C.MODEL_21, C.SHA_21, threads=1), started=started, peer=peer)


def run_unit(unit):
    key, qid, seed = unit["key"], unit["question"], unit["seed"]
    if C.taken_by_peer(_W["peer"], key):
        return dict(key=key, skipped=True)
    C.mark_started(_W["started"], key)
    f, net21 = _W["fan"], _W["net21"]
    f.bank = 0
    ref = C.referee(qid, seed)
    decisions = []
    cpu_rec = 0.0

    def record(r, action, meta):
        nonlocal cpu_rec
        if meta is None:
            return
        t0 = time.process_time()
        obs = r.obs()
        legal = [tuple(a) for a in obs["legal"]]
        fan_meta = {k: meta.get(k) for k in ("neff", "allocation", "width", "sampled_worlds", "initial_credit",
                                             "final_credit", "early_stop")}
        decisions.append(dict(i=r.decisions, obs=obs, a=legal.index(tuple(action)), move=list(action),
                              p21=net21.probabilities(obs), fan=fan_meta))
        cpu_rec += time.process_time() - t0

    t0 = time.process_time()
    moves = C.play_fan(ref, qid, seed, f, record=record)
    total = time.process_time() - t0
    C.trim_heap()
    return dict(key=key, idx=unit["idx"], origin=qid, collection=unit["collection"], family=unit["family"],
                split=unit["split"], seed=seed, final=int(ref.score), cpu_fan=round(total - cpu_rec, 3),
                cpu_record=round(cpu_rec, 3), moves=moves, decisions=decisions)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("units")
    p.add_argument("out")
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--reverse", action="store_true")
    p.add_argument("--peer-file", default=None)
    p.add_argument("--recycle", type=int, default=8,
                   help="units a worker plays before it is replaced (its memory is freed only on exit)")
    a = p.parse_args()
    files = [str(Path(u).resolve()) for u in a.units.split(",")]                 # the engine changes the cwd
    a.out = str(Path(a.out).resolve())
    units = [u for f in files for u in json.loads(Path(f).read_bytes())["units"]]
    if len({u["key"] for u in units}) != len(units):
        raise SystemExit("duplicate unit keys")
    C.manifest_check(a.out, dict(tool="gen_d", units={Path(f).name: C.sha(f) for f in files}, model21_sha=C.SHA_21,
                                 fusion_freeze_sha=C.sha(C.FUSION_FREEZE), code=C.code_shas("gen_d.py")))
    done = {row["key"] for row in C.read_jsonl_gz(a.out, repair=True)}
    if a.reverse:
        units = units[::-1]
    peer = str(Path(a.peer_file).resolve()) if a.peer_file else None
    print(f"units {len(units)} done {len(done)} workers {a.workers} reverse {a.reverse}", flush=True)
    t0 = time.time()

    def log(row, n):
        print(f"{time.strftime('%H:%M:%S')} {n} {row['key']} dec {len(row['decisions'])} cpu_fan {row['cpu_fan']:.1f} "
              f"wall {time.time() - t0:.0f}s", flush=True)

    ctx = mp.get_context("spawn")
    with ctx.Pool(a.workers, initializer=_init, initargs=(a.out + ".started", peer), maxtasksperchild=a.recycle) as pool:
        written, skipped, failed = C.shared_passes(pool, run_unit, units, a.out, peer, log, limit=a.limit)
    print(f"DONE gen_d {a.out} written {written} skipped (peer) {skipped} failed {failed} wall {time.time() - t0:.0f}s",
          flush=True)


if __name__ == "__main__":
    sys.exit(main())

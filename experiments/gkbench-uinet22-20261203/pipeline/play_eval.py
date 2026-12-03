"""Evaluation games on fresh deals: FanBudget with the 2.1 proposer and with a candidate proposer, and each network
alone as a greedy player, all from the same deals (E2, E3 of PLAN.md; also the identity check and the power pilot).

    play_eval.py UNITS.json OUT.jsonl.gz --model ONNX --model-sha SHA --workers W --rr-max N [--limit N]
                 [--reverse] [--peer-file PEER.txt]

Two machines can share the units as in gen_r.py (--reverse on one; OUT.started, env/peer_sync.sh, expiring claims and
the closing sweep); a pair of games always runs on one machine.

Units with rr < N (each collection's first N in round-robin order: a balanced set). Arm order is counterbalanced:
on units whose sha256(key) is even, the candidate plays first (FanBudget and greedy alike). One gzip JSON line per
unit: {"key", "question", "collection", "family", "seed", "order", "fan21", "fan22", "greedy21", "greedy22",
"cpu_fan21", "cpu_fan22", "moves_fan21", "moves_fan22", "first_diff", "alloc_fan21", "alloc_fan22"}. cpu_fan* is
the process CPU of the whole FanBudget game: its decisions, the screened world it is handed at each decision, and
the referee's own steps. alloc_* counts FanBudget's allocations (screen / ordinary / expanded / forced), early stops,
world-actions and the mean neff over its non-forced decisions. Both FanBudget arms are the frozen FanBudget (fixed
work, one thread, no deadline, bank reset per game); only the proposer's ONNX differs. Progress lines carry no
scores. OUT.manifest.json pins the units, the model and the code; a resumed run with others is refused.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import multiprocessing as mp
import sys
import time
from pathlib import Path

import common as C

_W: dict = {}


def _init(model, model_sha, started, peer):
    C.setup_engine()
    _W.update(fan21=C.fan(threads=1), fan22=C.fan(threads=1, model=model, model_sha=model_sha),
              net21=C.ProposerNet(C.MODEL_21, C.SHA_21, threads=1), net22=C.ProposerNet(model, model_sha, threads=1),
              started=started, peer=peer)





def candidate_first(key):
    return hashlib.sha256(key.encode()).digest()[-1] % 2 == 0


def fan_game(u, arm):
    f = _W[arm]
    f.bank = 0
    r = C.referee(u["question"], u["seed"])
    alloc = dict(screen=0, ordinary=0, expanded=0, forced=0, early_stop=0, world_actions=0, neff_sum=0.0)

    def record(_r, _a, meta):
        if meta is None:
            alloc["forced"] += 1
            return
        alloc[meta["allocation"]] += 1
        alloc["early_stop"] += int(meta.get("early_stop", 0))
        alloc["world_actions"] += int(meta.get("world_actions", 0))
        alloc["neff_sum"] += float(meta.get("neff", 0.0))

    t0 = time.process_time()
    moves = C.play_fan(r, u["question"], u["seed"], f, record=record)
    cpu = round(time.process_time() - t0, 3)
    C.trim_heap()
    return int(r.score), cpu, moves, alloc


def run_unit(u):
    if C.taken_by_peer(_W["peer"], u["key"]):
        return dict(key=u["key"], skipped=True)
    C.mark_started(_W["started"], u["key"])
    out = dict(key=u["key"], question=u["question"], collection=u["collection"], family=u["family"], seed=u["seed"],
               rr=u["rr"])
    first22 = candidate_first(u["key"])
    out["order"] = "22-first" if first22 else "21-first"
    for arm in (("fan22", "fan21") if first22 else ("fan21", "fan22")):
        out[arm], out["cpu_" + arm], out["moves_" + arm], out["alloc_" + arm] = fan_game(u, arm)
    a, b = out["moves_fan21"], out["moves_fan22"]
    out["first_diff"] = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), None if a == b else min(len(a), len(b)))
    for arm in (("greedy22", "greedy21") if first22 else ("greedy21", "greedy22")):
        net = _W["net22"] if arm == "greedy22" else _W["net21"]
        out[arm] = C.play_greedy(C.referee(u["question"], u["seed"]), net)
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("units")
    p.add_argument("out")
    p.add_argument("--model", required=True)
    p.add_argument("--model-sha", required=True)
    p.add_argument("--workers", type=int, required=True)
    p.add_argument("--rr-max", type=int, required=True)
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--reverse", action="store_true")
    p.add_argument("--peer-file", default=None)
    p.add_argument("--recycle", type=int, default=25,
                   help="units a worker plays before it is replaced (its memory is freed only on exit)")
    p.add_argument("--amend-code", default=None,
                   help="resume under changed code (reason recorded in the manifest's code_history)")
    a = p.parse_args()
    a.units, a.out = str(Path(a.units).resolve()), str(Path(a.out).resolve())   # the engine changes the cwd
    if C.sha(a.model) != a.model_sha:
        raise SystemExit("model sha mismatch")
    units = [u for u in json.loads(Path(a.units).read_bytes())["units"] if u["rr"] < a.rr_max]
    C.manifest_check(a.out, dict(tool="play_eval", units=Path(a.units).name, units_sha=C.sha(a.units), rr_max=a.rr_max,
                                 model_sha=a.model_sha, model21_sha=C.SHA_21, fusion_freeze_sha=C.sha(C.FUSION_FREEZE),
                                 code=C.code_shas("play_eval.py")), amend=a.amend_code)
    done = {row["key"] for row in C.read_jsonl_gz(a.out, repair=True)}
    if a.reverse:
        units = units[::-1]
    peer = str(Path(a.peer_file).resolve()) if a.peer_file else None
    print(f"units {len(units)} done {len(done)} model {a.model} reverse {a.reverse}", flush=True)
    t0 = time.time()

    def log(row, n):
        print(f"{time.strftime('%H:%M:%S')} {n} {row['key']} wall {time.time() - t0:.0f}s", flush=True)

    with mp.get_context("spawn").Pool(a.workers, initializer=_init,
                                      initargs=(a.model, a.model_sha, a.out + ".started", peer),
                                      maxtasksperchild=a.recycle) as pool:
        written, skipped, failed = C.shared_passes(pool, run_unit, units, a.out, peer, log, limit=a.limit)
    print(f"DONE play_eval {a.out} written {written} skipped (peer) {skipped} failed {failed} wall {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    sys.exit(main())

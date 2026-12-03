"""States from FanBudget's own play, each non-forced decision labelled by fair rollouts ("R" labels).

    gen_r.py UNITS.json[,UNITS2.json,...] OUT.jsonl.gz --workers W --worlds K --label-share S --continuation ONNX --continuation-sha SHA
             [--limit N] [--reverse] [--peer-file PEER.txt]

Two machines can share one unit list: one runs it forward, the other with --reverse. Each worker appends a unit's key
and the time to OUT.started before it plays it; a sync loop (env/peer_sync.sh) copies the other machine's done and
started keys into PEER.txt, and a worker skips a unit the peer has done or started within the last 45 minutes. After
its pass, a run sweeps until every unit is done here or by the peer, playing units whose peer start has expired: it
reaches its done-line whether or not the peer reports again. Outputs are merged by key afterwards
(pipeline/split_labels.py, the first file's row kept if both played a unit).

Every setting is explicit; OUT.manifest.json records them with the hashes of the units, the continuation, the code
and FanBudget's freeze, and a resumed run with any other setting is refused.

A unit is one fresh deal of one question (seed from the unit key). FanBudget (frozen, UINet 2.1 proposer, one
thread, fixed work) plays the deal from the start. At each decision with more than one legal move, before FanBudget
moves, every legal move is played in K screen-compatible worlds (the SDK sampler: pile order, RNG and seed redrawn;
the same K worlds for every move), and the continuation network (member G3a of 2.1 in PLAN.md) plays each copy to the end
from its public screen alone. q[a][k] is that copy's final score. Nothing in a label sees the true deal: the worlds
are drawn from the screen, and the continuation reads only screens.

One gzip JSON line per unit, in uinet.gen's episode shape plus the unit's keys:
  {"key", "idx", "origin" (question), "collection", "family", "split", "seed", "final", "cpu_fan", "cpu_label",
   "moves" (FanBudget's whole game, for replays),
   "decisions": [{"i", "obs", "q", "a" (FanBudget's move, index), "move" (its legal tuple), "p21" (2.1's
   probabilities, full precision), "fan" (FanBudget's meta: neff, allocation, width, sampled_worlds, initial_credit,
   final_credit, early_stop), "cpu"}]}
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


def _init(worlds, share, continuation, cont_sha, started, peer):
    C.setup_engine()
    _W.update(fan=C.fan(threads=1), net21=C.ProposerNet(C.MODEL_21, C.SHA_21, threads=1),
              cont=C.ProposerNet(continuation, cont_sha, threads=1), worlds=worlds, share=share, started=started,
              peer=peer)





def labelled(key, i, share):
    return share >= 1.0 or C.int_seed(f"uinet22:share:{key}:{i}") < share * 0x7FFFFFFF


def label_state(ref, key, worlds, cont):
    obs = ref.obs()
    legal = [tuple(a) for a in obs["legal"]]
    q = []
    for a in legal:
        row = []
        for k in range(worlds):
            r = C.world(ref, f"uinet22:w:{key}:{ref.decisions}:{k}")
            r.step(a)
            row.append(int(r.score) if r.finished else C.play_greedy(r, cont))
        q.append(row)
    return q


def run_unit(unit):
    key, qid, seed = unit["key"], unit["question"], unit["seed"]
    if C.taken_by_peer(_W["peer"], key):
        return dict(key=key, skipped=True)
    C.mark_started(_W["started"], key)
    f, net21, cont, K = _W["fan"], _W["net21"], _W["cont"], _W["worlds"]
    f.bank = 0
    ref = C.referee(qid, seed)
    decisions = []
    cpu_label = 0.0

    def record(r, action, meta):
        nonlocal cpu_label
        if meta is None or not labelled(key, r.decisions, _W["share"]):
            return
        t0 = time.process_time()
        obs = r.obs()
        legal = [tuple(a) for a in obs["legal"]]
        q = label_state(r, key, K, cont)
        dt = time.process_time() - t0
        cpu_label += dt
        fan_meta = {k: meta.get(k) for k in ("neff", "allocation", "width", "sampled_worlds", "initial_credit",
                                             "final_credit", "early_stop")}
        decisions.append(dict(i=r.decisions, obs=obs, q=q, a=legal.index(tuple(action)), move=list(action),
                              p21=net21.probabilities(obs), fan=fan_meta, cpu=round(dt, 3)))
        C.trim_heap()

    t0 = time.process_time()
    moves = C.play_fan(ref, qid, seed, f, record=record)
    total = time.process_time() - t0
    C.trim_heap()
    return dict(key=key, idx=unit["idx"], origin=qid, collection=unit["collection"], family=unit["family"],
                split=unit["split"], seed=seed, final=int(ref.score), cpu_fan=round(total - cpu_label, 3),
                cpu_label=round(cpu_label, 3), worlds=K, moves=moves, decisions=decisions)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("units")
    p.add_argument("out")
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--worlds", type=int, required=True)
    p.add_argument("--label-share", type=float, required=True)
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--continuation", required=True)
    p.add_argument("--continuation-sha", required=True)
    p.add_argument("--reverse", action="store_true")
    p.add_argument("--peer-file", default=None)
    p.add_argument("--recycle", type=int, default=8,
                   help="units a worker plays before it is replaced (its memory is freed only on exit)")
    p.add_argument("--amend-code", default=None,
                   help="resume under changed code (reason recorded in the manifest's code_history)")
    a = p.parse_args()
    files = [str(Path(u).resolve()) for u in a.units.split(",")]                 # the engine changes the cwd
    a.out = str(Path(a.out).resolve())
    if C.sha(a.continuation) != a.continuation_sha:
        raise SystemExit("continuation sha mismatch")
    units = [u for f in files for u in json.loads(Path(f).read_bytes())["units"]]   # in the order given
    if len({u["key"] for u in units}) != len(units):
        raise SystemExit("duplicate unit keys")
    C.manifest_check(a.out, dict(tool="gen_r", units={Path(f).name: C.sha(f) for f in files}, worlds=a.worlds,
                                 label_share=a.label_share, continuation_sha=a.continuation_sha, model21_sha=C.SHA_21,
                                 fusion_freeze_sha=C.sha(C.FUSION_FREEZE), code=C.code_shas("gen_r.py")), amend=a.amend_code)
    done = {row["key"] for row in C.read_jsonl_gz(a.out, repair=True)}
    if a.reverse:
        units = units[::-1]
    peer = str(Path(a.peer_file).resolve()) if a.peer_file else None
    print(f"units {len(units)} done {len(done)} workers {a.workers} worlds {a.worlds} reverse {a.reverse}", flush=True)
    t0 = time.time()

    def log(row, n):
        print(f"{time.strftime('%H:%M:%S')} {n} {row['key']} final {row['final']} dec {len(row['decisions'])} "
              f"cpu_fan {row['cpu_fan']:.1f} cpu_label {row['cpu_label']:.1f} wall {time.time() - t0:.0f}s", flush=True)

    ctx = mp.get_context("spawn")
    with ctx.Pool(a.workers, initializer=_init, initargs=(a.worlds, a.label_share, a.continuation, a.continuation_sha,
                                                          a.out + ".started", peer), maxtasksperchild=a.recycle) as pool:
        written, skipped, failed = C.shared_passes(pool, run_unit, units, a.out, peer, log, limit=a.limit)
    print(f"DONE gen_r {a.out} written {written} skipped (peer) {skipped} failed {failed} wall {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    sys.exit(main())

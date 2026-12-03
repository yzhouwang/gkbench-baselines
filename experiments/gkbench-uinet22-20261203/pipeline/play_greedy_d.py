"""PILOT.md §5 G and H: networks alone (greedy) on the same deals, one game per network a deal.

    play_greedy_d.py UNITS.json OUT.jsonl.gz --nets NAME=ONNX:SHA[,NAME=ONNX:SHA ...] --workers W --rr-max N
                     [--limit N] [--reverse] [--peer-file PEER.txt] [--recycle R]

Units with rr < N. Every network in --nets, and 2.1's release ensemble as "greedy21", plays each deal from the start
with its top move at every screen (ProposerNet.greedy: ties to the lower legal tuple; the network reads only the
public screen). Greedy play is deterministic and arms share nothing, so their order does not matter. Two machines
share the units as play_eval.py does. One gzip JSON line per unit: {"key", "question", "collection", "family", "seed",
"rr", "scores": {arm: final score}, "cpu": {arm: process CPU of the game}}. Progress lines carry no scores.
OUT.manifest.json pins the units, the networks and the code; a resumed run with others is refused.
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


def parse_nets(text):
    nets = {}
    for item in text.split(","):
        name, _, rest = item.partition("=")
        path, _, sha = rest.rpartition(":")
        nets[name] = (str(Path(path).resolve()), sha)
    return nets


def _init(nets, started, peer):
    C.setup_engine()
    _W.update(nets={"greedy21": C.ProposerNet(C.MODEL_21, C.SHA_21, threads=1),
                    **{n: C.ProposerNet(p, s, threads=1) for n, (p, s) in nets.items()}},
              started=started, peer=peer)


def run_unit(u):
    if C.taken_by_peer(_W["peer"], u["key"]):
        return dict(key=u["key"], skipped=True)
    C.mark_started(_W["started"], u["key"])
    out = dict(key=u["key"], question=u["question"], collection=u["collection"], family=u["family"], seed=u["seed"],
               rr=u["rr"], scores={}, cpu={})
    for arm, net in _W["nets"].items():
        t0 = time.process_time()
        out["scores"][arm] = C.play_greedy(C.referee(u["question"], u["seed"]), net)
        out["cpu"][arm] = round(time.process_time() - t0, 3)
    C.trim_heap()
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("units")
    p.add_argument("out")
    p.add_argument("--nets", required=True)
    p.add_argument("--workers", type=int, required=True)
    p.add_argument("--rr-max", type=int, required=True)
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--reverse", action="store_true")
    p.add_argument("--peer-file", default=None)
    p.add_argument("--recycle", type=int, default=25)
    a = p.parse_args()
    a.units, a.out = str(Path(a.units).resolve()), str(Path(a.out).resolve())   # the engine changes the cwd
    nets = parse_nets(a.nets)
    for n, (path, sha) in nets.items():
        if C.sha(path) != sha:
            raise SystemExit(f"sha mismatch: {n}")
    units = [u for u in json.loads(Path(a.units).read_bytes())["units"] if u["rr"] < a.rr_max]
    C.manifest_check(a.out, dict(tool="play_greedy_d", units=Path(a.units).name, units_sha=C.sha(a.units),
                                 rr_max=a.rr_max, nets={n: s for n, (_, s) in sorted(nets.items())},
                                 model21_sha=C.SHA_21, code=C.code_shas("play_greedy_d.py")))
    if a.reverse:
        units = units[::-1]
    peer = str(Path(a.peer_file).resolve()) if a.peer_file else None
    print(f"units {len(units)} nets {sorted(nets)} reverse {a.reverse}", flush=True)
    t0 = time.time()

    def log(row, n):
        print(f"{time.strftime('%H:%M:%S')} {n} {row['key']} wall {time.time() - t0:.0f}s", flush=True)

    with mp.get_context("spawn").Pool(a.workers, initializer=_init, initargs=(nets, a.out + ".started", peer),
                                      maxtasksperchild=a.recycle) as pool:
        written, skipped, failed = C.shared_passes(pool, run_unit, units, a.out, peer, log, limit=a.limit)
    print(f"DONE play_greedy_d {a.out} written {written} skipped (peer) {skipped} failed {failed} "
          f"wall {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    sys.exit(main())

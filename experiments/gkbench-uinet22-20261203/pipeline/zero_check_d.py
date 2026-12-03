"""A check after the size pilot's results (the Fable review's P1-2): replay the G deals where a network scored 0, with
the same code path as play_greedy_d.py, and record each decision, so a 0 can be told apart from a fault.

    zero_check_d.py UNITS.json OUT.json --nets NAME=ONNX:SHA[,...] --keys KEY:ARM[,KEY:ARM ...]

For each KEY:ARM the arm replays the deal greedily and writes: the final score (it must equal the G ledger's), the
number of decisions, the moves (the tuple chosen at each screen with two or more legal moves) and the last screen's
top-level fields other than the observation tensors. Changes no pilot file and no reading.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import common as C
from play_greedy_d import parse_nets


def main():
    p = argparse.ArgumentParser()
    p.add_argument("units")
    p.add_argument("out")
    p.add_argument("--nets", required=True)
    p.add_argument("--keys", required=True)
    a = p.parse_args()
    units = {u["key"]: u for u in json.loads(Path(a.units).read_text())["units"]}
    out = Path(a.out).resolve()
    C.setup_engine()
    nets = {n: C.ProposerNet(path, sha, threads=1) for n, (path, sha) in parse_nets(a.nets).items()}
    res = []
    for item in a.keys.split(","):
        key, _, arm = item.rpartition(":")
        u, net = units[key], nets[arm]
        r = C.referee(u["question"], u["seed"])
        moves, forced = [], 0
        while not r.finished:
            obs = r.obs()
            legal = [tuple(x) for x in obs["legal"]]
            if len(legal) == 1:
                forced += 1
                r.step(legal[0])
                continue
            i = net.greedy(obs)
            moves.append(dict(n_legal=len(legal), move=list(legal[i])))
            r.step(legal[i])
        last = r.obs()
        res.append(dict(key=key, arm=arm, score=int(r.score), decisions=len(moves), forced=forced, moves=moves,
                        last_screen={k: v for k, v in last.items() if k not in ("legal",) and not isinstance(v, (list, dict))}))
        print(key, arm, "score", int(r.score), "decisions", len(moves), "forced", forced, flush=True)
    out.write_text(json.dumps(res, indent=1) + "\n")


if __name__ == "__main__":
    main()

"""Label audits of PLAN.md §7 (diagnostic, no bar).

    audit_labels.py a1 VAL.jsonl.gz OUT.jsonl.gz --workers W
    audit_labels.py a2 TRAIN.jsonl.gz OUT.jsonl.gz --workers W

A1 (does R-best agree with FanBudget's own continuation?): 96 validation decisions, the first by
sha256("uinet22:a1:" + unit + ":" + i). Every legal move is played in 8 worlds independent of R's (seed
"uinet22:a1w:{unit}:{i}:{k}", the same 8 for every move); frozen FanBudget then finishes each copy with the bank it
held after that decision in the source game (one thread, fixed work). Row: {"key", "i", "collection", "family", "F"
(per move, 8 scores), "R" (the label's per-move means)}.

A2 (do the gate's switches hold on new worlds?): among training decisions where the gate at Z = 1 replaces 2.1's
choice g by the labels' best r (r != g, z_g >= 1, as the trainer computes it), the first 256 by
sha256("uinet22:a2:" + unit + ":" + i). r and g are replayed in 16 new worlds (seed "uinet22:a2w:{unit}:{i}:{k}"),
the continuation as in the labels (G3a). Row: {"key", "i", "collection", "r", "g", "z", "new_r" (16), "new_g" (16)}.
"""
import argparse
import functools
import hashlib
import json
import math
import multiprocessing as mp
import sys
import time
from pathlib import Path

import common as C

_W = {}


def _init(cont, cont_sha):
    C.setup_engine()
    _W.update(fan=C.fan(threads=1), cont=C.ProposerNet(cont, cont_sha, threads=1) if cont else None)


def replay(ep, d):
    """The source game at decision d: the unit replayed from its seed with FanBudget's recorded moves."""
    r = C.referee(ep["origin"], ep["seed"])
    moves = ep["moves"]
    while r.decisions < d["i"]:
        r.step(tuple(moves[r.decisions]))
    if r.obs()["legal"] != d["obs"]["legal"]:
        raise ValueError(f"replay of {ep['key']} at {d['i']} does not reach the labelled screen")
    return r


def gate_z(q):
    w = min(len(v) for v in q)
    means = [sum(v[:w]) / w for v in q]
    r = max(range(len(q)), key=means.__getitem__)
    z = [0.0] * len(q)
    for i, v in enumerate(q):
        if i != r:
            dl = [q[r][k] - v[k] for k in range(w)]
            m = sum(dl) / w
            sd = (sum((x - m) ** 2 for x in dl) / (w - 1)) ** 0.5
            z[i] = m / max(sd / math.sqrt(w), 1e-9)
    return r, z


def job_a1(item):
    ep, d = item
    r0 = replay(ep, d)
    f = _W["fan"]
    F = []
    for a in [tuple(x) for x in d["obs"]["legal"]]:
        row = []
        for k in range(8):
            w = C.world(r0, f"uinet22:a1w:{ep['key']}:{d['i']}:{k}")
            w.step(a)
            if not w.finished:
                f.bank = int(d["fan"]["final_credit"])
                C.play_fan(w, ep["origin"], ep["seed"], f)
            row.append(int(w.score))
        F.append(row)
    return dict(key=ep["key"], i=d["i"], collection=ep["collection"], family=ep["family"], F=F,
                R=[sum(v) / len(v) for v in d["q"]])


def job_a2(item):
    ep, d, rr, g, z = item
    r0 = replay(ep, d)
    legal = [tuple(x) for x in d["obs"]["legal"]]
    out = {}
    for name, a in (("new_r", legal[rr]), ("new_g", legal[g])):
        xs = []
        for k in range(16):
            w = C.world(r0, f"uinet22:a2w:{ep['key']}:{d['i']}:{k}")
            w.step(a)
            xs.append(int(w.score) if w.finished else C.play_greedy(w, _W["cont"]))
        out[name] = xs
    return dict(key=ep["key"], i=d["i"], collection=ep["collection"], r=rr, g=g, z=z, **out)


def guarded_item(job, item):
    """job(item), or {"key", "i", "error": traceback text} if it raises (see common.guarded)."""
    try:
        return job(item)
    except Exception:
        import traceback
        return dict(key=item[0]["key"], i=item[1]["i"], error=traceback.format_exc())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=("a1", "a2"))
    p.add_argument("labels")
    p.add_argument("out")
    p.add_argument("--workers", type=int, required=True)
    p.add_argument("--continuation", default=None)
    p.add_argument("--continuation-sha", default=None)
    p.add_argument("--limit", type=int, default=None, help="smoke tests only: run the first N items")
    p.add_argument("--recycle", type=int, default=8,
                   help="items a worker plays before it is replaced (its memory is freed only on exit)")
    a = p.parse_args()
    a.labels, a.out = str(Path(a.labels).resolve()), str(Path(a.out).resolve())
    eps = C.read_jsonl_gz(a.labels)
    items = []
    for ep in eps:
        if "moves" not in ep:
            raise SystemExit("labels lack the source game's moves")
        for d in ep["decisions"]:
            if len(d["q"]) < 2 or max(sum(v) / len(v) for v in d["q"]) <= 0:
                continue
            h = hashlib.sha256(f"uinet22:{a.mode}:{ep['key']}:{d['i']}".encode()).hexdigest()
            if a.mode == "a1":
                items.append((h, (ep, d)))
            else:
                p21 = d["p21"]
                legal = [tuple(x) for x in d["obs"]["legal"]]
                g = min(range(len(p21)), key=lambda i: (-p21[i], legal[i]))
                rr, z = gate_z(d["q"])
                if rr != g and z[g] >= 1.0:
                    items.append((h, (ep, d, rr, g, z[g])))
    items = [x for _, x in sorted(items, key=lambda t: t[0])][: 96 if a.mode == "a1" else 256]
    C.manifest_check(a.out, dict(tool="audit_labels", mode=a.mode, labels_sha=C.sha(a.labels), n=len(items),
                                 continuation_sha=a.continuation_sha, code=C.code_shas("audit_labels.py")))
    done = {(r["key"], r["i"]) for r in C.read_jsonl_gz(a.out, repair=True)}
    todo = [x for x in items if (x[0]["key"], x[1]["i"]) not in done][: a.limit]
    print(f"{a.mode}: items {len(items)} todo {len(todo)}", flush=True)
    if a.mode == "a2" and C.sha(a.continuation) != a.continuation_sha:
        raise SystemExit("continuation sha mismatch")
    job = job_a1 if a.mode == "a1" else job_a2
    t0 = time.time()
    failed = 0
    with mp.get_context("spawn").Pool(a.workers, initializer=_init, initargs=(a.continuation, a.continuation_sha),
                                      maxtasksperchild=a.recycle) as pool:
        for n, row in enumerate(pool.imap_unordered(functools.partial(guarded_item, job), todo), 1):
            if row.get("error"):                     # the engine refused a step: logged, not written (common.guarded)
                failed += 1
                with open(f"{a.out}.failed", "a") as fh:
                    fh.write(json.dumps(row) + "\n")
                print(f"{time.strftime('%H:%M:%S')} ITEM ERROR {row['key']}:{row['i']}: "
                      f"{row['error'].strip().splitlines()[-1]}", flush=True)
                continue
            C.write_jsonl_gz(a.out, [row])
            print(f"{time.strftime('%H:%M:%S')} {n}/{len(todo)} wall {time.time() - t0:.0f}s", flush=True)
    print(f"DONE audit_labels {a.mode} {a.out} failed {failed}", flush=True)


if __name__ == "__main__":
    sys.exit(main())

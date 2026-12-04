"""luck_audit.py: how much of the noise in a comparison of two moves is the search's own luck.

    env/mac.sh $PWD/frontier/luck_audit.py OUT.json [--deals N] [--every K] [--seeds S] [--rr-max R]

Plays C1 deals with the tuned setting (the games themselves are unchanged). At every K-th decision of the ordinary
path it repeats the decision's own search call (the same two moves, the same 32 worlds) with S other search seeds
(the native search's seed is 182 + the world's index; here plus 1000, 2000, ...). For one move in one world the
spread over seeds is search luck alone; over worlds, at a fixed seed, it is luck plus the world. Stored a decision:
the vectors [seed][move][world], turns left by the screen, the pile's size.
"""
import json
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from fbtune import common as C            # noqa: E402

OFF = [0]


def main():
    out = Path(sys.argv[1]).resolve()
    opt = lambda k, d: int(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d      # noqa: E731
    deals, every, seeds, rr_max = opt("--deals", 40), opt("--every", 3), opt("--seeds", 4), opt("--rr-max", 8)
    start = opt("--start", 0)
    units = sorted((u for u in json.loads((C.REPO / "units/confirm.json").read_bytes())["units"] if u["rr"] < rr_max),
                   key=lambda u: (u["rr"], u["key"]))[start:start + deals]
    C.setup_engine()
    C.check_fusion_frozen()
    from fbtune import policy as P
    from fbtune import search as SR
    from fbtune.settings import params
    P.setup_paths(C.WORKSPACE)
    from screen_policy import PublicPolicy
    from shortlist_p3 import decision_seed

    orig = SR.native_line_p

    def native_line_seeded(worker, line, prior, transitions, stabilization):
        """search.native_line_p with the search seed moved by OFF[0] (0: the frozen seed)."""
        if OFF[0] == 0:
            return orig(worker, line, prior, transitions, stabilization)
        session = line.session
        path, stats = worker.policy_search(session, transitions=transitions, seed=182 + line.world + OFF[0],
                                           prior=prior, stabilization=stabilization)
        if stats["status"] == 0 and path:
            return tuple(path), int(stats["best_score"]), 0
        OFF.append("fallback")
        return orig(worker, line, prior, transitions, stabilization)

    SR.native_line_p = native_line_seeded
    q = params("low-seq-z2+ord-32")
    f = P.make_policy({k: v for k, v in q.items() if P.DEFAULTS[k] != v}, threads=1, net=PublicPolicy(threads=1))
    rows = []
    t0 = time.time()
    for gi, u in enumerate(units):
        r = C.referee(u["question"], u["seed"])
        f.bank = 0
        count = [0]
        inner = f.decide

        def decide(ctx, inner=inner, u=u):
            ans = inner(ctx)
            meta = ans.meta or {}
            if meta.get("allocation") != "ordinary" or meta.get("cutoff"):
                return ans
            count[0] += 1
            if count[0] % every:
                return ans
            roots = [tuple(a) for a, _s in meta["root_values"]]
            world = ctx.worlds(1)[0]
            wrapped = SimpleNamespace(obs=ctx.obs, worlds=lambda n: [world.clone()] if n == 1 else [], blob_key=None)
            seed = decision_seed(ctx.obs)
            vecs = []
            for k in range(seeds + 1):
                OFF[0] = 1000 * k
                vals, stats = SR.fan_root_vectors_p(wrapped, roots, 1, None, q, worlds=q["ord_worlds"], seed=seed)
                vecs.append([list(vals[a]) for a in roots])
            OFF[0] = 0
            same = [(a, sum(v)) for a, v in zip(roots, vecs[0])] == [(tuple(a), s) for a, s in meta["root_values"]]
            obs = ctx.obs
            rows.append(dict(unit=u["key"], collection=u["collection"], question=u["question"], decision=int(r.decisions),
                             roots=[list(a) for a in roots], pick=list(ans.action), neff=float(meta["neff"]),
                             frozen_seed_reproduces=bool(same), vecs=vecs,
                             pile=len(world.deck.deck), turn=obs.get("turn"), turns=obs.get("turns") or obs.get("max_turn")))
            return ans

        f.decide = decide
        try:
            C.play_fan(r, u["question"], u["seed"], f)
        finally:
            f.decide = inner
        print(f"{time.strftime('%H:%M:%S')} {gi + 1}/{len(units)} {u['key']} score {int(r.score)} audited {len(rows)} wall {time.time() - t0:.0f}s", flush=True)
        out.write_text(json.dumps(dict(seeds=seeds, every=every, fallbacks=OFF.count("fallback"), rows=rows)) + "\n")
    print("DONE", len(rows), flush=True)


if __name__ == "__main__":
    sys.exit(main())

"""transplant_audit.py: can the two candidates' searches of one world share their luck?

    env/mac.sh $PWD/frontier/transplant_audit.py OUT.json [--deals N] [--start K] [--every K] [--seeds S] [--rr-max R]

The luck audit (luck_audit.py) found that 58 % of the variance of a comparison between two moves is the kernel's own
luck and that the two candidates' luck in one world is uncorrelated. This probe tries the cheapest way to share it,
inside FanBudget's own layer and without touching the kernel: after both candidates have been searched in a world,
the line found under one is replayed under the other (cards named by their identity, turns kept aligned, illegal
plays skipped, a greedy finish if the line runs out), and a world keeps the better of its own line and the replayed
one. A replayed line is a real line of that world, so the kept score is still a score the world can reach.

It plays C1 deals with the tuned setting (the games themselves are unchanged) and, at every K-th decision of the
ordinary path, repeats the decision's first searches under S search seeds (182 + the world's index, plus 0, 1000,
2000, ...). Stored a decision and seed, for both candidates and every world:
  own     the first search's score (before reconciling)
  t1      the other candidate's line replayed here
  t2      the same with the other candidate's own first move played first, where it is legal
  r0      the reconciled score of the plain pipeline (seed 0 must equal the game's own sums)
  r1      the reconciled score when every world starts from the better of own, t1, t2
and the seconds spent in searches, replays and reconciling.
"""
import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from fbtune import common as C            # noqa: E402

OFF = [0]


from fbtune import transplant as TP                              # noqa: E402
from fbtune.transplant import annotate, ident, replay            # noqa: E402


def main():
    out = Path(sys.argv[1]).resolve()
    opt = lambda k, d: int(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d      # noqa: E731
    deals, every, seeds, rr_max = opt("--deals", 20), opt("--every", 2), opt("--seeds", 4), opt("--rr-max", 8)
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
    from shortlist_p3 import canonical_world, decision_seed
    from info_search import Line
    from <engine package>.scenario.exam_session import greedy_policy

    orig = SR.native_line_p

    def native_line_seeded(worker, line, prior, transitions, stabilization):
        """search.native_line_p with the search seed moved by OFF[0] (0: the frozen seed)."""
        if OFF[0] == 0:
            return orig(worker, line, prior, transitions, stabilization)
        path, stats = worker.policy_search(line.session, transitions=transitions, seed=182 + line.world + OFF[0],
                                           prior=prior, stabilization=stabilization)
        if stats["status"] == 0 and path:
            return tuple(path), int(stats["best_score"]), 0
        OFF.append("fallback")
        return orig(worker, line, prior, transitions, stabilization)

    SR.native_line_p = native_line_seeded
    q = params("low-seq-z2+ord-32")
    f = P.make_policy({k: v for k, v in q.items() if P.DEFAULTS[k] != v}, threads=1, net=PublicPolicy(threads=1))
    cls = SR.make_search_class()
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
            roots = sorted(tuple(a) for a, _s in meta["root_values"])
            if len(roots) != 2:
                return ans
            n = q["ord_worlds"]
            seed = decision_seed(ctx.obs)
            base = canonical_world(ctx.worlds(1)[0], seed)
            samples = SR.make_worlds_p(base, seed, n, q["prefix"], q["group"])
            rid = [(a[0], ident(base, a)) for a in roots]            # the roots by identity
            doc = dict(unit=u["key"], collection=u["collection"], question=u["question"], decision=int(r.decisions),
                       roots=[list(a) for a in roots], pick=list(ans.action), neff=float(meta["neff"]),
                       pile=len(base.deck.deck), turn=int(base.turn), own=[], t1=[], t2=[], r0=[], r1=[],
                       used=0, skipped=0, added=0, replays=0, bad_paths=0, lines=0, plays_other_same_turn=0,
                       plays_other_next=0, sec=dict(search=0.0, replay=0.0, recon=0.0))
            for k in range(seeds):
                OFF[0] = 1000 * k
                search = cls(1, n, None, q["transitions"], q["stabilization"], q["prior_scale"])
                c0 = time.process_time()
                lines = [search.after(samples, a, clone=True) for a in roots]          # the first searches
                c1 = time.process_time()
                ann = []
                for xs in lines:
                    row = []
                    for x in xs:
                        if x.session.finished:
                            row.append(None)
                            continue
                        a, end = annotate(x.session, x.path)
                        if end != x.score:
                            doc["bad_paths"] += 1
                        row.append(a)
                    ann.append(row)
                own = [[int(x.score) for x in xs] for xs in lines]
                # does the line found under one candidate go on to play the other candidate in the decision's turn?
                # By identity (a move names a hand position, which shifts when a card leaves the hand).
                for i in (0, 1):
                    j = 1 - i
                    for w in range(n):
                        a = ann[i][w]
                        if a is None:
                            continue
                        doc["lines"] += 1
                        same_turn = [(k, g) for (tt, k, g) in a if tt == int(base.turn) and k != "end"]
                        doc["plays_other_same_turn"] += int(rid[j] in same_turn)
                        doc["plays_other_next"] += int(bool(same_turn) and same_turn[0] == rid[j])
                t1 = [[None] * n for _ in roots]
                t2 = [[None] * n for _ in roots]
                best = [[None] * n for _ in roots]                  # (score, path) where a replayed line is better
                for i in (0, 1):
                    j = 1 - i
                    for w in range(n):
                        x, donor = lines[i][w], ann[j][w]
                        if x.session.finished or donor is None:
                            continue
                        s1, p1, us, sk, ad = replay(x.session, donor, greedy_policy)
                        s2, p2, us2, sk2, ad2 = replay(x.session, donor, greedy_policy, first=rid[j])
                        doc["used"] += us + us2
                        doc["skipped"] += sk + sk2
                        doc["added"] += ad + ad2
                        doc["replays"] += 2
                        t1[i][w], t2[i][w] = s1, s2
                        top = max((s1, p1), (s2, p2), key=lambda z: z[0])
                        if top[0] > x.score:
                            best[i][w] = top
                c2 = time.process_time()
                # the plain pipeline's reconciled scores, and the same from the better lines
                r0, r1 = [], []
                for i in (0, 1):
                    vals = [None] * n
                    search.collect([Line(x.session.clone(), x.world, x.path, x.score) for x in lines[i]], vals, False)
                    r0.append([int(v) for v in vals])
                for i in (0, 1):
                    vals = [None] * n
                    start_lines = []
                    for w, x in enumerate(lines[i]):
                        if best[i][w] is None:
                            start_lines.append(Line(x.session.clone(), x.world, x.path, x.score))
                        else:
                            start_lines.append(Line(x.session.clone(), x.world, best[i][w][1], best[i][w][0]))
                    search.collect(start_lines, vals, False)
                    r1.append([int(v) for v in vals])
                c3 = time.process_time()
                doc["own"].append(own)
                doc["t1"].append(t1)
                doc["t2"].append(t2)
                doc["r0"].append(r0)
                doc["r1"].append(r1)
                doc["sec"]["search"] += c1 - c0
                doc["sec"]["replay"] += c2 - c1
                doc["sec"]["recon"] += c3 - c2
            OFF[0] = 0
            game = sorted((tuple(a), s) for a, s in meta["root_values"])
            doc["frozen_seed_reproduces"] = bool([(a, sum(v)) for a, v in zip(roots, doc["r0"][0])] == game)
            # the player's own transplant call (fbtune/transplant.py) must give this probe's r1 at the frozen seed
            world = ctx.worlds(1)[0]
            wrapped = SimpleNamespace(obs=ctx.obs, worlds=lambda k: [world.clone()] if k == 1 else [], blob_key=None)
            tv, _ts = TP.fan_root_vectors_tp(wrapped, roots, 1, None, q, worlds=n, seed=seed)
            doc["player_call_reproduces"] = bool([list(map(int, tv[a])) for a in roots] == doc["r1"][0])
            rows.append(doc)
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

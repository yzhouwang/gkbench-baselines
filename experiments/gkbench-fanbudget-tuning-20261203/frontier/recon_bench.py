"""recon_bench.py: what the reconciling step needs (its repairs are 46 % of all kernel searches).

    env/mac.sh $PWD/frontier/recon_bench.py OUT.json [--deals N] [--start K] [--every K] [--seeds S] [--rr-max R]

Plays C1 deals with the tuned setting (the games themselves are unchanged). At every K-th ordinary decision with two
candidates it repeats the first searches under S search seeds (as frontier/transplant_audit.py: the same decisions
and seeds) and then reconciles the same first lines in several ways:

  full      the frozen step: every repair is a kernel search of 10,000 transitions
  lo5000, lo2500, lo1000
            the same step with repairs searched on fewer transitions (the first searches keep 10,000)
  replay    no repair search: a world forced onto a move gets the best of its own line replayed after that move and
            the lines of up to two worlds that voted for the move, replayed in it (cards by identity, a greedy
            finish; fbtune/transplant.py's replay)
  filt2, filt5
            at a conflict node the two moves are first compared with replayed lines; if one is ahead by more than
            2 % (5 %) of the node's score the other is not tried, and the kept move's repairs are searched as in
            the frozen step; otherwise the frozen comparison
  maj75     fbtune/plan.py's majority rule: a move with 75 % of the votes is followed without trying the other

Stored a decision and seed: every variant's reconciled scores [root][world], its kernel searches and CPU seconds, and
"own", the first searches' scores (no reconciling at all). Nothing here changes the player.
"""
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from fbtune import common as C                                   # noqa: E402
from fbtune.transplant import annotate, replay                   # noqa: E402

OFF = [0]
LO = (5000, 2500, 1000)
FILT = (0.02, 0.05)


def make_classes(base, greedy):
    from shortlist_p3 import Line, _check

    def best_replay(session_after, anns):
        """The best of the annotated lines replayed from SESSION_AFTER: (score, path) or None."""
        best = None
        for ann in anns:
            score, made = replay(session_after, ann, greedy)[:2]
            if best is None or score > best[0]:
                best = (score, made)
        return best

    def replayed_children(lines, action, clone, counter):
        """Search.after with every repair replaced by a replayed line. Returns children (no kernel search)."""
        own = [None if (x.session.finished or not x.path or x.path[0] == action) else annotate(x.session, x.path)[0]
               for x in lines]
        children, need, donors = [], [], []
        for x, ann in zip(lines, own):
            session = x.session.clone() if clone else x.session
            session.step(action, observe=False)
            child = Line(session, x.world)
            if session.finished:
                child.score = int(session.state.score)
            elif x.path and x.path[0] == action:
                child.path, child.score = x.path[1:], x.score
                if not child.path:
                    raise ValueError("Native proposal exhausted before terminal state")
                if len(donors) < 2:
                    donors.append(annotate(session, child.path)[0])
            else:
                need.append((child, ann))
            children.append(child)
        for child, ann in need:
            got = best_replay(child.session, ([ann] if ann is not None else []) + donors)
            counter["replays"] += (1 if ann is not None else 0) + len(donors)
            if got is None:
                raise ValueError("No line to replay")
            child.score, child.path = int(got[0]), tuple(got[1])
            if not child.path:
                raise ValueError("Replayed line is empty before a terminal state")
        return children

    class ReplaySearch(base):
        def after(self, lines, action, *, clone):
            return replayed_children(lines, action, clone, self.stats)

    class FilterSearch(base):
        gap = 0.02

        def collect(self, lines, results, log_inner, depth=0):          # perworld.WorldSearch.collect, one branch changed
            _check(self.deadline)
            if depth > 256:
                raise ValueError("Nonterminating public continuation")
            if len(lines) == 1 or all(x.path == lines[0].path for x in lines[1:]):
                for x in lines:
                    if results[x.world] is not None:
                        raise ValueError("Repeated terminal world")
                    results[x.world] = x.score
                return
            groups = defaultdict(list)
            for x in lines:
                if x.session.finished:
                    if results[x.world] is not None:
                        raise ValueError("Repeated terminal world")
                    results[x.world] = x.score
                else:
                    groups[self.screen(x)].append(x)
            for group in groups.values():
                if len(group) == 1 or all(x.path == group[0].path for x in group[1:]):
                    for x in group:
                        if results[x.world] is not None:
                            raise ValueError("Repeated terminal world")
                        results[x.world] = x.score
                    continue
                counts = Counter(x.path[0] for x in group)
                self.stats["shared_decisions"] += 1
                self.stats["max_shared_depth"] = max(self.stats["max_shared_depth"], depth + 1)
                if len(counts) == 1:
                    children = self.after(group, group[0].path[0], clone=False)
                else:
                    self.stats["conflicting_decisions"] += 1
                    candidates = sorted(sorted(counts, key=lambda a: (-counts[a], a))[:2])
                    est = [sum(c.score for c in replayed_children(group, a, True, self.stats)) for a in candidates]
                    lead = 0 if est[0] >= est[1] else 1
                    if est[lead] - est[1 - lead] > self.gap * max(est[lead], 1):
                        self.stats["filtered"] += 1                     # the other move is not tried
                        children = self.after(group, candidates[lead], clone=False)
                    else:
                        options = [self.after(group, a, clone=True) for a in candidates]
                        children = max(options, key=lambda xs: sum(x.score for x in xs))
                self.collect(children, results, log_inner, depth + 1)

    return ReplaySearch, FilterSearch


def main():
    out = Path(sys.argv[1]).resolve()
    opt = lambda k, d: int(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d      # noqa: E731
    deals, every, seeds, rr_max = opt("--deals", 20), opt("--every", 3), opt("--seeds", 4), opt("--rr-max", 8)
    start = opt("--start", 0)
    units = sorted((u for u in json.loads((C.REPO / "units/confirm.json").read_bytes())["units"] if u["rr"] < rr_max),
                   key=lambda u: (u["rr"], u["key"]))[start:start + deals]
    C.setup_engine()
    C.check_fusion_frozen()
    from fbtune import plan as PL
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
    ReplaySearch, FilterSearch = make_classes(cls, greedy_policy)
    PlanSearch = PL.make_plan_class()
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
            doc = dict(unit=u["key"], collection=u["collection"], question=u["question"], decision=int(r.decisions),
                       roots=[list(a) for a in roots], pick=list(ans.action), neff=float(meta["neff"]),
                       pile=len(base.deck.deck), turn=int(base.turn), own=[], first=[], v={})
            args = (1, n, None, q["transitions"], q["stabilization"], q["prior_scale"])

            def variants():
                yield "full", cls(*args)
                for t in LO:
                    yield f"lo{t}", cls(1, n, None, t, q["stabilization"], q["prior_scale"])
                yield "replay", ReplaySearch(*args)
                for g in FILT:
                    s = FilterSearch(*args)
                    s.gap = g
                    yield f"filt{round(100 * g)}", s
                s = PlanSearch(*args)
                s.majority = 0.75
                yield "maj75", s

            for k in range(seeds):
                OFF[0] = 1000 * k
                search = cls(*args)
                c0 = time.process_time()
                lines = [search.after(samples, a, clone=True) for a in roots]          # the first searches
                c1 = time.process_time()
                doc["own"].append([[int(x.score) for x in xs] for xs in lines])
                doc["first"].append(dict(searches=int(search.stats["native_searches"]), cpu=round(c1 - c0, 4)))
                for name, obj in variants():
                    c2 = time.process_time()
                    vecs = []
                    for i in (0, 1):
                        vals = [None] * n
                        obj.collect([Line(x.session.clone(), x.world, x.path, x.score) for x in lines[i]], vals, False)
                        vecs.append([int(v) for v in vals])
                    d = doc["v"].setdefault(name, dict(vec=[], searches=[], cpu=[], replays=[], filtered=[], nodes=[]))
                    d["vec"].append(vecs)
                    d["searches"].append(int(obj.stats["native_searches"]))
                    d["cpu"].append(round(time.process_time() - c2, 4))
                    d["replays"].append(int(obj.stats.get("replays", 0)))
                    d["filtered"].append(int(obj.stats.get("filtered", 0) + obj.stats.get("majority_nodes", 0)))
                    d["nodes"].append(int(obj.stats.get("conflicting_decisions", 0)))
            OFF[0] = 0
            game = sorted((tuple(a), s) for a, s in meta["root_values"])
            doc["frozen_seed_reproduces"] = bool([(a, sum(v)) for a, v in zip(roots, doc["v"]["full"]["vec"][0])] == game)
            rows.append(doc)
            return ans

        f.decide = decide
        try:
            C.play_fan(r, u["question"], u["seed"], f)
        finally:
            f.decide = inner
        print(f"{time.strftime('%H:%M:%S')} {gi + 1}/{len(units)} {u['key']} audited {len(rows)} wall {time.time() - t0:.0f}s", flush=True)
        out.write_text(json.dumps(dict(seeds=seeds, every=every, fallbacks=OFF.count("fallback"), rows=rows)) + "\n")
    print("DONE", len(rows), flush=True)


if __name__ == "__main__":
    sys.exit(main())

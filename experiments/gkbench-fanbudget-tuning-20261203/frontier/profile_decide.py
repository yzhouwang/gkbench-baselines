"""profile_decide.py: where a tuned game's CPU goes, by function (no change to the game).

    env/mac.sh $PWD/frontier/profile_decide.py OUT.json [--deals N] [--start K] [--rr-max R] [--cprofile]

Plays C1 deals with the tuned setting, one thread. Timers (time.perf_counter, summed) around: the kernel call
(policy_search), the screen projection (info_search.public_screen), a session's clone and step, the prior tables
(search.round_search_p), the proposer's net, and the call's two phases (first searches: Search.after from
fan_root_vectors_p; reconciling: collect). Nested timers are reported as measured (clone and step inside after or
collect, the kernel inside both). With --cprofile the same games under cProfile instead (its overhead inflates
small Python functions, so the timers are the figures and the profile is for finding names)."""
import cProfile
import json
import pstats
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from fbtune import common as C            # noqa: E402

T = Counter()
N = Counter()
DEPTH = Counter()


def timed(name, fn, exclusive=False):
    def w(*a, **k):
        t = time.perf_counter()
        DEPTH[name] += 1
        try:
            return fn(*a, **k)
        finally:
            DEPTH[name] -= 1
            if not exclusive or DEPTH[name] == 0:
                T[name] += time.perf_counter() - t
                N[name] += 1
    return w


def main():
    out = Path(sys.argv[1]).resolve()
    opt = lambda k, d: int(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d      # noqa: E731
    deals, start, rr_max = opt("--deals", 10), opt("--start", 0), opt("--rr-max", 8)
    units = sorted((u for u in json.loads((C.REPO / "units/confirm.json").read_bytes())["units"] if u["rr"] < rr_max),
                   key=lambda u: (u["rr"], u["key"]))[start:start + deals]
    C.setup_engine()
    C.check_fusion_frozen()
    from fbtune import policy as P
    from fbtune import search as SR
    from fbtune.settings import params
    P.setup_paths(C.WORKSPACE)
    import info_search
    from screen_policy import PublicPolicy
    q = params("low-seq-z2+ord-32")
    net = PublicPolicy(threads=1)
    f = P.make_policy({k: v for k, v in q.items() if P.DEFAULTS[k] != v}, threads=1, net=net)
    prof = "--cprofile" in sys.argv
    if not prof:
        info_search.public_screen = timed("screen projection", info_search.public_screen)
        SR.round_search_p = timed("prior tables", SR.round_search_p)
        orig_line = SR.native_line_p

        def native_line(worker, line, prior, transitions, stabilization):
            t = time.perf_counter()
            r = orig_line(worker, line, prior, transitions, stabilization)
            T["kernel (native_line_p)"] += time.perf_counter() - t
            N["kernel (native_line_p)"] += 1
            return r
        SR.native_line_p = native_line
        cls = SR.make_search_class()
        SR._SEARCH_CLASS = cls
        cls.after = timed("after (clone, step, searches)", cls.after, exclusive=True)
        cls.collect = timed("collect (reconciling, all of it)", cls.collect, exclusive=True)
        for name in ("propose",):
            if hasattr(f, name):
                setattr(f, name, timed("proposer", getattr(f, name)))
    patched = [False]
    rows = []
    pr = cProfile.Profile() if prof else None
    t0 = time.time()
    for gi, u in enumerate(units):
        r = C.referee(u["question"], u["seed"])
        f.bank = 0
        if hasattr(f, "plan"):
            f.plan, f.plan_why = None, ""
        if not prof and not patched[0]:
            st = type(r.battle.session)
            st.clone = timed("session.clone", st.clone)
            st.step = timed("session.step", st.step)
            patched[0] = True
        c0, w0 = time.process_time(), time.perf_counter()
        if prof:
            pr.enable()
        C.play_fan(r, u["question"], u["seed"], f)
        if prof:
            pr.disable()
        rows.append(dict(unit=u["key"], cpu=time.process_time() - c0, wall=time.perf_counter() - w0, decisions=int(r.decisions)))
        print(f"{time.strftime('%H:%M:%S')} {gi + 1}/{len(units)} {u['key']} wall {time.time() - t0:.0f}s", flush=True)
    wall = sum(x["wall"] for x in rows)
    cpu = sum(x["cpu"] for x in rows)
    doc = dict(deals=len(rows), cpu=cpu, wall=wall, timers=dict(T), calls=dict(N), rows=rows)
    if prof:
        st = pstats.Stats(pr)
        st.sort_stats("tottime")
        import io
        buf = io.StringIO()
        pstats.Stats(pr, stream=buf).sort_stats("tottime").print_stats(45)
        doc["cprofile"] = buf.getvalue()
        print(buf.getvalue()[:9000])
    else:
        print(f"\n{len(rows)} games, {cpu:.1f} CPU-s, {wall:.1f} s wall; share of wall and calls:")
        for k, v in sorted(T.items(), key=lambda kv: -kv[1]):
            print(f"  {k:36s} {v:8.2f} s  {v / wall:6.3f}   calls {N[k]:8d}   {1000 * v / max(1, N[k]):8.3f} ms a call")
    out.write_text(json.dumps(doc) + "\n")
    print("DONE", flush=True)


if __name__ == "__main__":
    sys.exit(main())

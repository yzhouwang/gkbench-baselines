"""The final setting (PLAN.md §5.7 as amended by A6) and the per-collection choice (§5.8 as amended by A9).

    final.py ROWS[,MORE] TIMING.json OUT.json --settings A,B,... [--rr-max N]

ROWS hold the finalists' tuning games: every setting named must have every E2 deal with rr < N (default 1024, all
5,120; amendment A15 uses 512, 2,560 deals); fbtune/rows.py refuses otherwise. TIMING is timing.py's output on T and the tail panel.

- Points are unrounded log points against E2's fan21 (E2 weighting), overall and per collection.
- Class A: timing class_A; class B: timing class_B. The control is in a class if its own timing puts it there, at
  gain exactly 0. A class's winner is its highest point; ties go to the lower T CPU ratio, then the name; with no
  setting above 0 the control wins it.
- Final: the class A winner, unless the class B winner's gain is at least 1.0 percentage point higher (unrounded).
- Per collection: among the finalists and the control (at 0), the highest point on that collection's deals; if it
  is the final setting, that collection has no secondary arm.
Writes OUT (the decision, with every number) and config/final-setting.json (the parameters and frozen hashes).
"""
import hashlib
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from fbtune import rows as R                                            # noqa: E402
from fbtune.settings import known, params                             # noqa: E402
from fbtune.stats import pairs, point, summarise, tree                 # noqa: E402

UNITS = REPO / "units/e2.json"


def gain(log_point):
    return 100 * (math.exp(log_point) - 1)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def provenance():
    from fbtune import common as C
    freeze = json.loads(C.FUSION_FREEZE.read_bytes())
    return dict(fbtune_code={f"fbtune/{n}": sha(REPO / "fbtune" / n) for n in
                             ("policy.py", "search.py", "settings.py", "common.py", "cache.py", "play.py")},
                fusion_freeze_file=dict(path=str(C.FUSION_FREEZE.relative_to(C.WORKSPACE)),
                                        sha256=sha(C.FUSION_FREEZE)),
                frozen_sources=freeze, runtime_pins=json.loads((REPO / "env/runtime-pins.json").read_bytes()),
                uinet21_onnx_sha256=C.SHA_21, uinet22_onnx_sha256_prefix="935c7bae5593f9af",
                rules="GKBench rules 67")


def main():
    rows_arg, timing_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
    settings = sys.argv[sys.argv.index("--settings") + 1].split(",")
    timing = json.loads(Path(timing_path).read_text())
    rr_max = int(sys.argv[sys.argv.index("--rr-max") + 1]) if "--rr-max" in sys.argv else 1024
    got = R.load(rows_arg.split(","), settings, UNITS, 0, rr_max)
    res = {"control": dict(point_log=0.0, gain=0.0, collections_log={}, class_A=timing["control"]["class_A"],
                           class_B=timing["control"]["class_B"], t_cpu_ratio=1.0)}
    for s in settings:
        rs = [r for (ss, _u), r in got.items() if ss == s]
        t = tree(pairs(rs, "fan21", s))
        summ = summarise(t, reps=4000)
        res[s] = dict(point_log=summ["point_log"], gain=gain(summ["point_log"]), lo=summ["lo"], hi=summ["hi"],
                      collections_log={c: point(f) for c, f in t.items()}, class_A=timing[s]["class_A"],
                      class_B=timing[s]["class_B"], t_cpu_ratio=timing[s]["cpu_ratio"],
                      worst_step=timing[s]["worst_step"])
    collections = sorted(next(iter(v["collections_log"] for k, v in res.items() if k != "control")))
    for c in collections:
        res["control"]["collections_log"][c] = 0.0
    order = lambda s: (-res[s]["point_log"], res[s]["t_cpu_ratio"] or 9e9, s)     # noqa: E731

    def winner(cls):
        members = sorted((s for s in res if res[s][cls]), key=order)
        return members[0] if members else None

    win_a, win_b = winner("class_A"), winner("class_B")
    final = win_a or "control"
    switched = False
    if win_b is not None and win_a is not None and res[win_b]["gain"] - res[win_a]["gain"] >= 1.0:
        final, switched = win_b, True
    per_coll = {}
    for c in collections:
        best = sorted(res, key=lambda s: (-res[s]["collections_log"][c], res[s]["t_cpu_ratio"] or 9e9, s))[0]
        per_coll[c] = dict(choice=best, gain=gain(res[best]["collections_log"][c]), secondary_arm=best != final)
    doc = dict(settings=settings, rr_max=rr_max, results=res, class_A_winner=win_a, class_B_winner=win_b, final=final,
               switched_to_class_B=switched, per_collection=per_coll)
    Path(out_path).write_text(json.dumps(doc, indent=1) + "\n")
    cfg = dict(name=final, params=params(final) if known(final) else None, chosen_by="fbtune/final.py",
               tuning_deals=f"E2 rr < {rr_max}",
               provenance=provenance())
    (REPO / "config").mkdir(exist_ok=True)
    (REPO / "config/final-setting.json").write_text(json.dumps(cfg, indent=1) + "\n")
    print(f"class A winner {win_a} ({res[win_a]['gain'] if win_a else 0:+.3f} %), class B winner {win_b} "
          f"({res[win_b]['gain'] if win_b else 0:+.3f} %); final {final}{' (switched)' if switched else ''}")
    for c, v in per_coll.items():
        print(f"  {c}: {v['choice']} {v['gain']:+.3f} %{' (secondary arm)' if v['secondary_arm'] else ''}")


if __name__ == "__main__":
    sys.exit(main())

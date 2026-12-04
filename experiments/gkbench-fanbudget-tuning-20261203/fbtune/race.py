"""The racing rule of PLAN.md §5 as amended (amendment 1, review P0-1 and P1), applied to a finished stage.

    race.py after-s1 ROWS[,MORE] OUT.json --timing T.json [--settings A,B,...]
    race.py after-s2 ROWS[,MORE] OUT.json --timing T.json --settings @after-s1.json
    race.py after-s1-capped ROWS[,MORE] OUT.json --timing T.json     (amendment A15: 4 continue, 2 reserved)
    race.py table    ROWS[,MORE] OUT.json --rr-max N --settings A,B,... [--timing T.json]

Rows are loaded by fbtune/rows.py: every (setting, unit) with rr < bound must be present and duplicates must agree,
or it refuses. Each setting is compared with E2's recorded fan21 (E2 weighting, fbtune/stats.py); "clearly behind"
is point + 1.645 SE < 0 on the log scale (bootstrap SE, 4,000 replicates; a search heuristic, not a test).

Advancement (amendment 1): after S1, 10 slots, of which up to 4 are reserved for settings whose CPU ratio in the
timing sample T is <= 1.2 (class A candidates); after S2, 5 slots with point > 0, up to 2 reserved the same way.
Reserved slots are filled first by the highest points among class A candidates, the rest by the highest remaining
points. Ordering uses the unrounded log point; ties go to the lower T CPU ratio, then the name. Default settings for
after-s1: all of settings.SCREEN but the control.
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fbtune import rows as R                                       # noqa: E402
from fbtune.settings import SCREEN                                 # noqa: E402
from fbtune.stats import e2_control, pairs, summarise, tree       # noqa: E402

UNITS = Path(__file__).resolve().parents[1] / "units/e2.json"
RULES = {"after-s1": (256, 10, 4, False), "after-s2": (512, 5, 2, True),
         "after-s1-capped": (256, 4, 2, False)}     # amendment A15 (the 09:00 deadline): 4 continue, 2 reserved


def table(got, settings, bound, t_ratio, reps=4000):
    ctl = e2_control()
    out = {}
    for s in settings:
        rs = [r for (ss, _u), r in got.items() if ss == s]
        summ = summarise(tree(pairs(rs, "fan21", s)), reps=reps)
        vcpu = sum(r["vcpu"] for r in rs)
        base = sum(ctl[r["unit"]]["cpu"] for r in rs)
        out[s] = dict(point=summ["point"], lo=summ["lo"], hi=summ["hi"], point_log=summ["point_log"],
                      se_log=summ["se_log"],
                      upper95_one_sided=100 * (math.exp(summ["point_log"] + 1.645 * summ["se_log"]) - 1),
                      behind=summ["point_log"] + 1.645 * summ["se_log"] < 0,
                      vcpu_ratio=vcpu / base, t_cpu_ratio=t_ratio.get(s),
                      world_actions_a_game=sum(r["world_actions"] for r in rs) / len(rs),
                      diverged=sum(1 for r in rs if r["moves"] != ctl[r["unit"]]["moves"]) / len(rs),
                      deals=len(rs), collections={c: v["point"] for c, v in summ["collections"].items()})
    return out


def advance(t, keep, reserve, need_positive):
    order = lambda s: (-t[s]["point_log"], t[s]["t_cpu_ratio"] if t[s]["t_cpu_ratio"] is not None else 9e9, s)  # noqa: E731
    alive = sorted((s for s, v in t.items() if not v["behind"] and (v["point_log"] > 0 or not need_positive)),
                   key=order)
    class_a = [s for s in alive if t[s]["t_cpu_ratio"] is not None and t[s]["t_cpu_ratio"] <= 1.2]
    cont = class_a[:reserve]
    cont += [s for s in alive if s not in cont][:keep - len(cont)]
    return alive, sorted(cont, key=order), class_a


def parse_settings(arg):
    if arg is None:
        return [s for s, (g, _p) in SCREEN.items() if g != "control"]
    if arg.startswith("@"):
        return json.loads(Path(arg[1:]).read_text())["continue_"]
    return arg.split(",")


def main():
    mode, rows_arg, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
    opt = lambda k: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else None      # noqa: E731
    settings = parse_settings(opt("--settings"))
    timing = json.loads(Path(opt("--timing")).read_text()) if opt("--timing") else {}
    t_ratio = {s: v.get("cpu_ratio") for s, v in timing.items()}
    if mode == "table":
        bound = int(opt("--rr-max"))
    else:
        if not timing:
            raise SystemExit("the racing rule needs the timing sample (--timing)")
        bound = RULES[mode][0]
    got = R.load(rows_arg.split(","), settings, UNITS, 0, bound)
    t = table(got, settings, bound, t_ratio)
    doc = dict(mode=mode, bound=bound, settings=settings, table=t)
    if mode != "table":
        _b, keep, reserve, need_positive = RULES[mode]
        alive, cont, class_a = advance(t, keep, reserve, need_positive)
        doc.update(behind=sorted(s for s, v in t.items() if v["behind"]), eligible=alive, class_a_candidates=class_a,
                   continue_=cont)
    Path(out_path).write_text(json.dumps(doc, indent=1) + "\n")
    print(f"{mode}: bound rr < {bound}")
    for s in sorted(t, key=lambda s: -t[s]["point_log"]):
        v = t[s]
        mark = "behind" if v["behind"] else ("CONTINUE" if s in doc.get("continue_", []) else "")
        tr = "-" if v["t_cpu_ratio"] is None else f"{v['t_cpu_ratio']:.2f}"
        print(f"  {s:18s} {v['point']:+6.2f}% [{v['lo']:+6.2f}, {v['hi']:+6.2f}] T cpu x{tr} "
              f"vcpu x{v['vcpu_ratio']:.2f} diverged {v['diverged']:.2f} {mark}")


if __name__ == "__main__":
    sys.exit(main())

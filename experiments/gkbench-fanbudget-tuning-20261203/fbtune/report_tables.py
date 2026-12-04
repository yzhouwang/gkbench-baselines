"""Markdown tables for REPORT.md from the decision files (written before any of them exists; amendment A15).

    report_tables.py s1 AFTER_S1.json AFTER_S1_CAPPED.json FACTORIAL.json TIMING.json
    report_tables.py predictions S1_ROWS[,MORE]          2a, 2b, 3 by A9: the S1 panel, 95 % interval, 20,000 replicates
    report_tables.py final FINAL.json [TIMING.json]       (TIMING gives the control's worst step)
    report_tables.py confirm CONFIRM.json
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))


def pc(x):
    return "–" if x is None else f"{x:+.2f}"


def ci(v):
    return f"{pc(v['point'])} [{pc(v['lo'])}, {pc(v['hi'])}]"


def s1(after, capped, fact, timing):
    a, c, f, t = (json.loads(Path(p).read_text()) for p in (after, capped, fact, timing))
    from fbtune.settings import SCREEN
    rows = sorted(a["table"].items(), key=lambda kv: -kv[1]["point_log"])
    print("| setting | group | gain % [95 % CI] | T CPU × | worst step s | class | moves differ | after S1 |")
    print("|---|---|---|---|---|---|---|---|")
    for s, v in rows:
        tm = t.get(s, {})
        cls = "A" if tm.get("class_A") else "B" if tm.get("class_B") else "–"
        out = ("behind" if v["behind"] else "**continues**" if s in c["continue_"] else
               "in the full 10" if s in a["continue_"] else "")
        print(f"| {s} | {SCREEN[s][0]} | {ci(v)} | {tm.get('cpu_ratio') or 0:.2f} | {tm.get('worst_step') or 0:.1f} | "
              f"{cls} | {v['diverged']:.2f} | {out} |")
    print()
    print(f"Clearly behind: {', '.join(a['behind']) or 'none'}. Class A candidates (T CPU ≤ 1.2) among the rest: "
          f"{', '.join(a['class_a_candidates'])}.")
    print(f"Capped rule (A15): {', '.join(c['continue_'])}. Full rule (A6, for a continuation): "
          f"{', '.join(a['continue_'])}.")
    print(f"Factorial (A15, two levels): groups ranked {', '.join(f['ranked_groups'])}; levels "
          f"{', '.join(f['levels']) or 'none'}; new cell {', '.join(f['new_cells']) or 'none'}"
          f"{'; skipped ' + ', '.join(f['skipped_groups']) if f['skipped_groups'] else ''}.")


def predictions(rows_arg):
    from fbtune import rows as R
    from fbtune.stats import pairs, summarise, tree
    rules = {"2a": ("trans-40000", lambda lo, hi: "holds" if lo > -1.5 and hi < 1.5 else
                    "fails" if hi <= -1.5 or lo >= 1.5 else "inconclusive", lambda p: abs(p) <= 1.5),
             "2b": ("trans-2500", lambda lo, hi: "holds" if lo > -3 else "fails" if hi <= -3 else "inconclusive",
                    lambda p: p > -3),
             "3": ("prior-off", lambda lo, hi: "holds" if hi <= -5 else "fails" if lo > -5 else "inconclusive",
                   lambda p: p <= -5)}
    got = R.load(rows_arg.split(","), [v[0] for v in rules.values()], REPO / "units/e2.json", 0, 256)
    print("| prediction | setting | gain % [95 % CI], S1 panel, 20,000 replicates | verdict (A9) | point-only |")
    print("|---|---|---|---|---|")
    out = {}
    for k, (s, rule, point_rule) in rules.items():
        rs = [r for (ss, _u), r in got.items() if ss == s]
        v = summarise(tree(pairs(rs, "fan21", s)), reps=20000)
        verdict = rule(v["lo"], v["hi"])
        out[k] = dict(setting=s, point=v["point"], lo=v["lo"], hi=v["hi"], verdict=verdict,
                      point_only="holds" if point_rule(v["point"]) else "fails")
        print(f"| {k} | {s} | {ci(v)} | {verdict} | {out[k]['point_only']} |")
    Path(REPO / "out/report").mkdir(parents=True, exist_ok=True)
    (REPO / "out/report/predictions-2-3.json").write_text(json.dumps(out, indent=1) + "\n")


def final(path, timing=None):
    d = json.loads(Path(path).read_text())
    res = d["results"]
    tm = json.loads(Path(timing).read_text()) if timing else {}
    print(f"Tuning deals: E2 rr < {d.get('rr_max', 1024)}.")
    print()
    print("| setting | gain % [95 % CI] | T CPU × | worst step s | class A | class B |")
    print("|---|---|---|---|---|---|")
    for s in sorted(res, key=lambda s: -res[s]["point_log"]):
        v = res[s]
        span = f"{pc(v['gain'])} [{pc(v.get('lo'))}, {pc(v.get('hi'))}]" if "lo" in v else pc(v["gain"])
        print(f"| {s} | {span} | {v['t_cpu_ratio'] or 0:.2f} | {v.get('worst_step') or tm.get(s, {}).get('worst_step') or 0:.1f} | {v['class_A']} | "
              f"{v['class_B']} |")
    print()
    print(f"Class A winner: {d['class_A_winner']}; class B winner: {d['class_B_winner']}; **final: {d['final']}**"
          f"{' (switched to class B)' if d['switched_to_class_B'] else ''}.")
    print()
    print("| collection | best on its tuning deals | gain % | secondary arm |")
    print("|---|---|---|---|")
    for c, v in d["per_collection"].items():
        print(f"| {c} | {v['choice']} | {pc(v['gain'])} | {'yes' if v['secondary_arm'] else 'no'} |")


def confirm(path):
    d = json.loads(Path(path).read_text())
    cv = d.get("coverage", {})
    print(f"Bounds (A15 complete prefix, rows only): C1 rr < {d.get('c1_rr_below')} ({d.get('c1_deals')} deals: "
          + ", ".join(f"{c} {n}" for c, n in cv.get("c1_deals_a_collection", {}).items())
          + f"); C2 rr < {d.get('c2_rr_below')} ({d.get('c2_deals')} deals on {cv.get('c2_questions')} questions, "
          f"{cv.get('c2_deals_min')}–{cv.get('c2_deals_max')} a question); frozen check rr < {d.get('frozen_rr_below')} "
          f"({d['frozen_check']['deals']} deals)"
          + "".join(f"; secondary {c} rr < {b}" for c, b in d.get("secondary_rr_below", {}).items()) + ".")
    print()
    print("| C1 contrast | gain % [95 % CI] (E2 weighting) | fixed-question seed interval | wins / ties / losses |")
    print("|---|---|---|---|")
    for k, v in d["C1"].items():
        si = v["seed_interval"]
        print(f"| {k} | {ci(v)} | [{pc(si['lo'])}, {pc(si['hi'])}] | {v['wins']} / {v['ties']} / {v['losses']} |")
    print()
    print("By collection (C1, 95 % CI):")
    print()
    keys = list(d["C1"])
    print("| collection | deals | " + " | ".join(keys) + " |")
    print("|---|---|" + "---|" * len(keys))
    for c in d["C1"][keys[0]]["collections"]:
        cells = [ci(d["C1"][k]["collections"][c]) for k in keys]
        print(f"| {c} | {d['C1'][keys[0]]['collections'][c]['deals']} | " + " | ".join(cells) + " |")
    print()
    print("| C2 (HIF core) contrast | family-equal | deal-equal | deal-equal, questions resampled | w / t / l |")
    print("|---|---|---|---|---|")
    for k, v in d["C2"].items():
        print(f"| {k} | {ci(v['family_equal'])} | {ci(v['deal_equal'])} | {ci(v['deal_equal_by_question'])} | "
              f"{v['wins']} / {v['ties']} / {v['losses']} |")
    print()
    fz = d["frozen_check"]
    print(f"Frozen check: {fz['differ']} of {fz['deals']} games differ from the control's (bar: 0). "
          f"Worth shipping (point ≥ +1 % and lower end > 0 on C1, unrounded): **{d['worth_shipping']}**.")
    p1 = d["prediction_1"]
    print(f"Prediction 1: **{p1[0]}** (A9); point-only {p1[1]['point_rule']}.")
    p4 = d["prediction_4"]
    print(f"Prediction 4: **{p4['verdict']}**; point-only {p4.get('point_only')}" + "".join(
        f"; {c}: {v['arm']} vs the final {pc(v['point'])} [{pc(v['lo99'])}, {pc(v['hi99'])}] (99 %, "
        f"{v['deals']} deals)" for c, v in p4["per_collection"].items())
          + (f"; exactly 0 (the final is their choice): {', '.join(p4.get('exactly_zero', []))}"
             if p4.get("exactly_zero") else "") + ".")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "s1":
        s1(*sys.argv[2:6])
    elif cmd == "predictions":
        predictions(sys.argv[2])
    elif cmd == "final":
        final(*sys.argv[2:4])
    elif cmd == "confirm":
        confirm(sys.argv[2])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    sys.exit(main())

"""Confirmation analysis (PLAN.md §6 with amendment 1's A7 and A9). Written before any confirmation game.

    confirm.py C1_ROWS[,MORE] C2_ROWS[,MORE] OUT.json --final NAME [--secondary coll:SETTING,...] [--reps N]
               [--complete-prefix STAGE]

Arms: control, NAME (UINet 2.1), NAME@22 (UINet 2.2); a secondary arm per collection where final.py chose one (C1
deals of that collection only); "frozen" (the frozen FanBudget class) on C1 rr < 13 (65 deals). Rows are loaded complete
(fbtune/rows.py) or it refuses.

- C1 contrasts (final vs control, final@22 vs control, final@22 vs final): the registered point and hierarchical
  interval (E2 weighting), by collection, and the fixed-question seed interval (A7).
- C2 contrasts (the same three): family-equal (hierarchical within the HIF core), deal-equal with deals resampled,
  and deal-equal with questions then deals resampled (A7).
- Frozen check: every frozen game equals the control's in score and moves.
- Shipping: final vs control on C1 has point >= +1 % and lower end > 0.
- Prediction 1 (A9): holds if C1's upper end < +2 %, fails if the lower end >= +2 %, else inconclusive.
- --complete-prefix STAGE (amendment A15's hard stop at 08:00): C1 and C2 are each cut at the largest rr below which
  every main-arm job of stages/STAGE.jobs.json has its row (fbtune/stages.py prefix, rows only: a .failed key does
  not count). Each other comparison is cut on its own pair (results review P1): the frozen check where frozen and
  control both have rows (at most rr 13), a secondary arm where it and the final both have rows on its collection.
  The bounds, deal counts and coverage (C1 deals a collection, C2 deals a question) are written in OUT.
- Prediction 4 (A9): per secondary arm, its collection's C1 contrast against the final with a 99 % interval
  (Bonferroni over five collections); holds if every upper end <= +1 %, fails if any lower end > +1 %, else
  inconclusive; collections whose choice is the final have contrast exactly 0 (listed). The point-only verdict is
  written beside it.
- Every decision compares unrounded values (results review P0); the rounded ones are for display.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from fbtune import rows as R                                                    # noqa: E402
from fbtune import stats as S                                                   # noqa: E402

C1 = REPO / "units/confirm.json"
C2 = REPO / "units/confirm-hifcore.json"
FROZEN_RR = 13              # the frozen check (§6: 64 C1 deals): C1 rr < 13, 65 deals, 13 a collection (A15: the
                            # earlier bound 64 was used as an rr bound, 320 deals; corrected before any confirmation)


def contrast_c1(rows, a, b, reps):
    pr = S.pairs(rows, a, b)
    out = S.summarise(S.tree(pr), reps=reps)
    out["seed_interval"] = S.seed_interval(pr, reps=reps)       # the registered 20,000 (results review P1)
    out.update(S.wins(pr))
    return out


def contrast_c2(rows, a, b, reps):
    pr = S.pairs(rows, a, b)
    fam = S.summarise(S.tree(pr), reps=reps)
    return dict(family_equal={k: fam[k] for k in ("point", "lo", "hi", "se_log", "deals")},
                deal_equal=S.deal_equal(pr, reps=reps), deal_equal_by_question=S.deal_equal_by_question(pr, reps=reps),
                **S.wins(pr))


def main():
    c1_arg, c2_arg, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
    opt = lambda k: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else None      # noqa: E731
    final = opt("--final")
    reps = int(opt("--reps") or S.REPS)
    secondary = dict(x.split(":") for x in opt("--secondary").split(",")) if opt("--secondary") else {}
    arms = ["control", final, final + "@22"]
    b1, b2, bf, bsec = 1024, 10 ** 6, FROZEN_RR, {}
    if opt("--complete-prefix"):
        from fbtune.stages import prefix
        stage, rows_all = opt("--complete-prefix"), ",".join(c1_arg.split(",") + c2_arg.split(","))
        pf = prefix(stage, rows_all, arms, rows_only=True)["units"]
        b1, b2 = pf["c1"]["complete_below_rr"] or 0, pf["c2"]["complete_below_rr"] or 0
        bf = min(FROZEN_RR, prefix(stage, rows_all, ["frozen", "control"], rows_only=True)["units"]["c1"]
                 ["complete_below_rr"] or 0)
        for coll, arm in secondary.items():
            bsec[coll] = prefix(stage, rows_all, [arm, final], rows_only=True, collection=coll)["units"]["c1"][
                "complete_below_rr"] or 0
    c1 = R.load(c1_arg.split(","), arms, C1, 0, b1)
    c2 = R.load(c2_arg.split(","), arms, C2, 0, b2)
    fz = R.load(c1_arg.split(","), ["frozen", "control"], C1, 0, bf)
    r1, r2 = list(c1.values()), list(c2.values())
    cov1, cov2 = {}, {}
    for (s, _u), r in c1.items():
        if s == "control":
            cov1[r["collection"]] = cov1.get(r["collection"], 0) + 1
    for (s, _u), r in c2.items():
        if s == "control":
            cov2[r["question"]] = cov2.get(r["question"], 0) + 1
    doc = dict(final=final, arms=arms, secondary=secondary, c1_rr_below=b1, c2_rr_below=b2, frozen_rr_below=bf,
               secondary_rr_below=bsec,
               c1_deals=len({u for _s, u in c1}), c2_deals=len({u for _s, u in c2}),
               coverage=dict(c1_deals_a_collection=dict(sorted(cov1.items())),
                             c2_deals_a_question=dict(sorted(cov2.items())),
                             c2_questions=len(cov2), c2_deals_min=min(cov2.values(), default=0),
                             c2_deals_max=max(cov2.values(), default=0)))
    doc["C1"] = {f"{b} vs {a}": contrast_c1(r1, a, b, reps)
                 for a, b in (("control", final), ("control", final + "@22"), (final, final + "@22"))}
    doc["C2"] = {f"{b} vs {a}": contrast_c2(r2, a, b, reps)
                 for a, b in (("control", final), ("control", final + "@22"), (final, final + "@22"))}
    frozen = {u: r for (s, u), r in fz.items() if s == "frozen"}
    bad = [u for u, r in frozen.items() if (r["score"], r["moves"]) != (fz[("control", u)]["score"],
                                                                         fz[("control", u)]["moves"])]
    doc["frozen_check"] = dict(deals=len(frozen), differ=len(bad), keys=bad[:10])
    main_c = doc["C1"][f"{final} vs control"]
    pt, lo, hi = main_c["point_x"], main_c["lo_x"], main_c["hi_x"]          # unrounded (results review P0)
    doc["worth_shipping"] = bool(pt >= 1.0 and lo > 0)
    doc["prediction_1"] = ("holds" if hi < 2 else "fails" if lo >= 2 else "inconclusive",
                           dict(point=main_c["point"], lo=main_c["lo"], hi=main_c["hi"], point_rule=(
                               "holds" if pt < 2 else "fails")))
    p4 = {}
    rng = np.random.default_rng(S.SEED)
    for coll, arm in secondary.items():
        bs = bsec.get(coll, b1)
        got = R.load(c1_arg.split(","), [arm, final], C1, 0, bs, collection=coll)   # its collection only (A15 fix)
        rows = [r for r in got.values() if r["collection"] == coll]
        t = S.tree(S.pairs(rows, final, arm)).get(coll) if bs > 0 else None
        if not t:                    # the hard stop came before this arm's first complete deal (A15: arms run last)
            p4[coll] = dict(arm=arm, deals=0, point=None, lo99=None, hi99=None)
            continue
        b = S.boot_collection(t, rng, reps)
        x = S.exact(S.point(t), np.quantile(b, 0.005), np.quantile(b, 0.995))
        p4[coll] = dict(arm=arm, deals=len(rows) // 2, point=S.pct(S.point(t)), lo99=S.pct(np.quantile(b, 0.005)),
                        hi99=S.pct(np.quantile(b, 0.995)), point_x=x["point_x"], lo99_x=x["lo_x"], hi99_x=x["hi_x"])
    zero = sorted({r["collection"] for r in r1} - set(secondary))     # the final is their choice: contrast exactly 0
    if not secondary:
        verdict = "holds trivially (no per-collection arm differs from the final)" if final != "control" else \
            "not tested (no confirmation of a tuned setting)"
    elif any(v["lo99"] is not None and v["lo99_x"] > 1 for v in p4.values()):
        verdict = "fails"
    elif any(v["hi99"] is None for v in p4.values()):
        verdict = "inconclusive (unplayed by the hard stop: " + \
            ", ".join(c for c, v in p4.items() if v["hi99"] is None) + ")"
    elif all(v["hi99_x"] <= 1 for v in p4.values()):
        verdict = "holds"
    else:
        verdict = "inconclusive"
    pts = [v["point_x"] for v in p4.values() if v["point"] is not None]
    point_only = ("not available (no secondary arm played)" if secondary and not pts else
                  "fails" if any(x > 1 for x in pts) else "holds")
    doc["prediction_4"] = dict(verdict=verdict, point_only=point_only, per_collection=p4, exactly_zero=zero)
    Path(out_path).write_text(json.dumps(doc, indent=1) + "\n")
    print(f"C1 {final} vs control: {main_c['point']:+.2f} % [{main_c['lo']:+.2f}, {main_c['hi']:+.2f}]; "
          f"worth shipping: {doc['worth_shipping']}; frozen check differ {len(bad)} of {len(frozen)}")


if __name__ == "__main__":
    sys.exit(main())

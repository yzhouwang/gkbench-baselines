"""The S2 finalists by half of the tuning deals, and the cell against its levels (results review pass 1, P1; written
2026-12-04 05:50 after the final was chosen: descriptive, no decision rests on it).

    split_half.py ROWS[,MORE] OUT.json [--reps N]

For each finalist against E2's recorded fan21: rr < 256, rr 256–511 and rr < 512 (E2 weighting, hierarchical paired
bootstrap, N replicates, default the registered 20,000). Then the paired contrasts of the cell low-seq-z2+ord-32
against ord-32 and against low-seq-z2 on rr < 512 (same deals, the cell's rows against the level's).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fbtune import rows as R                                   # noqa: E402
from fbtune.stats import REPS, pairs, summarise, tree, wins    # noqa: E402

UNITS = Path(__file__).resolve().parents[1] / "units/e2.json"
FINALISTS = ["low-seq-z2+ord-32", "ord-32", "income-40", "rich-gate-2.0", "low-seq-z2"]
CELL, LEVELS = "low-seq-z2+ord-32", ["ord-32", "low-seq-z2"]


def keep(v):
    return {k: v[k] for k in ("point", "lo", "hi", "point_x", "lo_x", "hi_x", "point_log", "se_log", "deals")}


def main():
    rows_arg, out = sys.argv[1].split(","), sys.argv[2]
    reps = int(sys.argv[sys.argv.index("--reps") + 1]) if "--reps" in sys.argv else REPS
    doc = dict(reps=reps, units="units/e2.json", vs_fan21={}, cell_vs_levels={})
    for s in FINALISTS:
        doc["vs_fan21"][s] = {}
        for lo, hi in ((0, 256), (256, 512), (0, 512)):
            got = R.load(rows_arg, [s], UNITS, lo, hi)
            rs = [r for (ss, _u), r in got.items() if ss == s]
            doc["vs_fan21"][s][f"rr {lo}-{hi}"] = keep(summarise(tree(pairs(rs, "fan21", s)), reps=reps))
            v = doc["vs_fan21"][s][f"rr {lo}-{hi}"]
            print(f"{s:20s} rr {lo:3d}-{hi:3d}: {v['point_x']:+.2f} [{v['lo_x']:+.2f}, {v['hi_x']:+.2f}] n={v['deals']}")
    for lv in LEVELS:
        got = R.load(rows_arg, [CELL, lv], UNITS, 0, 512)
        pr = pairs(list(got.values()), lv, CELL)
        v = keep(summarise(tree(pr), reps=reps))
        v.update(wins(pr))
        doc["cell_vs_levels"][f"{CELL} vs {lv}"] = v
        print(f"{CELL} vs {lv} (rr < 512): {v['point_x']:+.2f} [{v['lo_x']:+.2f}, {v['hi_x']:+.2f}] n={v['deals']} "
              f"w/t/l {v['wins']}/{v['ties']}/{v['losses']}")
    Path(out).write_text(json.dumps(doc, indent=1) + "\n")


if __name__ == "__main__":
    sys.exit(main())

"""CPU and wall time a step and the two classes (PLAN.md §8 as amended: amendment 1, review P1).

    timing.py T_ROWS[,TAIL_ROWS...] OUT.json [--one-thread ROWS[,MORE]]

Every input row is a game played on the Mac at 2 threads with no cache (the timing sample T, and the tail panel of
amendment 1). For each setting:
- CPU a step: process CPU (both threads) a non-forced decision, mean over T's decisions; its ratio to the control on
  the same T deals: mean over mean (corrected 2026-12-04 after the results review; the ratio of totals is kept as
  cpu_ratio_of_totals);
- wall a step over T and the tail panel together: mean, p99, maximum; steps over 8 s and over 10 s;
- worst step: the maximum measured wall (no projection);
- class A: T's CPU ratio <= 1.2 and worst step < 8 s; class B: worst step < 8 s; the control belongs to both if its
  own worst step is under 8 s;
- with --one-thread: how many games differ in moves between 2 threads and 1 thread (same setting and deal).
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fbtune.stats import read_rows      # noqa: E402

T_RR = 13           # the timing sample is E2's rr < 13; the tail panel is the rest


def main():
    rows = read_rows(sys.argv[1].split(","))
    out_path = sys.argv[2]
    one = read_rows(sys.argv[sys.argv.index("--one-thread") + 1].split(",")) if "--one-thread" in sys.argv else []
    t_by, all_by = defaultdict(dict), defaultdict(dict)
    for r in rows:
        all_by[r["setting"]][r["unit"]] = r
        if r["rr"] < T_RR:
            t_by[r["setting"]][r["unit"]] = r
    one_moves = {(r["setting"], r["unit"]): r["moves"] for r in one}
    ctl = t_by.get("control", {})
    res = {}
    for s in sorted(all_by):
        tu = t_by.get(s, {})
        shared = sorted(set(tu) & set(ctl))
        cpu = np.concatenate([tu[u]["dcpu"] for u in tu]) if tu else np.zeros(0)
        wall = np.concatenate([r["dwall"] for r in all_by[s].values()])
        # §8: the ratio of CPU a step (mean over decisions) to the control's on the same deals (results review P0: it
        # was total over total, which weights by the number of decisions; corrected 2026-12-04 05:45)
        mean_s = np.concatenate([tu[u]["dcpu"] for u in shared]).mean() if shared else None
        mean_c = np.concatenate([ctl[u]["dcpu"] for u in shared]).mean() if shared else None
        ratio = float(mean_s / mean_c) if shared else None
        ratio_totals = (sum(sum(tu[u]["dcpu"]) for u in shared) / sum(sum(ctl[u]["dcpu"]) for u in shared)) if shared else None
        worst = float(wall.max()) if len(wall) else None
        cmp = [(k, m) for k, m in ((s, u) for u in all_by[s]) if (k, m) in one_moves]
        differ = sum(1 for k, m in cmp if one_moves[(k, m)] != all_by[s][m]["moves"])
        res[s] = dict(t_deals=len(tu), tail_deals=len(all_by[s]) - len(tu), decisions=int(len(wall)),
                      cpu_a_step=float(cpu.mean()) if len(cpu) else None, cpu_ratio=ratio, cpu_ratio_of_totals=ratio_totals,
                      wall_mean=float(wall.mean()), wall_p99=float(np.quantile(wall, 0.99)), wall_max=worst,
                      steps_over_8s=int((wall > 8).sum()), steps_over_10s=int((wall > 10).sum()), worst_step=worst,
                      moves_vs_one_thread=dict(compared=len(cmp), differ=differ),
                      class_A=bool(ratio is not None and ratio <= 1.2 and worst < 8.0), class_B=bool(worst < 8.0))
    Path(out_path).write_text(json.dumps(res, indent=1) + "\n")
    for s, v in res.items():
        cr = "-" if v["cpu_ratio"] is None else f"{v['cpu_ratio']:.3f}"
        print(f"{s:18s} cpu/step {v['cpu_a_step'] or 0:.3f}s x{cr} wall mean {v['wall_mean']:.3f} "
              f"p99 {v['wall_p99']:.2f} max {v['wall_max']:.2f} >8s {v['steps_over_8s']} "
              f"A {v['class_A']} B {v['class_B']} 1t-differ {v['moves_vs_one_thread']}")


if __name__ == "__main__":
    sys.exit(main())

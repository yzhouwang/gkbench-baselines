"""lane_append.py: lines to append to the lanes' queues for one or more steps of addendum 8 (PILOT.md), each stage's
jobs [LO:HI] cut into contiguous ranges by the lanes' weights (their speeds: the lanes reach these items together,
having been cut to end the registered work together).

    lane_append.py OUTDIR LANE=W,... STAGE:SNAP:FOLDER:LO:HI ...
                            writes OUTDIR/append-<lane>.txt ("STAGE SNAP A:B FOLDER" a line), prints the cut

Every stage list must exist under stages/; the ranges of a stage cover [LO:HI] exactly, in the lanes' order.
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
outdir = Path(sys.argv[1])
lanes = [(x.split("=")[0], float(x.split("=")[1])) for x in sys.argv[2].split(",")]
tot = sum(w for _, w in lanes)
plan = {n: [] for n, _ in lanes}
for spec in sys.argv[3:]:
    stage, snap, folder, lo, hi = spec.split(":")
    lo, hi = int(lo), int(hi)
    n_jobs = len(json.loads((REPO / "stages" / f"{stage}.jobs.json").read_bytes())["jobs"])
    assert 0 <= lo < hi <= n_jobs, f"{stage}: [{lo}:{hi}] outside its {n_jobs} jobs"
    assert (REPO / "out" / "snap" / snap / "fbtune" / "play.py").exists(), f"no snapshot {snap}"
    k, cut, line = lo, 0.0, f"{stage} [{lo}:{hi}]:"
    for j, (n, w) in enumerate(lanes):
        cut += w / tot
        end = hi if j == len(lanes) - 1 else lo + round(cut * (hi - lo))
        if end > k:
            plan[n].append(f"{stage} {snap} {k}:{end} {folder}")
            line += f" {n} [{k}:{end}] {end - k}"
        k = end
    print(line)
outdir.mkdir(parents=True, exist_ok=True)
for n, items in plan.items():
    (outdir / f"append-{n}.txt").write_text("".join(x + "\n" for x in items))

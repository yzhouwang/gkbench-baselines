"""lane_plan.py: the rest of the pilot as fixed queues for four lanes on the workstation and the laptop, with no Mac
and no Colab (the user, 2026-12-04 18:1x, asked for all the work to move to the workstation and the laptop, with no Colab and
no Mac).

There is no claim loop between the two machines, so the lanes get disjoint slices of each stage's unplayed jobs, and
every run starts with a static peer file out/STAGE/static.peer: "D<TAB>key" for every job with a row (or a failure)
in any rows file on the Mac when the plan was made. Order (RUNS.md, the CPU budget of 17:50, with N3/N4's interim
first because it decides N5): the reuse tail, N3/N4 to rr < 418, the stack to rr < 837, N2 to rr < 418, the selective arm to rr < 418, then N3/N4 and the selective
arm to rr < 837. N5 is not in the plan: addendum 7's rule is applied at N3's interim read and, if it holds, its
lines are inserted into the queues by hand. Each phase's unplayed jobs are cut into contiguous index ranges by the
lanes' measured speeds (the laptop plays about 0.75 of the workstation's games a worker). The reuse arms run only
from their own code (cf28e1e7fbed), which only the workstation holds, so the reuse tail is workstation lane A's.

    lane_plan.py            writes out/lanes/queue-<lane>.txt ("STAGE SNAP A:B FOLDER" a line) and
                            out/FOLDER/static.peer, prints the plan
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from fbtune.colab_claims import row_keys          # noqa: E402

FOLDER = {"pilot-reuse": "pilot-reuse", "pilot-stack": "pilot-stack", "pilot-nr3": "pilot-nr3", "pilot-nr2": "pilot-nr",
          "pilot-sel": "pilot-sel"}
R, D, H = "cf28e1e7fbed", "d797c423e682", "5890e822fb60"
PHASES = [("pilot-reuse", 0, 8370, R), ("pilot-nr3", 0, 4180, D), ("pilot-stack", 0, 8370, D), ("pilot-nr2", 0, 2090, D),
          ("pilot-sel", 0, 2090, H), ("pilot-nr3", 4180, 8370, D), ("pilot-sel", 2090, 4185, H)]
LANES = [("ws-A", 1.0), ("ws-B", 1.0), ("lap-A", 0.75), ("lap-B", 0.75)]

done, plan = {}, {n: [] for n, _ in LANES}
for stage, folder in FOLDER.items():
    keys = set()
    for p in sorted((REPO / "out" / folder).rglob("*.jsonl.gz")):
        keys |= row_keys(str(p), failed=True)
    done[stage] = keys
    (REPO / "out" / folder / "static.peer").write_text("".join(f"D\t{k}\n" for k in sorted(keys)))
for stage, lo, hi, snap in PHASES:
    jobs = json.loads((REPO / "stages" / f"{stage}.jobs.json").read_bytes())["jobs"]
    todo = [i for i in range(lo, hi) if f"{jobs[i][0]}|{jobs[i][1]}" not in done[stage]]
    lanes = [("ws-A", 1.0)] if stage == "pilot-reuse" else LANES
    tot = sum(w for _, w in lanes)
    k, cut = 0, 0.0
    line = f"{stage} [{lo}:{hi}] {len(todo)} unplayed:"
    for j, (n, w) in enumerate(lanes):
        cut += w / tot
        end = len(todo) if j == len(lanes) - 1 else round(cut * len(todo))
        part = todo[k:end]
        if part:
            a, b = part[0], part[-1] + 1
            plan[n].append(f"{stage} {snap} {a}:{b} {FOLDER[stage]}")
            line += f" {n} [{a}:{b}] {len(part)}"
        k = end
    print(line)
for n, items in plan.items():
    (REPO / "out" / "lanes" / f"queue-{n}.txt").write_text("".join(x + "\n" for x in items))
print({s: len(v) for s, v in done.items()})

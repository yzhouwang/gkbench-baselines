"""lane_plan3.py: the third cut of the pilot's rest (the first: lane_plan.py, 18:18; the second: lane_plan2.py, 19:27,
when the Mac joined at an assumed 1.15 workstation lanes). The Mac's first item ran at about 1.8 lanes, so the
items no lane has started are cut again, so that the five lanes end together.

Each lane keeps its live queue (out/lanes/plan2/queue-<lane>.txt) through its item under way (KEEP: the stage of
that item, the last line of it kept). The jobs of the kept items are taken out; every phase's other unplayed jobs
(read from out/FOLDER/static.peer) are cut into contiguous index ranges by the weights given for that phase (a
lane with no weight in a phase gets none of it), in the phases' order, and the cut is checked to cover exactly the
unplayed jobs of the second cut minus the kept items.

    lane_plan3.py WEIGHTS.json       {"keep": {"ws-A": "pilot-nr5", ...},
                                      "phases": [[stage, lo, hi, snap, {"ws-A": w, ...}], ...]}
                                     writes out/lanes/plan3/queue-<lane>.txt and prints the plan
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FOLDER = {"pilot-nr3": "pilot-nr3", "pilot-nr2": "pilot-nr", "pilot-sel": "pilot-sel"}

spec = json.loads(Path(sys.argv[1]).read_text())
heads, kept, old = {}, {}, {}
for n, stage in spec["keep"].items():
    lines = [x for x in (REPO / "out/lanes/plan2" / f"queue-{n}.txt").read_text().splitlines() if x.strip() and not x.startswith("#")]
    k = min(i for i, x in enumerate(lines) if x.split()[0] == stage)
    heads[n] = lines[:k + 1]
    for i, x in enumerate(lines):
        st, sn, sl, fo = x.split()
        a, b = map(int, sl.split(":"))
        if st not in FOLDER:
            continue
        (kept if i <= k else old).setdefault(st, []).append((a, b))

done = {}
for stage, folder in FOLDER.items():
    p = REPO / "out" / folder / "static.peer"
    done[stage] = {x.split("\t", 1)[1] for x in p.read_text().splitlines() if x.startswith("D\t")}

plan = {n: list(h) for n, h in heads.items()}
for stage, lo, hi, snap, weights in spec["phases"]:
    jobs = json.loads((REPO / "stages" / f"{stage}.jobs.json").read_bytes())["jobs"]
    unplayed = lambda i: f"{jobs[i][0]}|{jobs[i][1]}" not in done[stage]
    inkept = {i for a, b in kept.get(stage, []) if lo <= a < hi for i in range(a, b)}
    todo = [i for i in range(lo, hi) if unplayed(i) and i not in inkept]
    was = sorted(i for a, b in old.get(stage, []) if lo <= a < hi for i in range(a, b) if unplayed(i))
    assert todo == was, f"{stage} [{lo}:{hi}]: unplayed jobs differ from the second cut's ({len(todo)} vs {len(was)})"
    lanes = [(n, w) for n, w in weights.items() if w > 0]
    tot = sum(w for _, w in lanes)
    k, cut = 0, 0.0
    line = f"{stage} [{lo}:{hi}] {len(todo)} unplayed outside the kept items (second cut: the same {len(was)}):"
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
outdir = REPO / "out" / "lanes" / "plan3"
outdir.mkdir(parents=True, exist_ok=True)
for n, items in plan.items():
    (outdir / f"queue-{n}.txt").write_text("".join(x + "\n" for x in items))

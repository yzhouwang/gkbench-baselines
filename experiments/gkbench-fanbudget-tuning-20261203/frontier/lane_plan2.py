"""lane_plan2.py: the pilot's four unstarted phases cut again over five lanes when the Mac may play again (the user,
2026-12-04 19:2x, allowed the Mac's CPU again); frontier/lane_plan.py made the first cut at 18:18.

Each existing lane keeps its queue up to and including its pilot-nr5 line (the items it has done and the one under
way), read from out/lanes/remote/queue-<lane>.txt (the machines' copies). The four phases nobody has started (N2 to
rr < 418, pilot-sel to rr < 418, N3/N4 to rr < 837, pilot-sel to rr < 837) are cut again into contiguous index
ranges of their unplayed jobs, in that order, by the weights given: a lane's weight is its share of every phase,
chosen so that the lanes end together (each lane's speed times the time it has left once its current item ends).
"Unplayed" is read from out/FOLDER/static.peer, the file every lane run starts from (equal on the three machines),
and the cut is checked to cover exactly the unplayed jobs of the old cut. N5 to rr < 837 is not in the plan
(addendum 7: only once every registered arm is complete).

    lane_plan2.py ws-A=W ws-B=W lap-A=W lap-B=W mac-A=W
                            writes out/lanes/plan2/queue-<lane>.txt and prints the plan
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FOLDER = {"pilot-nr3": "pilot-nr3", "pilot-nr2": "pilot-nr", "pilot-sel": "pilot-sel"}
D, H = "d797c423e682", "5890e822fb60"
PHASES = [("pilot-nr2", 0, 2090, D), ("pilot-sel", 0, 2090, H), ("pilot-nr3", 4180, 8370, D), ("pilot-sel", 2090, 4185, H)]

lanes = [(a.split("=")[0], float(a.split("=")[1])) for a in sys.argv[1:]]
assert lanes and all(w > 0 for _, w in lanes), "give LANE=WEIGHT arguments"
tot = sum(w for _, w in lanes)

heads, old = {}, {}
for n, _ in lanes:
    q = REPO / "out" / "lanes" / "remote" / f"queue-{n}.txt"
    if not q.exists():
        heads[n] = []
        continue
    lines = [x for x in q.read_text().splitlines() if x.strip() and not x.startswith("#")]
    k = max(i for i, x in enumerate(lines) if x.split()[0] == "pilot-nr5")
    heads[n] = lines[:k + 1]
    for x in lines[k + 1:]:
        st, sn, sl, fo = x.split()
        a, b = map(int, sl.split(":"))
        old.setdefault(st, []).append((a, b))

done = {}
for stage, folder in FOLDER.items():
    p = REPO / "out" / folder / "static.peer"
    done[stage] = {x.split("\t", 1)[1] for x in p.read_text().splitlines() if x.startswith("D\t")}

plan = {n: list(heads[n]) for n, _ in lanes}
for stage, lo, hi, snap in PHASES:
    jobs = json.loads((REPO / "stages" / f"{stage}.jobs.json").read_bytes())["jobs"]
    unplayed = lambda i: f"{jobs[i][0]}|{jobs[i][1]}" not in done[stage]
    todo = [i for i in range(lo, hi) if unplayed(i)]
    was = sorted(i for a, b in old.get(stage, []) if lo <= a < hi for i in range(a, b) if unplayed(i))
    assert todo == was, f"{stage} [{lo}:{hi}]: the new cut's unplayed jobs differ from the old cut's ({len(todo)} vs {len(was)})"
    k, cut = 0, 0.0
    line = f"{stage} [{lo}:{hi}] {len(todo)} unplayed (old cut: the same {len(was)}):"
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
outdir = REPO / "out" / "lanes" / "plan2"
outdir.mkdir(parents=True, exist_ok=True)
for n, items in plan.items():
    (outdir / f"queue-{n}.txt").write_text("".join(x + "\n" for x in items))
print({s: len(v) for s, v in done.items()})

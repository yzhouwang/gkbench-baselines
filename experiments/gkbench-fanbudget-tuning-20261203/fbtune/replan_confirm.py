"""replan.py Q R3_SIZES STOP_HHMM OUTDIR [--r3-at X]: rebalance the split beyond list position Q with measured rates.

Each machine first finishes its current share below Q (remaining = share jobs below Q not yet done by anyone); beyond
Q, units in list order go to the machine that would be free first (greedy list scheduling at the rates below). The
round-3 Colab slices (R3_SIZES, e.g. 370,320,270, laid end to end from X) are left to Colab; without --r3-at, X is the
position the machines would reach 13 minutes before STOP (computed with no round 3). Prints the projection; writes
OUTDIR/add-<h>.txt (key<TAB>epoch to append to h's .started), OUTDIR/drop-<h>.txt (keys whose reserve h must drop) and
OUTDIR/replan.json."""
import json
import sys
import time
from pathlib import Path
sys.path.insert(0, "<workspace>/fanbudget-tuning-20261203")
from fbtune.colab_claims import row_keys        # noqa: E402

R = Path("<workspace>/fanbudget-tuning-20261203")
RATES = {"ws": 45.0, "mac": 24.5, "lap": 16.9}          # rows a minute, 06:30-06:46
R2 = (7200, 8360)
q, sizes, stop, out = int(sys.argv[1]), [int(x) for x in sys.argv[2].split(",")], sys.argv[3], Path(sys.argv[4])
r3_at = int(sys.argv[sys.argv.index("--r3-at") + 1]) if "--r3-at" in sys.argv else None
part = json.loads((R / "out/confirm/partition-0615/partition.json").read_text())
jobs = json.loads((R / "stages/confirm.jobs.json").read_text())["jobs"]
keys = [f"{s}|{u}" for s, u, _ in jobs]
pos = {k: i for i, k in enumerate(keys)}
share = {h: [ln.split("\t")[0] for ln in (R / f"out/confirm/partition-0615/res-{h}.txt").read_text().splitlines()]
         for h in RATES}
owner = {k: h for h, ks in share.items() for k in ks}
done = set(row_keys(str(R / "out/confirm/confirm-mac.jsonl.gz"), failed=False))
for ln in (R / "out/confirm/confirm-mac.jsonl.gz.peer").read_text().splitlines():
    p = ln.split("\t")
    if p[0] == "D":
        done.add(p[1])
now = time.time()
t_stop = time.mktime(time.strptime(time.strftime("%Y-%m-%d ") + stop, "%Y-%m-%d %H%M"))
left_min = (t_stop - now) / 60
fronts = {h: next((pos[k] for k in share[h] if k not in done), None) for h in RATES}
assert max(fronts.values()) < q - 300, f"a machine is too close to Q: {fronts}"


def simulate(r3):
    """(per-position finish minute, new owner beyond Q); Colab ranges count as done at 0 (if they finish)."""
    colab = [R2] + ([(r3, r3 + sum(sizes))] if r3 is not None else [])
    inc = lambda i: any(a <= i < b for a, b in colab)            # noqa: E731
    t = {h: 0.0 for h in RATES}
    fin = {}
    for i in range(len(keys)):                       # below Q: the current shares, in list order per machine
        if i >= q:
            break
        k = keys[i]
        if k in done or inc(i) or k not in owner:
            fin[i] = 0.0
            continue
        h = owner[k]
        t[h] += 1 / RATES[h]
        fin[i] = t[h]
    new = {}
    i = q
    while i < len(keys):
        j = i
        while j < len(keys) and jobs[j][1] == jobs[i][1]:
            j += 1
        mine = [x for x in range(i, j) if not inc(x) and keys[x] not in done]
        if mine:
            h = min(t, key=lambda m: t[m] + len(mine) / RATES[m])
            for x in mine:
                t[h] += 1 / RATES[h]
                fin[x] = t[h]
                new[keys[x]] = h
        for x in range(i, j):
            fin.setdefault(x, 0.0)
        i = j
    return fin, new


def prefix_at(fin, minute):
    return next((i for i in range(len(keys)) if fin.get(i, 1e9) > minute), len(keys))


fin0, _ = simulate(None)
if r3_at is None:
    r3_at = prefix_at(fin0, left_min - 13)
    while r3_at < len(keys) and jobs[r3_at][1] == jobs[r3_at - 1][1]:
        r3_at += 1
fin, new = simulate(r3_at)
adds = {h: [] for h in RATES}
drops = {h: [] for h in RATES}
for k, h in new.items():
    if owner.get(k) != h:
        adds[h].append(k)
        if k in owner:
            drops[owner[k]].append(k)
out.mkdir(parents=True, exist_ok=True)
for h in RATES:
    (out / f"add-{h}.txt").write_text("".join(f"{k}\t{part['epoch']}\n" for k in adds[h]))
    (out / f"drop-{h}.txt").write_text("".join(f"{k}\n" for k in drops[h]))
slices, a = [], r3_at
for s in sizes:
    slices.append((a, a + s))
    a += s
doc = dict(at=time.strftime("%F %T"), q=q, rates=RATES, fronts=fronts, minutes_to_stop=round(left_min, 1),
           prefix_at_stop_without_r3=prefix_at(fin0, left_min), prefix_at_stop=prefix_at(fin, left_min),
           r3_slices=slices, adds={h: len(v) for h, v in adds.items()}, drops={h: len(v) for h, v in drops.items()},
           old_prefix_at_stop=None)
(out / "replan.json").write_text(json.dumps(doc, indent=1) + "\n")
print(json.dumps(doc))

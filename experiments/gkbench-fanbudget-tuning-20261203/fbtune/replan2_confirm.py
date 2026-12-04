"""replan2.py Q STOP_HHMM OUTDIR [--rates ws,mac,lap] [--extra h=N]: rebalance beyond list position Q from the CURRENT
ownership (each machine's reserve claims, key<TAB>EPOCH, in the sync's claims files; Colab claims are Colab's).

Each machine first plays its EXTRA jobs (work outside its share, such as the Mac's refill of [7600:8000]) and its owned
jobs below Q; beyond Q, each unit's machine-owned jobs go to the machine that would be free first at the rates.
Writes OUTDIR/add-<h>.txt, OUTDIR/drop-<h>.txt and OUTDIR/replan.json; prints the projection."""
import collections
import json
import sys
import time
from pathlib import Path
R = Path("<workspace>/fanbudget-tuning-20261203")
st = R / "out/confirm/confirm-mac.jsonl.gz.sync"
E = "1796340300"
q, stop, out = int(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
opt = lambda k: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else None       # noqa: E731
rates = dict(zip(("ws", "mac", "lap"), map(float, (opt("--rates") or "44.8,23.3,15.9").split(","))))
extra = collections.Counter({kv.split("=")[0]: int(kv.split("=")[1]) for kv in (opt("--extra") or "").split(",") if kv})
jobs = json.loads((R / "stages/confirm.jobs.json").read_text())["jobs"]
keys = [f"{s}|{u}" for s, u, _ in jobs]
done, owner, colab = set(), {}, set()
for h in ("ws", "lap", "mac"):
    for ln in (st / f"{h}.claims").read_text().splitlines():
        p = ln.split("\t")
        if p[0] == "D":
            done.add(p[1])
        elif p[0] == "S" and len(p) == 3 and p[2] == E:
            owner[p[1]] = h
for ln in (st / "colab.claims").read_text().splitlines():
    p = ln.split("\t")
    if len(p) < 2:                              # a released block with no rows gives an empty line
        continue
    (done if p[0] == "D" else colab).add(p[1])
mine = {i: owner[k] for i, k in enumerate(keys) if k in owner and k not in done and k not in colab}
for i in range(7600, 8000):                    # the Mac's refill of fbt3-b7's dead slice (07:09), in list order
    if keys[i] not in done and keys[i] not in colab and keys[i] not in owner:
        mine[i] = "mac"
fronts = {h: min((i for i, m in mine.items() if m == h), default=None) for h in rates}
assert max(f for f in fronts.values() if f is not None) < q - 400, f"a machine is too close to Q: {fronts}"
left = (time.mktime(time.strptime(time.strftime("%Y-%m-%d ") + stop, "%Y-%m-%d %H%M")) - time.time()) / 60


def run(reassign):
    t = {h: extra[h] / rates[h] for h in rates}
    fin, new = {}, {}
    i = 0
    while i < len(keys):
        j = i
        while j < len(keys) and jobs[j][1] == jobs[i][1]:
            j += 1
        idx = [x for x in range(i, j) if x in mine]
        if idx:
            if reassign and i >= q:
                h = min(t, key=lambda m: t[m] + len(idx) / rates[m])
                for x in idx:
                    new[x] = h
            for x in idx:
                hh = new.get(x, mine[x])
                t[hh] += 1 / rates[hh]
                fin[x] = t[hh]
        i = j
    pre = next((x for x in range(len(keys)) if keys[x] not in done and keys[x] not in colab
                and fin.get(x, 1e9) > left), len(keys))
    return pre, new, t


pre0, _, t0 = run(False)
pre1, new, t1 = run(True)
adds, drops = collections.defaultdict(list), collections.defaultdict(list)
for x, h in new.items():
    if mine[x] != h:
        adds[h].append(keys[x])
        drops[mine[x]].append(keys[x])
out.mkdir(parents=True, exist_ok=True)
for h in rates:
    (out / f"add-{h}.txt").write_text("".join(f"{k}\t{E}\n" for k in adds[h]))
    (out / f"drop-{h}.txt").write_text("".join(f"{k}\n" for k in drops[h]))
doc = dict(at=time.strftime("%F %T"), q=q, rates=rates, extra=dict(extra), fronts=fronts,
           minutes_to_stop=round(left, 1), prefix_at_stop_now=pre0, prefix_at_stop_after=pre1,
           adds={h: len(adds[h]) for h in rates}, drops={h: len(drops[h]) for h in rates})
(out / "replan.json").write_text(json.dumps(doc, indent=1) + "\n")
print(json.dumps(doc))

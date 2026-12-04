"""partition.py OUTDIR MARGIN EXPIRE_HHMM: split the confirmation's list ahead of its front among the three machines so
they stop playing the same jobs (2026-12-04 06:15: all three pools work at the same front, and each starts the jobs
the others started in the last sync cycle; about a third of the machines' games since 05:30 were played twice).

From P0 (the furthest job done or started by any machine, plus MARGIN, at a unit boundary) to the end of the list,
each unit (its adjacent jobs) goes to one machine by smooth weighted round robin with the weights below (rows a
minute, 05:45-06:12), skipping the Colab ranges. Writes OUTDIR/res-<host>.txt: "key<TAB>epoch" lines that the host
appends to its own .started file. done_keys.py sends them to the other two machines as "started" claims, fresh until
epoch + 45 min, so they skip those jobs; the host itself does not read its own .started and plays them.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, "<workspace>/fanbudget-tuning-20261203")
from fbtune.colab_claims import row_keys        # noqa: E402

REPO = Path("<workspace>/fanbudget-tuning-20261203")
WEIGHTS = {"ws": 49.9, "mac": 25.1, "lap": 17.0}
COLAB = [(7200, 8360), (12000, 13080)]          # round 2 (playing) and round 3 (from about 07:00)
PEER_TTL = 45 * 60

out, margin, hhmm = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
out.mkdir(parents=True, exist_ok=True)
jobs = json.loads((REPO / "stages/confirm.jobs.json").read_text())["jobs"]
keys = [f"{s}|{u}" for s, u, _ in jobs]
pos = {k: i for i, k in enumerate(keys)}

done, started = set(row_keys(str(REPO / "out/confirm/confirm-mac.jsonl.gz"), failed=False)), set()
for line in (REPO / "out/confirm/confirm-mac.jsonl.gz.peer").read_text().splitlines():
    p = line.split("\t")
    if p[0] == "D":
        done.add(p[1])
    elif p[0] == "S" and len(p) == 3 and float(p[2]) < time.time() + 60:    # a machine's own start, not a Colab reserve
        started.add(p[1])
for line in (REPO / "out/confirm/confirm-mac.jsonl.gz.started").read_text().splitlines():
    started.add(line.split("\t")[0])
edge = max(pos[k] for k in done | started if k in pos)
p0 = edge + margin
while p0 < len(keys) and p0 > 0 and jobs[p0][1] == jobs[p0 - 1][1]:
    p0 += 1
in_colab = lambda i: any(a <= i < b for a, b in COLAB)          # noqa: E731

exp = time.mktime(time.strptime(time.strftime("%Y-%m-%d ") + hhmm, "%Y-%m-%d %H%M"))
epoch = int(exp - PEER_TTL)
credit = {h: 0.0 for h in WEIGHTS}
total = sum(WEIGHTS.values())
res = {h: [] for h in WEIGHTS}
units = {h: 0 for h in WEIGHTS}
i = p0
while i < len(keys):
    j = i
    while j < len(keys) and jobs[j][1] == jobs[i][1]:
        j += 1
    for h in credit:
        credit[h] += WEIGHTS[h]
    h = max(credit, key=credit.get)
    credit[h] -= total
    units[h] += 1
    res[h] += [keys[x] for x in range(i, j) if not in_colab(x) and keys[x] not in done]
    i = j
for h, ks in res.items():
    (out / f"res-{h}.txt").write_text("".join(f"{k}\t{epoch}\n" for k in ks))
doc = dict(at=time.strftime("%F %T"), edge=edge, p0=p0, margin=margin, weights=WEIGHTS, colab=COLAB,
           epoch=epoch, fresh_until=time.strftime("%T", time.localtime(epoch + PEER_TTL)),
           jobs={h: len(v) for h, v in res.items()}, units=units)
(out / "partition.json").write_text(json.dumps(doc, indent=1) + "\n")
print(json.dumps(doc))

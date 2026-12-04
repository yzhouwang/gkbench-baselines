"""byq.py: where the third candidate's gain comes from: by collection and by question."""
import collections
import sys

import numpy as np

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import sim

z = np.load(sim.REPO / "out/frontier/run4.npz", allow_pickle=True)
names = list(z["names"]); wa = z["wa"]; val = z["val"]
rows, _ = sim.load("BD")
j0 = names.index("tuned")
g = lambda nm: 100 * (val[names.index(nm)] / val[j0] - 1)                 # noqa: E731
A = g("S+race top3 16/32 z1.0"); B = g("S+brace top3 16/32 z1.0 g0.02 t0.05"); C = g("S+top2x64"); D = g("control")

# coverage of the proposer by collection: rank of the best move by all worlds
cov = collections.defaultdict(lambda: collections.Counter()); short = collections.defaultdict(lambda: collections.defaultdict(list))
for r in rows:
    mu = r["x"].mean(axis=1)
    b = int(np.argmax(mu))
    cov[r["set"]][min(b, 3)] += 1
    for k in (1, 2, 3, 4):
        short[r["set"]][k].append(1 - mu[:k].max() / mu.max())
print("collection: states; best move is the proposer's 1st / 2nd / 3rd / later; shortfall of a top-k menu at full precision (% a decision), k = 1..4; mean neff; mean legal moves")
for s, c in cov.items():
    n = sum(c.values())
    rs = [r for r in rows if r["set"] == s]
    print(f"  {s:20s} {n:5d}  " + " / ".join(f"{c[k]/n:.3f}" for k in range(4)) + "   " + "  ".join(f"{100*np.mean(short[s][k]):.3f}" for k in (1, 2, 3, 4))
          + f"   {np.mean([r['neff'] for r in rs]):.2f}  {np.mean([len(r['moves']) for r in rs]):.2f}")

byq = collections.defaultdict(list)
for i, r in enumerate(rows):
    byq[(r["set"], r["q"])].append(i)
print("\nquestion: states; judged gain over tuned, % a decision: race top3 16/32 z1 | the same with the prior | top2x64 | control;  share of the pooled race gain")
tot = A.sum()
for (s, q), idx in sorted(byq.items(), key=lambda kv: -A[kv[1]].sum()):
    idx = np.array(idx)
    print(f"  {s:10s} {q:12s} {len(idx):4d}  {A[idx].mean():+7.3f} | {B[idx].mean():+7.3f} | {C[idx].mean():+7.3f} | {D[idx].mean():+7.3f}   {A[idx].sum()/tot:+.3f}")
# without the three largest questions
order = sorted(byq.items(), key=lambda kv: -A[kv[1]].sum())
for drop in (1, 2, 3, 5):
    keep = np.array([i for kv in order[drop:] for i in kv[1]])
    print(f"without the {drop} largest: race {A[keep].mean():+.3f}, with prior {B[keep].mean():+.3f}, top2x64 {C[keep].mean():+.3f}, control {D[keep].mean():+.3f}  ({len(keep)} states)")
# median over questions and share of questions with a gain
qa = np.array([A[np.array(i)].mean() for i in byq.values()]); qb = np.array([B[np.array(i)].mean() for i in byq.values()]); qc = np.array([C[np.array(i)].mean() for i in byq.values()])
print(f"questions {len(qa)}: race gain > 0 in {np.mean(qa > 0):.2f}, median {np.median(qa):+.3f}; with prior > 0 in {np.mean(qb > 0):.2f}, median {np.median(qb):+.3f}; top2x64 > 0 in {np.mean(qc > 0):.2f}, median {np.median(qc):+.3f}")

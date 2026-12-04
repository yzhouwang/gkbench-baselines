"""reuse_cost.py: logical cost of the reuse arms' games against the stored tuned rows of the same deals (no score is
read): decisions reused, world-actions and kernel searches a game, for every deal an arm has played so far."""
import glob
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from fbtune.rows import read_strict     # noqa: E402

T = "low-seq-z2+ord-32"
stored = {}
for f in sorted(glob.glob(str(REPO / "out/confirm/**/*.jsonl.gz"), recursive=True)):
    for r in read_strict(f):
        if r["setting"] == T:
            stored[r["unit"]] = r
arms = {}
for stage in ("pilot-race", "pilot-reuse", "pilot-sel"):
    for f in sorted(glob.glob(str(REPO / f"out/{stage}/**/*.jsonl.gz"), recursive=True)):
        for r in read_strict(f):
            arms.setdefault(r["setting"], {})[r["unit"]] = r
for arm, rows in sorted(arms.items()):
    both = [(r, stored[u]) for u, r in rows.items() if u in stored]
    n = len(both)
    if not n:
        continue
    dec = sum(len(r["dkind"]) for r, _s in both)
    reused = sum(r["dkind"].count("r") for r, _s in both)
    print(f"{arm:18s} games {n:5d}; decisions a game {dec / n:5.1f} (tuned {sum(len(s['dkind']) for _r, s in both) / n:5.1f}); "
          f"reused {reused / dec:.3f}; world-actions x tuned {sum(r['world_actions'] for r, _s in both) / sum(s['world_actions'] for _r, s in both):.3f}; "
          f"kernel searches x tuned {sum(r['native_searches'] for r, _s in both) / sum(s['native_searches'] for _r, s in both):.3f}")

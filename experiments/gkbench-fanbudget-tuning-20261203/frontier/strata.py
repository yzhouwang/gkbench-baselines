"""strata.py: the leading rules by stratum (from run4's stored per-state means), and the kinds of change."""
import json
import sys

import numpy as np

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import sim

z = np.load(sim.REPO / "out/frontier/run4.npz", allow_pickle=True)
names = list(z["names"]); wa = z["wa"]; val = z["val"]
types = json.load(open(sim.REPO / "out/frontier/run4-types.json"))
rows, _ = sim.load("BD")
PICK = ["control", "S+top2x64", "S+top3x20", "S+race top3 16/32 z1.0", "S+brace top3 16/32 z1.0 g0.02 t0.05",
        "S+brace top3 8/16/24 z1.0 g0.02 t0.05", "S+brace top4 8/16/32 z1.0 g0.02 t0.05", "S+race top3 8/16/24 z0.5"]
STRATA = [
    ("all", lambda r: True),
    ("neff < 1.25", lambda r: r["neff"] < 1.25), ("neff 1.25-2.5", lambda r: 1.25 <= r["neff"] <= 2.5), ("neff > 2.5", lambda r: r["neff"] > 2.5),
    ("turns left <= 2", lambda r: r["turns_left"] <= 2), ("turns left 3-6", lambda r: 3 <= r["turns_left"] <= 6),
    ("turns left 7-9", lambda r: 7 <= r["turns_left"] <= 9), ("turns left 10+", lambda r: r["turns_left"] >= 10),
    ("legal 2-3", lambda r: len(r["moves"]) <= 3), ("legal 4-5", lambda r: 4 <= len(r["moves"]) <= 5), ("legal 6+", lambda r: len(r["moves"]) >= 6),
    ("hif", lambda r: r["set"] == "hif"), ("idolroad", lambda r: r["set"] == "idolroad"), ("nia", lambda r: r["set"] == "nia"),
    ("personal+hajime", lambda r: r["set"] not in ("hif", "idolroad", "nia")),
    ("panel primary", lambda r: r["panel"] == "primary"), ("panel confirm", lambda r: r["panel"] == "confirm"),
    ("arm B games", lambda r: r["arm"] == "B"), ("arm D games", lambda r: r["arm"] == "D"),
    ("pile <= 5", lambda r: r["mode"] != "fan"), ("pile > 5", lambda r: r["mode"] == "fan"),
]
print("judged gain over the tuned emulation, % a decision [95 %] (CPU x in the stratum)")
print(f"{'stratum':18s} {'n':>5s} " + " ".join(f"{p[:34]:>36s}" for p in PICK))
for label, f in STRATA:
    tab = {t["rule"]: t for t in sim.table(rows, names, wa, val, ref="tuned", strata=f, boot=1000)}
    n = sum(1 for r in rows if f(r))
    print(f"{label:18s} {n:5d} " + " ".join(f"{tab[p]['gain']:+7.3f} [{tab[p]['lo']:+.2f},{tab[p]['hi']:+.2f}] ({tab[p]['cpu_x']:.2f})".rjust(36) for p in PICK))
print()
S = len(rows)
for p in PICK:
    d = types[p]
    tot = sum(v[0] for v in d.values()); n = sum(v[1] for v in d.values())
    pp = d.get("play>play", [0, 0])[0]
    print(f"{p:44s} picks changed {n/S:.3f}; judged {tot/S:+.3f} = play>play {pp/S:+.3f} + other kinds {(tot-pp)/S:+.3f}"
          f"  | weighted by the fair judge's ratios (0.65, 0.19): {(0.65*pp + 0.19*(tot-pp))/S:+.3f}")
    print("      " + ", ".join(f"{k} {v[0]/S:+.3f} ({v[1]/S:.3f})" for k, v in sorted(d.items(), key=lambda kv: -abs(kv[1][0]))[:6]))

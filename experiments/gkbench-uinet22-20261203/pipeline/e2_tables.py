"""Tables from the merged E2 file (after the read; no new statistic):

    e2_tables.py MERGED.jsonl.gz ALLOC.json DEALS.csv

ALLOC.json: FanBudget's allocations summed by arm over all games (shares of screen / ordinary / expanded among the
searched decisions, early stops among screens, world-actions a decision, mean neff, CPU seconds) and the arm-order
counts. DEALS.csv: one line a deal (key, collection, family, question, seed, order, the four scores, FanBudget's CPU
of each arm, first_diff), sorted as in MERGED; the per-deal file given to reviewers.
"""
import csv
import gzip
import json
import sys
from collections import defaultdict


def main():
    merged, alloc_out, deals_out = sys.argv[1:4]
    rows = [json.loads(line) for line in gzip.open(merged, "rt") if line.strip()]
    tot = {a: defaultdict(float) for a in ("fan21", "fan22")}
    for r in rows:
        for a in tot:
            for k, v in r["alloc_" + a].items():
                tot[a][k] += v
            tot[a]["cpu"] += r["cpu_" + a]
    out = {}
    for a, t in tot.items():
        dec = t["screen"] + t["ordinary"] + t["expanded"]
        out[a] = dict(decisions=int(dec), forced=int(t["forced"]),
                      screen=round(t["screen"] / dec, 4), ordinary=round(t["ordinary"] / dec, 4),
                      expanded=round(t["expanded"] / dec, 4),
                      early_stop_of_screen=round(t["early_stop"] / t["screen"], 4) if t["screen"] else None,
                      world_actions_per_decision=round(t["world_actions"] / dec, 2),
                      mean_neff=round(t["neff_sum"] / dec, 4), cpu_s=round(t["cpu"], 1))
    out["by_order"] = {o: sum(1 for r in rows if r["order"] == o) for o in ("22-first", "21-first")}
    with open(alloc_out, "w") as fh:
        json.dump(out, fh, indent=1)
    with open(deals_out, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["key", "collection", "family", "question", "seed", "order", "fan21", "fan22", "greedy21", "greedy22",
                    "cpu_fan21", "cpu_fan22", "first_diff"])
        for r in rows:
            w.writerow([r["key"], r["collection"], r["family"], r["question"], r["seed"], r["order"], r["fan21"],
                        r["fan22"], r["greedy21"], r["greedy22"], r["cpu_fan21"], r["cpu_fan22"], r["first_diff"]])
    print(len(rows), "deals")


if __name__ == "__main__":
    main()

"""The verdict of PLAN.md §6, applied mechanically (Astra plan review, P0 5: exhaustive, explicit precedence).

    verdict.py SELECT.json STATS.json LATENCY.json OUT.json

Bars: S1 E2 point >= +1.0 % and lower bound > 0; S2 E2 HIF point >= -1.0 % and every collection's point >= -3.0 %;
S3 FanBudget CPU ratio (2.2 / 2.1) <= 1.05; S4 median latency ratio <= 1.10; S5 E3 lower bound > -3.0 %.
Precedence: (0) validation stop -> do not ship, E2 not run; (1) all five pass -> ship (a recommendation; the swap is
the user's); (2) E2 upper bound < +1.0 % -> do not ship, no useful gain; (3) S1 passes, another bar fails -> do not
ship, name the bars; (4) otherwise (S1 fails, upper bound >= +1.0 %) -> do not ship, inconclusive.
"""
import json
import sys


def decide(select, stats, latency):
    if select.get("decision") != "go":
        return dict(reading=0, verdict="do not ship: no candidate beat 2.1 on validation recall2; E2 not run")
    e2, e3 = stats["E2"], stats["E3"]
    bars = {
        "S1": e2["point"] >= 1.0 and e2["lo"] > 0,
        "S2": e2["collections"]["hif"]["point"] >= -1.0 and all(v["point"] >= -3.0 for v in e2["collections"].values()),
        "S3": stats["S3_cpu_ratio"] <= 1.05,
        "S4": latency["median_ratio"] <= 1.10,
        "S5": e3["lo"] > -3.0,
    }
    failed = [k for k, v in bars.items() if not v]
    if not failed:
        return dict(reading=1, bars=bars, verdict="ship: all five bars pass (recommendation; the swap is the user's)")
    if e2["hi"] < 1.0:
        return dict(reading=2, bars=bars, verdict="do not ship: no useful gain (E2 upper bound below +1.0 % for this "
                    "estimand and these evaluation families)")
    if bars["S1"]:
        return dict(reading=3, bars=bars, verdict=f"do not ship: S1 passes but {', '.join(failed)} failed")
    return dict(reading=4, bars=bars, verdict="do not ship: inconclusive (E2's interval holds both no gain and a "
                "useful gain); a larger confirmation on new deals is the user's call")


def main():
    select, stats, latency = (json.load(open(p)) for p in sys.argv[1:4])
    v = decide(select, stats, latency)
    v["E2"] = {k: stats["E2"][k] for k in ("point", "lo", "hi")}
    v["E3"] = {k: stats["E3"][k] for k in ("point", "lo", "hi")}
    v["S3_cpu_ratio"], v["S4_latency_ratio"] = stats["S3_cpu_ratio"], latency["median_ratio"]
    json.dump(v, open(sys.argv[4], "w"), indent=1)
    print(json.dumps(v, indent=1))


if __name__ == "__main__":
    main()

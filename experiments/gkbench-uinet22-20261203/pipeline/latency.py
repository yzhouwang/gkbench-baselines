"""E4: milliseconds a decision of 2.1 and 2.2 on 2 intra-op threads (Astra plan review, P1 5).

    latency.py EVALR.jsonl.gz OUT.json ONNX21=SHA ONNX22=SHA

Screens: the eval-R decisions with two or more legal moves, 100 a collection, the first by sha256("uinet22:e4:" +
unit key + ":" + decision index); exactly 500 or the run stops. Both models are warmed on 50 other screens, then each
screen is timed in ABBA order (2.1, 2.2, 2.2, 2.1 on even screens; 2.2, 2.1, 2.1, 2.2 on odd ones); a model's time
on a screen is the mean of its two runs. Reported: median and p95 per model and the ratio of medians (2.2 / 2.1).
"""
import hashlib
import json
import statistics
import sys
import time

import common as C


def main():
    path, out = sys.argv[1], sys.argv[2]
    (m21, s21), (m22, s22) = (x.split("=") for x in sys.argv[3:5])
    nets = [C.ProposerNet(m21, s21, threads=2), C.ProposerNet(m22, s22, threads=2)]
    cand = {}
    for row in C.read_jsonl_gz(path):
        for d in row["decisions"]:
            if len(d["obs"]["legal"]) > 1:
                h = hashlib.sha256(f"uinet22:e4:{row['key']}:{d['i']}".encode()).hexdigest()
                cand.setdefault(row["collection"], []).append((h, d["obs"]))
    screens, warm = [], []
    for c in sorted(cand):
        xs = sorted(cand[c], key=lambda t: t[0])
        if len(xs) < 110:
            raise SystemExit(f"{c}: only {len(xs)} screens")
        screens += [o for _, o in xs[:100]]
        warm += [o for _, o in xs[100:110]]
    if len(screens) != 500:
        raise SystemExit("need exactly 500 screens")
    for o in warm:
        for net in nets:
            net.probabilities(o)
    times = [[], []]
    for j, o in enumerate(screens):
        order = (0, 1, 1, 0) if j % 2 == 0 else (1, 0, 0, 1)
        acc = [0.0, 0.0]
        for i in order:
            t = time.perf_counter()
            nets[i].probabilities(o)
            acc[i] += 1000 * (time.perf_counter() - t)
        times[0].append(acc[0] / 2)
        times[1].append(acc[1] / 2)
    res = {}
    for name, ts in (("2.1", times[0]), ("2.2", times[1])):
        s = sorted(ts)
        res[name] = dict(median_ms=round(statistics.median(s), 3), p95_ms=round(s[int(0.95 * len(s)) - 1], 3))
    res["median_ratio"] = round(res["2.2"]["median_ms"] / res["2.1"]["median_ms"], 4)
    res["screens"] = len(screens)
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps(res))


if __name__ == "__main__":
    main()

"""Recompute the reported returns and CPU from paired game receipts."""
from collections import Counter, defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import fmean


HERE = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_panel(folder, questions, slots):
    location = HERE / folder
    total_cpu = Counter()
    outcomes = Counter()
    ratios = defaultdict(lambda: defaultdict(list))
    actions = 0
    hosts = set()
    with (location / "scores.csv").open() as fp:
        records = list(csv.DictReader(fp))
    expected = {(q["id"], q["seeds"][s]): (q, s) for q in questions for s in slots}
    assert len(expected) == len(records)
    seen = set()
    for record in records:
        key = record["id"], int(record["seed"])
        assert key not in seen
        seen.add(key)
        question, slot = expected[key]
        assert record["family"] == question["family"]
        scores = []
        for arm, column in (("fan", "reference_score"), ("draw", "draw_score")):
            path = location / "receipts/wall" / arm / key[0] / f"{slot}.json"
            game = read(path)
            assert game["finished"] and game["replay_verified"] and game["seed"] == key[1]
            assert game["threads"] == 2 and game["scope_sha256"] == digest(HERE / "bench/panel.json")
            assert game["arm"] == arm and int(record[column]) == game["score"]
            assert game["manifest_sha"] == digest(location / f"{arm}-freeze.json")
            total_cpu[arm] += sum(m["metrics"].get("policy_cpu_seconds", 0) for m in game["moves"])
            actions += len(game["moves"])
            hosts.add(game["host"])
            scores.append(game["score"])
        stock, draw = scores
        outcomes["wins" if draw > stock else "losses" if draw < stock else "ties"] += 1
        if min(scores) > 0:
            ratios[question["collection"]][question["family"]].append(math.log(draw / stock))
    assert seen == set(expected) and len(hosts) == 1
    by_set = {s: fmean(fmean(v) for v in fs.values()) for s, fs in ratios.items()}
    score_pct = 100 * math.expm1(fmean(by_set.values()))
    cpu_pct = 100 * (total_cpu["draw"] / total_cpu["fan"] - 1)
    summary = read(location / "summary.json")
    stats = summary["main" if folder == "bench" else "stats"]
    for metric, value in outcomes.items():
        assert stats[metric] == value
    assert abs(stats["pct"] - score_pct) < 1e-8
    assert abs(summary["cpu_change_pct" if folder == "bench" else "actual_cpu_pct"] - cpu_pct) < 1e-7
    for s, value in by_set.items():
        assert abs(100 * math.expm1(value) - stats["by_collection"][s]["pct"]) < 1e-8
    return dict(pairs=len(seen), moves=actions, changes_pct=score_pct, decision_cpu=total_cpu,
                cpu_change_pct=cpu_pct, outcomes=outcomes, score_file_sha256=digest(location/"scores.csv"))


def main():
    qs = read(HERE / "bench/panel.json")["questions"]
    dev = read(HERE / "labels/manifest.json")["questions"]
    assert not ({r["family"] for r in qs} & {r["family"] for r in dev})
    assert not ({s for q in qs for s in q["seeds"]} & {s for q in dev for s in q["seeds"]})
    assert digest(HERE/"model/draw-model.json") == read(HERE/"model/gate.json")["model_sha"]
    assert digest(HERE/"labels/pairs.jsonl") == read(HERE/"model/training.json")["label_sha"]
    result = {"rules": 67, "formal_families": len(qs), "labels_families": len(dev),
              "bench": verify_panel("bench", qs, range(6)), "cpu": verify_panel("cpu", qs, [0]),
              "interleaved_cpu": verify_panel("cpu/interleaved", qs, [0])}
    (HERE / "audit.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()

"""Independently replay both capped arms and recompute realized CPU from each move."""
from collections import Counter
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BENCH = HERE.parents[1] / "bench"
sys.path.insert(0, str(BENCH))
from analyze import summarize


def read(p):
    return json.loads(p.read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    stock = Path(os.environ["GKMS_ROOT"]) / "GakumasCLI/native/build/libgkmscore.dylib"
    os.environ["GKMSCLIGPU_LIB"] = os.environ["UINET_NATIVE_LIB"] = str(stock)
    from gkbench import engine
    from gkbench.referee import Referee
    engine.setup()
    assert engine.provenance()["rules_version"] == 67
    assert Path(engine.native()[0].lib._name).resolve() == stock.resolve()
    panel = BENCH / "panel.json"
    study_root = BENCH.parents[1]
    rows, audits = [], []
    costs = {arm: Counter() for arm in ("fan", "draw")}
    for q in read(panel)["questions"]:
        config = study_root / "gkbench-p3-full-20261201/questions" / f"{q['id']}.json"
        assert sha(config) == q["sha256"]
        seed = q["seeds"][0]
        row = {k: q[k] for k in ("collection", "family", "id", "plan")}
        row["seed"] = seed
        for arm in costs:
            p = HERE / "receipts/wall" / arm / q["id"] / "0.json"
            receipt = read(p)
            assert (receipt["seed"], receipt["arm"], receipt["scope_sha256"], receipt["manifest_sha"]) == (
                seed, arm, sha(panel), sha(HERE / f"{arm}-freeze.json"))
            ref = Referee(read(config), seed)
            tracker = costs[arm]
            game_cpu = 0.0
            for move in receipt["moves"]:
                action = tuple(move["action"])
                assert action in ref.legal()
                ref.step(action)
                info = move["metrics"]
                used = info["policy_cpu_seconds"]
                assert used >= 0
                tracker["peak_move_cpu"] = max(tracker["peak_move_cpu"], used)
                tracker["move_overshoot_s"] += max(0., used - info["cpu_allowance"])
                for flag in ("cutoff", "cpu_guard", "wall_guard", "exhausted_game"):
                    tracker[flag] += bool(info.get(flag))
                game_cpu += used
            assert ref.finished and receipt["finished"] and receipt["score"] == ref.score
            tracker["moves"] += ref.decisions
            tracker["games"] += 1
            tracker["game_overshoot_s"] += max(0., game_cpu - 25.)
            tracker["peak_game_cpu"] = max(tracker["peak_game_cpu"], game_cpu)
            tracker["decision_cpu_s"] += game_cpu
            tracker["lifetime_child_cpu_s"] += receipt["child_process_cpu"]
            row["reference_score" if arm == "fan" else "draw_score"] = ref.score
            row[arm + "_cpu"] = game_cpu
            audits.append(dict(arm=arm, id=q["id"], seed=seed, moves=ref.decisions, score=ref.score, sha=sha(p)))
        a, b = row["draw_score"], row["reference_score"]
        row.update(positive=min(a,b)>0, log_ratio=math.log(a/b) if min(a,b)>0 else None)
        rows.append(row)
    with (HERE / "scores.csv").open("w") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    result = dict(stats=summarize(rows), cost=costs, rules=67, stock_sha=sha(stock),
                  actual_cpu_pct=100*(costs["draw"]["decision_cpu_s"]/costs["fan"]["decision_cpu_s"]-1))
    (HERE / "stock-replay.json").write_text(json.dumps(audits, indent=2) + "\n")
    (HERE / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    print(result["stats"]["pct"], result["stats"]["ci_pct"], result["actual_cpu_pct"])


if __name__ == "__main__":
    main()

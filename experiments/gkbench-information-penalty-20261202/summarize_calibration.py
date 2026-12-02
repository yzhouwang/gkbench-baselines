"""Recompute both calibration panels from replayed scores, with equal weight per family."""
import csv
import json
from collections import defaultdict
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "bench"))
from report import summarize_scores

PLAN_NAMES = {"PLAN1": "Sense", "PLAN2": "Logic", "PLAN3": "Anomaly"}


def read(path):
    return json.loads(path.read_bytes())


def main():
    all_rows = []
    all_families = set()
    all_seeds = set()
    development = set(read(ROOT / "value/drift-design.json")["families"])
    fitting = set(read(ROOT / "value/training.json")["train_families"])
    panels = {}
    for name in ("calibrated", "calibrated-confirm-v2"):
        base = ROOT / name
        questions = {q["id"]: q for q in read(base / "panel.json")["questions"]}
        families = {q["family"] for q in questions.values()}
        assert len(families) == len(questions) and families.isdisjoint(all_families)
        assert families.isdisjoint(development | fitting)
        all_families.update(families)
        verified = {(r["arm"], r["id"], r["seed"]): r for r in read(base / "stock-replay.json")["verified"]}
        complete = []
        by_type = defaultdict(list)
        with (base / "scores.csv").open() as source:
            for row in csv.DictReader(source):
                q = questions[row["question"]]
                slot, seed = int(row["slot"]), int(row["seed"])
                assert q["seeds"][slot] == seed and seed not in all_seeds
                all_seeds.add(seed)
                if not row.get("priced_score") or not row.get("fan_score"):
                    continue
                left, right = (verified[arm, q["id"], seed] for arm in ("priced", "fan"))
                assert (left["score"], right["score"]) == (int(row["priced_score"]), int(row["fan_score"]))
                cell = (q, slot, left, right)
                complete.append(cell)
                by_type[PLAN_NAMES[q["plan"]]].append(cell)
        official = read(base / "summary.json")
        stats = summarize_scores(complete)
        assert abs(stats["pct"] - official["contrasts"]["pct"]) < 1e-9
        panels[name] = {"overall": stats, "by_idol_type": {
            plan: summarize_scores(rows) for plan, rows in by_type.items()}}
        all_rows.extend(complete)
    panels["descriptive_union"] = summarize_scores(all_rows)
    panels["scope"] = ("The second panel was initiated after reviewing the first. Report both separately. "
                       "The union weights every family equally and does not define a new confirmatory test. "
                       "Idol-type subsets are descriptive; their collection mixes differ.")
    (ROOT / "calibration-summary.json").write_text(json.dumps(panels, indent=2) + "\n")


if __name__ == "__main__":
    main()

"""Audit every unit file against split/split.json (PLAN.md §3): run before any label or game.

Checks: each file's split hash is the current split's; every unit's family is in its split's list and its question
in that family; train, val and eval families are disjoint and none is an analysis-panel or HIF-core family; unit keys
and (question, seed) pairs are unique across all files (eval-R and E2 share families, never deals).
"""
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def main():
    sb = (REPO / "split/split.json").read_bytes()
    split, ssha = json.loads(sb), hashlib.sha256(sb).hexdigest()
    fam_of = {}
    for c, b in split["collections"].items():
        banned = set(b["analysis_panel"]) | set(b["hif_core"])
        seen = {}
        for name in ("train", "val", "eval"):
            for f in b[name]:
                if f["family"] in banned:
                    raise SystemExit(f"{c} {name} family {f['family']} is analysis/core")
                if f["family"] in seen:
                    raise SystemExit(f"{c} family {f['family']} in {seen[f['family']]} and {name}")
                seen[f["family"]] = name
                fam_of[(c, f["family"])] = (name, set(f["questions"]))
    keys, pairs, n = set(), set(), 0
    for p in sorted((REPO / "units").glob("*.json")):
        u = json.loads(p.read_bytes())
        if u["domain"] == "pilot":                       # the cost pilot (pilot2 re-runs pilot-train units): unused
            print(f"{p.name}: pilot, not used for training or evaluation; skipped")
            continue
        if u["split_sha"] != ssha:
            raise SystemExit(f"{p.name}: made from another split")
        for x in u["units"]:
            name, qs = fam_of[(x["collection"], x["family"])]
            if name != x["split"] or x["question"] not in qs:
                raise SystemExit(f"{p.name}: {x['key']} outside its split/family")
            if x["key"] in keys or (x["question"], x["seed"]) in pairs:
                raise SystemExit(f"{p.name}: duplicate {x['key']}")
            keys.add(x["key"])
            pairs.add((x["question"], x["seed"]))
            n += 1
        print(f"{p.name}: {len(u['units'])} units, split {u['split']}, domain {u['domain']}")
    print(f"audit passed: {n} units, all keys and (question, seed) pairs unique; split {ssha[:12]}")


if __name__ == "__main__":
    sys.exit(main())

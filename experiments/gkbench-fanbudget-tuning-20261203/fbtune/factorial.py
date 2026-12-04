"""The factorial of PLAN.md §5.6, with the composition rules and the next-group rule of amendment 1 (review P0-2).

    factorial.py validate OUT.json         every cell any S3 outcome could ask for: valid or why not
    factorial.py choose S3_TABLE.json OUT.json [--max-levels N]
                                           (amendment A15: S1's after-s1 table, --max-levels 2: one new cell)
                                           the levels and cells from S3's table (race.py table output on all 5,120)

Choice (amendment 1): groups with an S3 level of point > 0 are ranked by their best level's unrounded log point (ties:
lower T CPU ratio, then name). Walking that ranking, a group's levels are tried best first; a level joins if every
cell it forms with the levels already chosen is valid (settings.compose); a group with no such level is skipped and
the next group is taken. At most three levels. Cells: every subset of two or more chosen levels (at most 4 new).
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fbtune.settings import SCREEN, Invalid, compose      # noqa: E402


def cells_of(levels):
    out = []
    for k in range(2, len(levels) + 1):
        for sub in itertools.combinations(sorted(levels), k):
            out.append(sub)
    return out


def valid(sub):
    try:
        compose(sub)
        return True, None
    except Invalid as e:
        return False, str(e)


def validate():
    levels = [n for n, (g, _p) in SCREEN.items() if g != "control"]
    res = {"pairs": {}, "triples": {}}
    for k, name in ((2, "pairs"), (3, "triples")):
        for sub in itertools.combinations(sorted(levels), k):
            if len({SCREEN[n][0] for n in sub}) < k:
                continue
            ok, why = valid(sub)
            res[name]["+".join(sub)] = "valid" if ok else why
    summary = {name: dict(total=len(d), invalid=sum(1 for v in d.values() if v != "valid"))
               for name, d in res.items()}
    return dict(levels=len(levels), groups=sorted({SCREEN[n][0] for n in levels}), summary=summary,
                invalid_pairs={k: v for k, v in res["pairs"].items() if v != "valid"}, cells=res)


def choose(table, cpu_ratio=None, max_levels=3):
    cpu_ratio = cpu_ratio or {}
    by_group: dict = {}
    for name, v in table.items():
        if name not in SCREEN or "point_log" not in v or v["point_log"] <= 0:
            continue
        by_group.setdefault(SCREEN[name][0], []).append(name)
    key = lambda n: (-table[n]["point_log"], cpu_ratio.get(n, 9e9), n)     # noqa: E731
    for g in by_group:
        by_group[g].sort(key=key)
    ranked = sorted(by_group, key=lambda g: key(by_group[g][0]))
    chosen, skipped = [], []
    for g in ranked:
        if len(chosen) == max_levels:
            break
        for lv in by_group[g]:
            trial = chosen + [lv]
            if all(valid(c)[0] for c in cells_of(trial) if lv in c):
                chosen.append(lv)
                break
        else:
            skipped.append(g)
    cells = {compose(c)[0]: compose(c)[1] for c in cells_of(chosen)}
    return dict(ranked_groups=ranked, levels=chosen, skipped_groups=skipped, new_cells=cells)


def main():
    if sys.argv[1] == "validate":
        doc = validate()
        Path(sys.argv[2]).write_text(json.dumps(doc, indent=1) + "\n")
        print(json.dumps(dict(levels=doc["levels"], groups=doc["groups"], summary=doc["summary"]), indent=1))
        for k, v in doc["invalid_pairs"].items():
            print(f"  invalid pair {k}: {v}")
        bad3 = [k for k, v in doc["cells"]["triples"].items() if v != "valid"]
        print(f"  invalid triples: {len(bad3)} (every one contains an invalid pair: "
              f"{all(any('+'.join(p) in doc['invalid_pairs'] for p in itertools.combinations(t.split('+'), 2)) for t in bad3)})")
    elif sys.argv[1] == "choose":
        doc = json.loads(Path(sys.argv[2]).read_text())
        t = doc["table"] if "table" in doc else doc
        cpu = {n: v.get("t_cpu_ratio") for n, v in t.items() if v.get("t_cpu_ratio") is not None}
        ml = int(sys.argv[sys.argv.index("--max-levels") + 1]) if "--max-levels" in sys.argv else 3
        out = choose(t, cpu, ml)
        out["max_levels"] = ml
        Path(sys.argv[3]).write_text(json.dumps(out, indent=1) + "\n")
        print(json.dumps(out, indent=1))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    sys.exit(main())

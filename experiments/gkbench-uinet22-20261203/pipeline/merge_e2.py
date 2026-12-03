"""Merge the two machines' E2/E3 runs into one file for eval/stats.py (prints counts only, never a score).

    merge_e2.py UNITS.json RR_MAX OUT.jsonl.gz OUT.json RUN1.jsonl.gz RUN2.jsonl.gz ...

- Every run's OUT.manifest.json must match the first run's on every setting (units, rr_max, model and 2.1 hashes, the
  frozen FanBudget, code hashes); a mismatch stops the merge.
- Rows are taken in run order; a deal played by two runs keeps the first run's row (the workstation is given first).
- A deal listed in a run's OUT.failed (the engine refused a step) may be absent; a refused deal with a row anyway, or
  a deal with neither a row nor a refusal, stops the merge.
- OUT.json: rows a run, duplicates, refused deals (by collection), deals a collection, the input and output sha256.
"""
import gzip
import json
import sys
from collections import Counter
from pathlib import Path

import common as C


def main():
    units_path, rr_max, out, report = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
    runs = sys.argv[5:]
    want = {u["key"]: u for u in json.loads(Path(units_path).read_bytes())["units"] if u["rr"] < rr_max}
    manifests = [json.loads(Path(r + ".manifest.json").read_bytes()) for r in runs]
    base = {k: v for k, v in manifests[0].items() if k != "code_history"}
    for r, m in zip(runs[1:], manifests[1:]):
        other = {k: v for k, v in m.items() if k != "code_history"}
        if other != base:
            diff = {k: (base.get(k), other.get(k)) for k in set(base) | set(other) if base.get(k) != other.get(k)}
            raise SystemExit(f"manifest of {r} differs from {runs[0]}: {diff}")
    if base["rr_max"] != rr_max:
        raise SystemExit(f"rr_max {rr_max} differs from the runs' {base['rr_max']}")
    rows, seen, dup, per_run = [], set(), 0, {}
    for r in runs:
        n = 0
        for row in C.read_jsonl_gz(r):
            n += 1
            if row["key"] in seen:
                dup += 1
                continue
            seen.add(row["key"])
            rows.append(row)
        per_run[r] = n
    failed = {}
    for r in runs:
        f = Path(r + ".failed")
        if f.exists():
            for line in f.read_text().splitlines():
                x = json.loads(line)
                failed[x["key"]] = x["error"].strip().splitlines()[-1]
    extra = sorted(seen - set(want))
    both = sorted(set(failed) & seen)
    missing = sorted(set(want) - seen - set(failed))
    if extra or both or missing:
        raise SystemExit(f"rows outside the units: {extra[:5]} ({len(extra)}); refused with a row: {both[:5]} "
                         f"({len(both)}); missing: {missing[:5]} ({len(missing)})")
    rows.sort(key=lambda x: x["key"])
    with gzip.open(out, "wt") as fh:
        for row in rows:
            fh.write(json.dumps(row, sort_keys=True) + "\n")
    res = dict(units=Path(units_path).name, rr_max=rr_max, deals=len(want), rows=len(rows), duplicates=dup,
               rows_by_run=per_run, rows_by_collection=dict(sorted(Counter(r["collection"] for r in rows).items())),
               refused={k: dict(collection=want[k]["collection"], family=want[k]["family"], error=e)
                        for k, e in sorted(failed.items())},
               manifest=base, code_history={r: m.get("code_history", []) for r, m in zip(runs, manifests)},
               inputs={r: C.sha(r) for r in runs}, output=C.sha(out))
    Path(report).write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(dict(deals=res["deals"], rows=res["rows"], duplicates=dup, refused=len(failed),
                          rows_by_collection=res["rows_by_collection"])))


if __name__ == "__main__":
    main()

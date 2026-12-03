"""Split gen_r's combined output by unit split: OUTDIR/labels-{train,val,eval}.jsonl.gz, with counts and sha256.

    split_labels.py LABELS.jsonl.gz[,LABELS2.jsonl.gz,...] OUTDIR [--units UNITS.json,...] [--failed F.failed,...]
With several inputs (the two machines' runs) a unit played by both keeps the first file's row. With --units, every
unit of those files must be present exactly once, or the split stops and lists the missing keys. --failed names the
runs' OUT.failed files: a unit listed there (the engine refused a step, see common.guarded) may be absent; it is
listed in labels-split.json with the last line of its error, and a failed unit that has a row anyway is an error.
"""
import gzip
import hashlib
import json
import sys
from pathlib import Path

import common as C


def main():
    rows, seen, dup = [], set(), 0
    for path in sys.argv[1].split(","):
        for r in C.read_jsonl_gz(path):
            if r["key"] in seen:
                dup += 1
                continue
            seen.add(r["key"])
            rows.append(r)
    out = Path(sys.argv[2])
    failed = {}
    if "--failed" in sys.argv:
        for f in sys.argv[sys.argv.index("--failed") + 1].split(","):
            if Path(f).exists():
                for line in Path(f).read_text().splitlines():
                    x = json.loads(line)
                    failed[x["key"]] = x["error"].strip().splitlines()[-1]
        both = sorted(set(failed) & seen)
        if both:
            raise SystemExit(f"failed units with a row: {both}")
    if "--units" in sys.argv:
        want = {u["key"] for f in sys.argv[sys.argv.index("--units") + 1].split(",")
                for u in json.loads(Path(f).read_bytes())["units"]}
        missing = sorted(want - seen - set(failed))
        if missing:
            raise SystemExit(f"{len(missing)} units missing, e.g. {missing[:5]}")
        rows = [r for r in rows if r["key"] in want]
    out.mkdir(parents=True, exist_ok=True)
    res = {}
    for split in ("val", "eval", "train"):
        sel = [r for r in rows if r["split"] == split]
        p = out / f"labels-{split}.jsonl.gz"
        with gzip.open(p, "wt") as fh:
            for r in sel:
                fh.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
        per = {}
        for r in sel:
            per.setdefault(r["collection"], [0, 0])
            per[r["collection"]][0] += 1
            per[r["collection"]][1] += len(r["decisions"])
        res[split] = dict(file=p.name, sha256=hashlib.sha256(p.read_bytes()).hexdigest(), units=len(sel),
                          decisions=sum(len(r["decisions"]) for r in sel), per_collection_units_decisions=per)
    res["inputs"] = {p: C.sha(p) for p in sys.argv[1].split(",")}
    res["duplicates_dropped"] = dup
    res["failed_units"] = failed
    (out / "labels-split.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({k: (res[k]["units"], res[k]["decisions"]) for k in ("val", "eval", "train")}), "duplicates", dup, "failed", len(failed))


if __name__ == "__main__":
    main()

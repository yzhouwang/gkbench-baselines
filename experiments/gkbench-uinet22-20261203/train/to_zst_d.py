"""Convert gen_d.py's rows to the trainer's label format with FanBudget-copy targets (PILOT.md §2).

    to_zst_d.py OUT.jsonl.zst --split NAME IN.jsonl.gz [IN2.jsonl.gz ...]

Keeps the units of split NAME; a unit in several inputs keeps the first input's row (the machines' runs are merged by
key, as pipeline/split_labels.py); a torn last row ends that input. Each decision gets q = [e^10] for FanBudget's move
and [e^9] for every other legal move, so the trainer's A is 0 / -1 and, with tau 0.01, its policy target is one-hot on
FanBudget's move; train with --value-target final. idx is renumbered in output order (unique). Writes
OUT.manifest.json: inputs' sha256, episodes, decisions, per-collection counts, keys.
"""
import gzip
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

import zstandard as zstd

HI, LO = math.exp(10), math.exp(9)


def rows(path):
    with gzip.open(path, "rt") as g:
        while True:
            try:
                line = g.readline()
            except (EOFError, OSError):
                return
            if not line:
                return
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                return


def main():
    out = Path(sys.argv[1])
    if sys.argv[2] != "--split":
        raise SystemExit("--split NAME is required")
    split, inputs = sys.argv[3], sys.argv[4:]
    cctx = zstd.ZstdCompressor(level=6)
    seen, keys, ins = set(), [], []
    n_dec = 0
    per = Counter()
    with out.open("wb") as f:
        for path in inputs:
            ins.append(dict(path=Path(path).name, sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest()))
            for ep in rows(path):
                if ep.get("split") != split or ep["key"] in seen:
                    continue
                seen.add(ep["key"])
                ep.pop("moves", None)
                ep["idx"] = len(keys)
                for d in ep["decisions"]:
                    n = len(d["obs"]["legal"])
                    d["q"] = [[HI] if i == d["a"] else [LO] for i in range(n)]
                    d.pop("p21", None)
                f.write(cctx.compress((json.dumps(ep, ensure_ascii=False, separators=(",", ":")) + "\n").encode()))
                keys.append(ep["key"])
                n_dec += len(ep["decisions"])
                per[ep["collection"]] += len(ep["decisions"])
    Path(str(out) + ".manifest.json").write_text(json.dumps(dict(
        split=split, inputs=ins, episodes=len(keys), decisions=n_dec, per_collection=dict(sorted(per.items())),
        keys=keys)) + "\n")
    print(out, "episodes", len(keys), "decisions", n_dec, dict(sorted(per.items())))


if __name__ == "__main__":
    main()

"""The claims of a gen_r / play_eval run for its peer (no engine needed): "D<TAB>key" for every row in OUT, and
"S<TAB>key<TAB>epoch" for a unit started (OUT.started, latest start) but not yet in OUT. A start line without a time
(an older format) gets epoch 0, so it has already expired. A unit in OUT.failed (the engine refused a step; the
refusal is deterministic) is also sent as "D": the peer does not play it again, and the split lists it from the failed
files (2026-12-03 11:45: otherwise the peer waited for the claim to expire, up to 45 minutes, before refusing it too).

    done_keys.py OUT.jsonl.gz
"""
import gzip
import json
import sys
from pathlib import Path

out = sys.argv[1]
keys = set()
try:
    with gzip.open(out, "rt") as fh:
        for line in fh:
            try:
                keys.add(json.loads(line)["key"])
            except (json.JSONDecodeError, KeyError):
                break
except (EOFError, OSError):
    pass
started = {}
p = Path(out + ".started")
if p.exists():
    for line in p.read_text().splitlines():
        parts = line.strip().split("\t")
        if parts and parts[0]:
            started[parts[0]] = max(started.get(parts[0], 0), int(parts[1]) if len(parts) > 1 else 0)
f = Path(out + ".failed")
if f.exists():
    for line in f.read_text().splitlines():
        try:
            keys.add(json.loads(line)["key"])
        except (json.JSONDecodeError, KeyError):
            pass
lines = [f"D\t{k}" for k in sorted(keys)] + [f"S\t{k}\t{t}" for k, t in sorted(started.items()) if k not in keys]
print("\n".join(lines))

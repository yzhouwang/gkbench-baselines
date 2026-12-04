"""cache_extract.py: the Mac's decision cache as one compact file. For every stored call of the fan search: world
count, candidate count, CPU, the search's own counters and the per-world score vectors. Read-only on the cache."""
import json
import pickle
import sqlite3
import sys
import zlib
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
db = sqlite3.connect(f"file:{REPO}/out/cache/mac-v2.sqlite?mode=ro", uri=True)
out = []
n = 0
for k, payload, cpu, host, at in db.execute("SELECT k, payload, cpu, host, at FROM calls"):
    n += 1
    try:
        p = json.loads(payload)
    except Exception:
        p = json.loads(zlib.decompress(payload))
    vec = p["vectors"]
    x = np.array([v for _a, v in vec], dtype=np.int64)
    out.append(dict(k=k[:8], cpu=cpu, host=host, at=at, moves=[tuple(a) for a, _v in vec], x=x.astype(np.int32),
                    stats=p.get("stats", {})))
    if n == 1:
        print("first payload keys:", list(p), "stats:", p.get("stats"), file=sys.stderr)
pickle.dump(out, open(REPO / "out/frontier/cache.pkl", "wb"), protocol=4)
print(len(out), "calls")

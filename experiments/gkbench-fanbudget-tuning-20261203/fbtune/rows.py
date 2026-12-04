"""Loading a stage's rows for any race or verdict (plan review P0-1, amendment 1).

    load(paths, settings, units_file, rr_min, rr_max, collection=None) -> {(setting, unit): row}
    (collection: only that collection's deals are expected; a secondary arm of the confirmation plays only those)

Every (setting, unit) of the expected set must be present, or it refuses (listing the missing count per setting).
Duplicates (the two machines both finishing a unit near a stage's end, a resumed run) must agree in score, moves and
the deal's metadata, or it refuses. Every row's deal metadata must equal the units file's. A file may end in one
truncated line (a run still writing); a bad line anywhere else refuses. Rows outside the expected set are ignored.
"""
from __future__ import annotations

import gzip
import json
from collections import Counter
from pathlib import Path

META = ("question", "collection", "family", "seed", "rr")


def read_members(path):
    """The text of PATH's complete gzip members (one per write_jsonl_gz call). A torn last member (a writer killed
    mid-write, as at the hard stop) is dropped; a torn member before the end raises (results review P1)."""
    import zlib
    data, out = Path(path).read_bytes(), []
    while data:
        d = zlib.decompressobj(16 + zlib.MAX_WBITS)
        try:
            chunk = d.decompress(data)
        except zlib.error:
            raise SystemExit(f"{path}: corrupt gzip member")
        if not d.eof:                   # the member ends before its trailer: only allowed as the file's last bytes
            break
        out.append(chunk)
        data = d.unused_data
    return b"".join(out).decode()


def read_strict(path):
    rows = []
    lines = read_members(path).split("\n")
    while lines and not lines[-1].strip():
        lines.pop()
    for i, line in enumerate(lines):
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            if i == len(lines) - 1:
                break
            raise SystemExit(f"{path}: bad line {i + 1} of {len(lines)}")
    return rows


def units_by_key(units_file):
    return {u["key"]: u for u in json.loads(Path(units_file).read_bytes())["units"]}


def load(paths, settings, units_file, rr_min, rr_max, collection=None):
    units = units_by_key(units_file)
    want = {u for u, d in units.items() if rr_min <= d["rr"] < rr_max and collection in (None, d["collection"])}
    expected = {(s, u) for s in settings for u in want}
    got: dict = {}
    for p in paths:
        for r in read_strict(p):
            k = (r["setting"], r["unit"])
            if k not in expected:
                continue
            u = units[r["unit"]]
            if any(r[m] != u[m] for m in META):
                raise SystemExit(f"row {k} disagrees with the units file on the deal's metadata")
            if k in got:
                a = got[k]
                if (a["score"], a["moves"]) != (r["score"], r["moves"]):
                    raise SystemExit(f"conflicting duplicate rows for {k}")
                continue
            got[k] = r
    missing = expected - set(got)
    if missing:
        per = Counter(s for s, _u in missing)
        raise SystemExit(f"incomplete: {len(missing)} of {len(expected)} (setting, unit) rows missing: {dict(per)}")
    return got

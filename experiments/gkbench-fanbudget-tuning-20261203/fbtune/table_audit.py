"""Table-level audit of history dependence (amendment 1, A3 follow-up of 2026-12-03 23:10).

The feature audit found live cards whose coarse feature differs from their plain master row's (an effect added in
battle), and the process-wide feature cache persists across games. A feature reaches the search only through a prior
table entry whose card the prior knows by no id-level key. This audit tests the tables themselves: every real table
build (NativeSearch.prior_table, below the UINet runtime's memo) is followed by a second build of the same round on a
clone of the session with an empty feature cache (history-free: this round's live cards, then plain rows). The two
are compared entry by entry (card weights, end weights, drink weights). The returned table is always the first; the
process's feature cache and master marker are restored; the clone keeps the live session untouched.

With FBTUNE_TABLE_AUDIT=<dir> set, play.py's workers install it before any search exists and write <dir>/<pid>.json
after every game. `table_audit.py summary DIR` adds them up.
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

_A = dict(builds=0, compared=0, differing_builds=0, differing_entries=0, examples=[])


def _entries(table):
    t, arr = table
    if not t.has_prior:
        return None
    vals = list(arr) + [t.end_w[p] for p in range(4)]
    for k in range(t.n_drink_keys):
        vals += [t.drink_w[k][p] for p in range(4)] + [t.drink_wt[k][x] for x in range(16)]
    return vals


def install(out_dir: str):
    from <engine package>.native.native_search import NativeSearch
    from <engine package>.scenario import policy_search as PS
    if getattr(NativeSearch.prior_table, "_fbtune_audit", False):
        return
    orig = NativeSearch.prior_table

    def wrapped(self, session, prior, nat=None):
        table = orig(self, session, prior, nat)
        _A["builds"] += 1
        if prior is None:
            return table
        saved, marker = PS._FEATURE_CACHE, getattr(self, "_feature_master", None)
        try:
            PS._FEATURE_CACHE = {}
            fresh = orig(self, session.clone(), prior, nat)
        finally:
            PS._FEATURE_CACHE = saved
            self._feature_master = marker
        a, b = _entries(table), _entries(fresh)
        _A["compared"] += 1
        diff = [i for i, (x, y) in enumerate(zip(a, b)) if not (x == y or (math.isnan(x) and math.isnan(y)))]
        if diff or len(a) != len(b):
            _A["differing_builds"] += 1
            _A["differing_entries"] += len(diff)
            if len(_A["examples"]) < 20:
                _A["examples"].append(dict(n_entries=len(a), first=[(i, a[i], b[i]) for i in diff[:5]]))
        return table

    wrapped._fbtune_audit = True
    NativeSearch.prior_table = wrapped
    _A["dir"] = out_dir


def dump():
    if "dir" in _A:
        Path(_A["dir"], f"{os.getpid()}.json").write_text(json.dumps({k: v for k, v in _A.items() if k != "dir"}) + "\n")


def summary(directory):
    tot = dict(workers=0, builds=0, compared=0, differing_builds=0, differing_entries=0, examples=[])
    for p in sorted(Path(directory).glob("*.json")):
        d = json.loads(p.read_text())
        tot["workers"] += 1
        for k in ("builds", "compared", "differing_builds", "differing_entries"):
            tot[k] += d[k]
        tot["examples"] += d["examples"][: max(0, 20 - len(tot["examples"]))]
    return tot


if __name__ == "__main__":
    print(json.dumps(summary(sys.argv[2]), indent=1))

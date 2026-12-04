"""Prior-table probe (plan review P2, P0-3): the table each prior scale gives at real decisions, and that each call
owns its table.

    prior_probe.py [N_DECISIONS]

For the first non-forced decisions of E2's first unit of each collection, builds the round's table through
search.round_search_p at scales 0, 0.5, 1 and 2 (1 is the frozen _round_search itself) and reports, per scale:
has_prior, a few card weights (the first rows, phase 0..3), the end weights and the first drink key's weights. Checks:
scale s = s x scale 1 entry by entry (NaN stays NaN); scale 0 has has_prior 0; a scaled table is a separate array; the
scale-1 table (memoised by the UINet runtime's search and shared by every caller of the process) has the same entries
after the scaled builds as before.
Prints the numbers only; exit 1 on a failed check.
"""
from __future__ import annotations

import ctypes
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fbtune import common as C       # noqa: E402


def entries(table, n_rows):
    t, arr = table
    if not t.has_prior:
        return dict(has_prior=0)
    card = [t.card_w[i] for i in range(min(4 * n_rows, 4 * 6))]
    return dict(has_prior=1, card=card, end=[t.end_w[p] for p in range(4)],
                drink=[t.drink_w[0][p] for p in range(4)] if t.n_drink_keys else [],
                drink_t=[t.drink_wt[0][x] for x in range(16)] if t.n_drink_keys else [],
                addr=ctypes.addressof(arr) if arr is not None else None)


def same(a, b, s):
    for x, y in zip(a, b):
        if math.isnan(x) and math.isnan(y):
            continue
        if not math.isclose(x, s * y, rel_tol=1e-12, abs_tol=1e-12):
            return False
    return True


def main():
    n_dec = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    C.setup_engine()
    from fbtune import policy as P
    P.setup_paths(C.WORKSPACE)
    from fbtune.search import round_search_p
    from shortlist_p3 import canonical_world, decision_seed
    from uinet import engine
    from uinet.teacher import search
    units = json.loads((C.REPO / "units/e2.json").read_bytes())["units"]
    firsts = {}
    for u in units:
        firsts.setdefault(u["collection"], u)
    bad, report = [], []
    native, prior = search(), engine.prior()
    for coll, u in sorted(firsts.items()):
        r = C.referee(u["question"], u["seed"])
        done = 0
        while not r.finished and done < n_dec:
            legal = r.legal()
            if len(legal) > 1:
                ctx = C.fan_ctx(r, u["question"], u["seed"])
                base = canonical_world(ctx.worlds(1)[0], decision_seed(ctx.obs))
                first = round_search_p(native, base, prior, 1.0).prior_table()
                ref = {k: (list(v) if isinstance(v, list) else v) for k, v in entries(first, 6).items()}
                tabs = {s: round_search_p(native, base, prior, s).prior_table() for s in (0.0, 0.5, 2.0)}
                again = round_search_p(native, base, prior, 1.0).prior_table()
                tabs[1.0] = again
                row = dict(collection=coll, decision=r.decisions, n_drink_keys=again[0].n_drink_keys,
                           scales={str(s): {k: v for k, v in entries(t, 6).items() if k != "addr"}
                                   for s, t in sorted(tabs.items())})
                if entries(tabs[0.0], 6)["has_prior"] != 0:
                    bad.append((coll, r.decisions, "scale 0 has a prior"))
                for s in (0.5, 2.0):
                    e = entries(tabs[s], 6)
                    for k in ("card", "end", "drink", "drink_t"):
                        if not same(e[k], ref[k], s):
                            bad.append((coll, r.decisions, f"scale {s} {k}"))
                    if e["addr"] == ref["addr"]:
                        bad.append((coll, r.decisions, f"scale {s} wrote into the shared table"))
                e2 = entries(again, 6)
                if any(not same(e2[k], ref[k], 1.0) for k in ("card", "end", "drink", "drink_t")):
                    bad.append((coll, r.decisions, "the shared scale-1 table changed after scaled builds"))
                row["scale1_memoised"] = e2["addr"] == ref["addr"]      # the runtime's memo: expected True
                report.append(row)
                done += 1
            r.step(tuple(legal[0]))
    print(json.dumps(report, indent=1, default=lambda x: None if isinstance(x, float) and math.isnan(x) else x))
    print("checks", "FAILED " + json.dumps(bad) if bad else "all passed", f"({len(report)} decisions)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

"""Step 0 checks (PLAN.md §2): rows of a setting against E2's recorded frozen games, and two files against each other.

    parity.py e2 ROWS.jsonl.gz[,MORE] [--setting control]     every game's score and moves equal fan21's
    parity.py pair A[,MORE] B[,MORE] [--logical]              the same (setting, unit) games agree in score and moves
                                                              (--logical: and in every logical work counter)

Prints counts only (and the keys of any mismatch); exit 1 on any mismatch.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fbtune.stats import e2_control, read_rows      # noqa: E402


def main():
    mode = sys.argv[1]
    bad = []
    if mode == "e2":
        setting = sys.argv[sys.argv.index("--setting") + 1] if "--setting" in sys.argv else "control"
        rows = [r for r in read_rows(sys.argv[2].split(",")) if r["setting"] == setting]
        ctl = e2_control()
        seen = {}
        for r in rows:
            if r["unit"] in seen:
                if (seen[r["unit"]]["score"], seen[r["unit"]]["moves"]) != (r["score"], r["moves"]):
                    bad.append(("duplicate differs", r["unit"]))
                continue
            seen[r["unit"]] = r
            c = ctl[r["unit"]]
            if r["score"] != c["score"]:
                bad.append(("score", r["unit"]))
            elif r["moves"] != c["moves"]:
                bad.append(("moves", r["unit"]))
        by = {}
        for r in seen.values():
            by[r["collection"]] = by.get(r["collection"], 0) + 1
        print(f"{setting}: {len(seen)} distinct units ({len(rows)} rows) against fan21; by collection {by}; "
              f"mismatches {len(bad)}")
    elif mode == "pair":
        # score and moves; with --logical also the logical work: allocation counts, world-actions, logical native
        # searches, credit left, and per decision kind, world-actions and neff (a cached call must charge the same)
        logical = "--logical" in sys.argv
        fields = ["score", "moves"] + (["alloc", "world_actions", "native_searches", "bank_end", "dkind", "dwa",
                                        "dneff"] if logical else [])
        a = {r["key"]: r for r in read_rows(sys.argv[2].split(","))}
        b = {r["key"]: r for r in read_rows(sys.argv[3].split(","))}
        shared = sorted(set(a) & set(b))
        for k in shared:
            diff = [f for f in fields if a[k].get(f) != b[k].get(f)]
            if diff:
                bad.append(("differs", k, ",".join(diff)))
        hosts = sorted({r.get("host", "?") for r in a.values()}), sorted({r.get("host", "?") for r in b.values()})
        print(f"shared games {len(shared)} (hosts {hosts[0]} / {hosts[1]}); mismatches {len(bad)}")
    else:
        raise SystemExit(__doc__)
    for x in bad[:20]:
        print("MISMATCH", *x)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

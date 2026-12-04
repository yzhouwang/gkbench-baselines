"""pilot_read.py: the pilot's read (PILOT.md). Written before any pilot game.

    pilot_read.py [RR_BELOW] [--reps N] [--stage pilot-reuse --arms reuse-tuned,reuse-race3-16x2]

Arms race3-16x2 (A) and race3-8x3 (B) from out/pilot-race/*.jsonl.gz against the stored confirmation rows of the
tuned setting and the control (out/confirm/**) on C1, rr below the bound (default: the largest complete prefix of
the pilot's rows). Statistic: fbtune/stats.py (collection-equal point, hierarchical bootstrap). Writes
out/pilot-race/read-<bound>.json. With --stage and --arms (addendum 1, added before any game of those arms) the same
read for another stage's two arms; the stage's files are out/<stage>/*.jsonl.gz, and the first stage's arm A is
added as a reference where its rows cover the prefix."""
import glob
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from fbtune import rows as R            # noqa: E402
from fbtune import stats as S           # noqa: E402

C1 = REPO / "units/confirm.json"
TUNED, CONTROL, A, B = "low-seq-z2+ord-32", "control", "race3-16x2", "race3-8x3"
FULL = 837


def complete_prefix(pilot_files):
    units = R.units_by_key(C1)
    have = defaultdict(set)
    for f in pilot_files:
        for r in R.read_strict(f):
            have[r["setting"]].add(r["unit"])
    bad = [d["rr"] for u, d in units.items() if d["rr"] < FULL and not (u in have[A] and u in have[B])]
    return min(bad) if bad else FULL


def cost(rows, arm):
    g = [r for (s, _u), r in rows.items() if s == arm]
    n = len(g)
    dec = sum(len(r["dwa"]) for r in g)
    return dict(games=n, decisions=dec / n, world_actions=sum(r["world_actions"] for r in g) / n,
                native_searches=sum(r["native_searches"] for r in g) / n, vcpu=sum(r["vcpu"] for r in g) / n)


def mechanism(rows, arm):
    out = Counter()
    blocks = Counter()
    for (s, _u), r in rows.items():
        if s != arm or "dpick" not in r:
            continue
        for k, p, b in zip(r["dkind"], r["dpick"], r["dblk"]):
            path = "screen" if k in "Ss" else "reused" if k == "r" else "race"
            out[(path, min(p, 3) if p >= 0 else -1)] += 1
            if path == "race":
                blocks[b] += 1
    doc = {}
    for path in ("screen", "race", "reused"):
        n = sum(v for (p, _k), v in out.items() if p == path)
        if n:
            doc[path] = dict(decisions=n, pick_share=[round(out[(path, k)] / n, 4) for k in range(4)],
                             outside_menu=round(out[(path, -1)] / n, 4))
    nb = sum(blocks.values())
    if nb:
        doc["race_blocks"] = {str(k): round(v / nb, 4) for k, v in sorted(blocks.items())}
    return doc


def main():
    global A, B
    argv = list(sys.argv[1:])
    opts = {}
    for k in ("--reps", "--stage", "--arms"):
        if k in argv:
            i = argv.index(k)
            opts[k] = argv[i + 1]
            del argv[i:i + 2]
    args = argv
    reps = int(opts.get("--reps", S.REPS))
    stage = opts.get("--stage", "pilot-race")
    if "--arms" in opts:
        A, B = opts["--arms"].split(",")
    pilot_files = sorted(glob.glob(str(REPO / f"out/{stage}/*.jsonl.gz")))
    stored_files = sorted(glob.glob(str(REPO / "out/confirm/**/*.jsonl.gz"), recursive=True))
    bound = int(args[0]) if args else complete_prefix(pilot_files)
    if bound <= 0:
        raise SystemExit("no complete deal yet")
    rows = dict(R.load(stored_files, [CONTROL, TUNED], C1, 0, bound))
    rows.update(R.load(pilot_files, [A, B], C1, 0, bound))
    flat = list(rows.values())
    doc = dict(rr_below=bound, deals=len({u for _s, u in rows}), final=bound == FULL, contrasts={}, cost={}, mechanism={})
    print(f"C1 rr < {bound}: {doc['deals']} deals" + ("" if bound == FULL else "  (interim: the registered read is rr < 837)"))
    for a, b in ((TUNED, A), (TUNED, B), (CONTROL, A), (CONTROL, B), (CONTROL, TUNED), (B, A)):
        pr = S.pairs(flat, a, b)
        out = S.summarise(S.tree(pr), reps=reps)
        out.update(S.wins(pr))
        doc["contrasts"][f"{b} vs {a}"] = out
        per = "  ".join(f"{c} {v['point']:+.2f} [{v['lo']:+.2f}, {v['hi']:+.2f}]" for c, v in out["collections"].items())
        print(f"  {b:18s} vs {a:18s} {out['point']:+.2f} % [{out['lo']:+.2f}, {out['hi']:+.2f}]   wins {out['wins']} losses {out['losses']} ties {out['ties']}\n      {per}")
    for arm in (CONTROL, TUNED, A, B):
        doc["cost"][arm] = cost(rows, arm)
    t = doc["cost"][TUNED]
    print("cost a game (logical counters; vcpu mixes machines for the stored arms, see the timing sample):")
    for arm in (CONTROL, TUNED, A, B):
        c = doc["cost"][arm]
        print(f"  {arm:18s} decisions {c['decisions']:.1f}  world-actions {c['world_actions']:.0f} ({c['world_actions'] / t['world_actions']:.2f} x tuned)  "
              f"searches {c['native_searches']:.0f} ({c['native_searches'] / t['native_searches']:.2f} x)  vcpu {c['vcpu']:.1f} s")
    for arm in (A, B):
        g = [r for (s2, _u), r in rows.items() if s2 == arm]
        nd = sum(len(r["dkind"]) for r in g)
        reused = sum(r["dkind"].count("r") for r in g)
        if reused:
            print(f"  {arm}: decisions taken from the previous search {reused / nd:.3f}")
            doc["mechanism"][arm + " reused"] = reused / nd
    for arm in (A, B):
        doc["mechanism"][arm] = mechanism(rows, arm)
        print(f"  {arm}: {json.dumps(doc['mechanism'][arm])}")
    pa, pb = doc["contrasts"][f"{A} vs {TUNED}"], doc["contrasts"][f"{B} vs {TUNED}"]
    doc["P-A score part"] = bool(pa["point_x"] >= 1.0 and pa["lo_x"] > 0)
    doc["P-B score part"] = "dominates" if pb["lo_x"] > 0 else "holds" if pb["point_x"] >= 0 else "fails"
    print(f"P-A (score part): {doc['P-A score part']};  P-B (score part): {doc['P-B score part']}")
    out_path = REPO / f"out/{stage}/read-{bound}.json"
    out_path.write_text(json.dumps(doc, indent=1) + "\n")


if __name__ == "__main__":
    sys.exit(main())

"""c2_read.py: addendum 8's read (PILOT.md): pilot arms on C2, the HIF core's held-out families, against the stored
confirmation rows of the tuned setting and the control.

    c2_read.py --arms A,B,... [--bound N --stop REASON] [--tag NAME]
    c2_read.py --test --arms ... [--reps N]      a test: labelled so, nothing appended to the reads log

Rows: the arms' from out/pilot-c2/**, the tuned setting's and the control's from out/confirm/** (the confirmation's C2
games, UINet 2.1), on C2 deals (units/confirm-hifcore.json) with rr below 774, the confirmation's complete C2 prefix
(774 deals, 6 or 7 a question). Every named arm must be complete there, or the reader prints each arm's complete
prefix and stops (it never drops an arm). A lower bound is a resource stop (the budget or the deadline): it needs
--stop with the reason, must be the largest prefix every named arm is complete to, and the read is labelled so; a
prefix of 0 is no read. Official reads use 20,000 resamples (the confirmation's); another number only with --test.

Amended after the pre-game review (reviews/addendum8-review-astra.md, before any C2 game): an arm gets its verdict
from its first C2 read only (reads.log); in a later read that names it again, only the pairs with the new arms are
computed for it. Pairs are resampled in the units' sorted order, so a fixed seed gives the same interval whatever the
rows' file order, and duplicate rows must agree in score, moves, world-actions and kernel searches.

Contrasts, as the confirmation's C2 contrasts (fbtune/confirm.py contrast_c2; 20,000 resamples): the deal-equal point
with deals resampled, with questions then deals resampled, and the family-equal point and interval. Each arm against
the tuned setting and against the control; the pairs N3 against A, N4 against B, N5 against A and N3 against S2 when
both arms are named.

Verdict on each arm against the tuned setting (addendum 8 as amended), on the deal-equal point with the
questions-then-deals interval (the one that keeps C2's design): "held" if the interval's lower end is above 0,
"reversed" if its upper end is below 0, "inconclusive" otherwise. Separately, whether the point meets the arm's
registered C1 bar (P-N3 +1.0 %, P-S2 -1.5 %, P-A +1.0 %, P-N4 -1.0 %, P-B 0, P-N5 +4.0 %). N3 is the one confirmatory
arm; the others are exploratory, and every interval is nominal (no correction for the six arms). Unrounded values
decide. Kernel searches and world-actions a game against the tuned setting's on the same deals (exact).

Writes out/frontier/c2-read-<arms>[-tag].json and appends a line to frontier/results/reads.log."""
import glob
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from fbtune import rows as R            # noqa: E402
from fbtune import stats as S           # noqa: E402
from fbtune.confirm import contrast_c2  # noqa: E402

C2 = REPO / "units/confirm-hifcore.json"
OUT_DIR, LOG = REPO / "out/frontier", REPO / "frontier/results/reads.log"
TUNED, CONTROL = "low-seq-z2+ord-32", "control"
A, B, S2 = "race3-16x2", "race3-8x3", "reuse-race3q-8x3"
N3, N4, N5 = "norecon-race3-16x2", "norecon-race3-8x3", "norecon-race3-32x2"
BAR = {N3: ("P-N3", 1.0), S2: ("P-S2", -1.5), A: ("P-A", 1.0), N4: ("P-N4", -1.0), B: ("P-B", 0.0), N5: ("P-N5", 4.0)}
FULL = 774
PAIRS = ((A, N3), (B, N4), (A, N5), (S2, N3))


REPS = 20000


def read_before():
    """Arms that already have a C2 verdict: every arm named in an earlier C2 read of the reads log."""
    out = set()
    if LOG.exists():
        for line in LOG.read_text().splitlines():
            f = line.split()
            if len(f) > 6 and f[2] == "C2" and f[5] == "arms" and f[3] != "test":
                out |= set(f[6].split(","))
    return out


def same_costs(paths, keys):
    """Duplicate rows of a (setting, unit) read must agree in score, moves, world-actions and kernel searches."""
    seen = {}
    for p in paths:
        for r in R.read_strict(p):
            k = (r["setting"], r["unit"])
            if k not in keys:
                continue
            v = (r["score"], r["moves"], r["world_actions"], r["native_searches"])
            if seen.setdefault(k, v) != v:
                raise SystemExit(f"duplicate rows of {k} disagree in score, moves or logical cost")


def prefix(arm, units, paths):
    have = set()
    for f in paths:
        for r in R.read_strict(f):
            if r["setting"] == arm:
                have.add(r["unit"])
    bad = [d["rr"] for u, d in units.items() if d["rr"] < FULL and u not in have]
    return (min(bad) if bad else FULL), len(have)


def cost(rows, arm):
    g = [r for (s, _u), r in rows.items() if s == arm]
    return dict(games=len(g), world_actions=sum(r["world_actions"] for r in g) / len(g),
                native_searches=sum(r["native_searches"] for r in g) / len(g))


def show(name, c):
    d, q, f = c["deal_equal"], c["deal_equal_by_question"], c["family_equal"]
    print(f"  {name:44s} {d['point']:+.2f} %  deals resampled [{d['lo']:+.2f}, {d['hi']:+.2f}]  questions then deals "
          f"[{q['lo']:+.2f}, {q['hi']:+.2f}]  family-equal {f['point']:+.2f} [{f['lo']:+.2f}, {f['hi']:+.2f}]  "
          f"deals {d['deals']}  wins {c['wins']} losses {c['losses']} ties {c['ties']}")


def main():
    argv = list(sys.argv[1:])
    opts = {}
    test = "--test" in argv
    if test:
        argv.remove("--test")
    for k in ("--reps", "--arms", "--tag", "--stop", "--bound"):
        if k in argv:
            i = argv.index(k)
            opts[k] = argv[i + 1]
            del argv[i:i + 2]
    if argv or "--arms" not in opts:
        raise SystemExit(__doc__)
    arms = opts["--arms"].split(",")
    if any(a not in BAR for a in arms) or len(set(arms)) != len(arms):
        raise SystemExit(f"arms must be distinct and among {list(BAR)}")
    reps = int(opts.get("--reps", REPS))
    if reps != REPS and not test:
        raise SystemExit(f"official reads use {REPS} resamples; another number only with --test")
    before = set() if test else read_before()
    new = [a for a in arms if a not in before]
    if not new:
        raise SystemExit(f"every named arm already has its C2 verdict: {sorted(before & set(arms))}")
    for a in arms:
        if a in before:
            print(f"  {a}: already read on C2; here only in the pairs with the new arms")
    bound = int(opts.get("--bound", FULL))
    units = R.units_by_key(C2)
    paths = sorted(glob.glob(str(REPO / "out/pilot-c2/**/*.jsonl.gz"), recursive=True))
    pre = {a: prefix(a, units, paths) for a in arms}
    for a in arms:
        print(f"  {a:18s} rows {pre[a][1]:4d}; complete below rr {pre[a][0]}")
    if bound == FULL:
        if "--stop" in opts:
            raise SystemExit("--stop goes with a bound below 774")
        kind = "complete"
    else:
        if "--stop" not in opts:
            raise SystemExit("the registered bound is 774; a lower one needs --stop REASON")
        if bound != min(p for p, _n in pre.values()):
            raise SystemExit(f"a stopped read is on the largest complete prefix of the named arms: rr < {min(p for p, _n in pre.values())}")
        kind = "stopped"
    if bound <= 0:
        raise SystemExit("no read: no arm has a complete prefix")
    if test:
        kind = "test"
    short = [a for a in arms if pre[a][0] < bound]
    if short:
        raise SystemExit(f"not read: {short} not complete to rr < {bound}")
    stored = sorted(glob.glob(str(REPO / "out/confirm/**/*.jsonl.gz"), recursive=True))
    rows = dict(R.load(stored, [CONTROL, TUNED], C2, 0, bound))
    rows.update(R.load(paths, arms, C2, 0, bound))
    same_costs(stored + paths, set(rows))
    flat = [rows[k] for k in sorted(rows, key=lambda k: (k[1], k[0]))]     # units in sorted order (review P2)
    doc = dict(set="C2", kind=kind, stop_reason=opts.get("--stop"), rr_below=bound,
               deals=len({u for _s, u in rows}), questions=len({r["question"] for r in flat}), arms=arms, reps=reps,
               contrasts={}, cost={}, verdicts={})
    print(f"C2 rr < {bound}: {doc['deals']} deals, {doc['questions']} questions; read: {kind}"
          + (f" ({opts['--stop']})" if kind == "stopped" else ""))
    want = [(TUNED, a) for a in new] + [(CONTROL, a) for a in new] + [(CONTROL, TUNED)]
    want += [p for p in PAIRS if p[0] in arms and p[1] in arms and (p[0] in new or p[1] in new)]
    c = doc["contrasts"]
    for a, b in want:
        c[f"{b} vs {a}"] = contrast_c2(flat, a, b, reps)
        show(f"{b} vs {a}", c[f"{b} vs {a}"])
    t = cost(rows, TUNED)
    print("logical cost a game on these deals (exact, any machine):")
    for arm in [CONTROL, TUNED] + new:
        x = doc["cost"][arm] = cost(rows, arm)
        x.update(world_actions_x=x["world_actions"] / t["world_actions"], searches_x=x["native_searches"] / t["native_searches"])
        print(f"  {arm:18s} world-actions {x['world_actions']:.0f} ({x['world_actions_x']:.3f} x tuned)  "
              f"searches {x['native_searches']:.0f} ({x['searches_x']:.3f} x)")
    for arm in new:
        name, bar = BAR[arm]
        d, q = c[f"{arm} vs {TUNED}"]["deal_equal"], c[f"{arm} vs {TUNED}"]["deal_equal_by_question"]
        held = "held" if q["lo_x"] > 0 else "reversed" if q["hi_x"] < 0 else "inconclusive"
        role = "confirmatory" if arm == N3 else "exploratory"
        doc["verdicts"][arm] = dict(verdict=held, role=role, point_x=d["point_x"], lo_x=q["lo_x"], hi_x=q["hi_x"],
                                    c1_bar=name, c1_bar_point=bar, meets_c1_bar=bool(d["point_x"] >= bar))
        print(f"  {arm} ({role}): {held} on C2 against the tuned setting; its point "
              f"{'meets' if d['point_x'] >= bar else 'misses'} {name}'s C1 bar ({bar:+.1f} %)")
    tag = "-" + "+".join(arms) + (f"-{opts['--tag']}" if "--tag" in opts else "")
    OUT_DIR.mkdir(exist_ok=True)
    out = OUT_DIR / f"c2-read{tag}.json"
    if test:
        out = OUT_DIR / f"c2-test{tag}.json"
        out.write_text(json.dumps(doc, indent=1) + "\n")
        return
    out.write_text(json.dumps(doc, indent=1) + "\n")
    with open(LOG, "a") as fh:
        fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} C2 {kind} rr<{bound} arms {','.join(arms)} reps {reps}"
                 + (f" stop: {opts['--stop']}" if kind == "stopped" else "") + f" -> {out.name}\n")


if __name__ == "__main__":
    sys.exit(main())

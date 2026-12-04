"""shadow_table.py ROWS [MIN_WORLDS]: the shadow run's recorded moves by the proposer's rank (review pass 1, P1-4/5).

One denominator throughout: the tuned setting's decision CPU in timing sample 1 (out/pilot/timing.jsonl.gz: the
same 100 deals on the Mac, one thread, no cache, no probe), decision by decision; the shadow rows' own CPU includes
their probes and is not used. A recorded move counts when it rests on at least MIN_WORLDS worlds (default 16, the
arms' minimum). Its rank:
  equal to the search's pick                      the pick's rank (dpick)
  another of two searched moves                   the other of the proposer's first two
  another of three searched moves (rich path)     "rich, not the pick": rank not recorded
  not among the searched moves                    outside the searched moves (rank three or later; on the rich
                                                  path, four or later)
The selective arm's rule is by rank (reuse unless the recorded move is the proposer's second); the probe's split is
by membership in the searched moves. They differ only on the rich path, counted below.
Probe: where the recorded move differs from the pick, both were tried on 32 new worlds; x = (recorded - pick) / pick.
Means with a standard error from resampling deals; wins, ties and losses of the recorded move."""
import collections
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from fbtune.rows import read_strict     # noqa: E402

T = "low-seq-z2+ord-32"
MINW = int(sys.argv[2]) if len(sys.argv) > 2 else 16
ref = {r["unit"]: r for r in read_strict(REPO / "out/pilot/timing.jsonl.gz") if r["setting"] == T}
rows = read_strict(sys.argv[1])
tot_cpu = dec = 0.0
work_same = work_diff = work_diff_probe = 0
cls = collections.defaultdict(lambda: dict(n=0, cpu=0.0, differ=0, probes=[]))       # probes: (unit, x)
kinds = collections.Counter()
bykind = collections.defaultdict(lambda: dict(n=0, cpu=0.0, agree=0))
games_same_searches = 0
rule_diff = dict(rank_reuses_menu_searches=0, cpu=0.0)
used = 0
for r in rows:
    s = ref.get(r["unit"])
    if s is None or (s["score"], s["moves"], s["dkind"]) != (r["score"], r["moves"], r["dkind"]):
        raise SystemExit(f"{r['unit']}: no timing row with the same game")
    used += 1
    games_same_searches += int(r["native_searches"] == s["native_searches"] and r["world_actions"] == s["world_actions"])
    for i, (k, p, pin, n, kind, px, pick) in enumerate(zip(r["dkind"], r["dplan"], r["dpin"], r["dpn"], r["dpk"],
                                                           r["dpx"], r["dpick"])):
        v = s["dcpu"][i]
        dec += 1
        tot_cpu += v
        if r["dwa"][i] == s["dwa"][i]:
            work_same += 1
        else:
            work_diff += 1
            work_diff_probe += int(px is not None)
        if p < 0 or n < MINW:
            continue
        kinds[kind] += 1
        kd = bykind[kind]
        kd["n"] += 1
        kd["cpu"] += v
        kd["agree"] += p
        if p == 1:
            c = {0: "first", 1: "second", 2: "third"}.get(pick, "outside")
        elif pin == 1:
            c = "rich, not the pick" if k == "e" else ("first", "second")[1 - pick] if pick in (0, 1) else "?"
        else:
            c = "outside"
        if k == "e" and c in ("third", "rich, not the pick"):
            rule_diff["rank_reuses_menu_searches"] += 1
            rule_diff["cpu"] += v
        for key in (c, "all"):
            d = cls[key]
            d["n"] += 1
            d["cpu"] += v
            d["differ"] += int(p == 0)
            if p == 0 and px is not None:
                d["probes"].append((r["unit"], px))
rng = np.random.default_rng(20261204)


def clustered(pr):
    """Mean of the probes and its standard error from resampling deals (4,000 resamples)."""
    by = collections.defaultdict(list)
    for u, x in pr:
        by[u].append(x)
    sums = np.asarray([sum(v) for v in by.values()])
    cnts = np.asarray([len(v) for v in by.values()])
    idx = rng.integers(len(sums), size=(4000, len(sums)))
    b = sums[idx].sum(1) / cnts[idx].sum(1)
    xs = np.asarray([x for _u, x in pr])
    return xs.mean(), b.std(), len(by), int((xs > 0).sum()), int((xs == 0).sum()), int((xs < 0).sum())


print(f"games {used}; decisions with a choice {int(dec)}; the tuned setting's decision CPU {tot_cpu:.0f} s (timing sample 1)")
print(f"world-actions of a decision equal to the timing row's in {work_same} of {int(dec)}; the {work_diff} that differ all carry a probe: {work_diff == work_diff_probe}")
print(f"kernel searches and world-actions of the game equal to the timing row's in {games_same_searches} of {used} games "
      f"(the probes' searches are counted apart)")
n_all = cls["all"]["n"]
print(f"recorded on at least {MINW} worlds: {n_all} ({n_all / dec:.3f} of decisions, {cls['all']['cpu'] / tot_cpu:.3f} of the tuned setting's CPU); "
      f"settled by: " + ", ".join(f"{dict(c='compared', u='unanimous', a='agreed', m='majority').get(k, k)} {v} ({v / n_all:.2f})" for k, v in kinds.most_common()))
for k, name in (("c", "compared"), ("u", "unanimous"), ("a", "agreed (identical lines)")):
    kd = bykind[k]
    if kd["n"]:
        print(f"  settled as {name:24s} {kd['n']:>4} ({kd['n'] / n_all:.3f} of recorded), {kd['cpu'] / tot_cpu:.3f} of the tuned setting's CPU "
              f"({kd['cpu'] / cls['all']['cpu']:.3f} of what reuse would save), equal to the search's pick {kd['agree'] / kd['n']:.3f}")
print(f"{'the recorded move is':34s} {'n':>5} {'of dec':>7} {'CPU':>6} {'search picks another':>21} {'probes':>6} {'recorded - pick':>16} {'se (deals)':>10} {'deals':>5} {'win/tie/loss':>13}")
for key in ("first", "second", "third", "rich, not the pick", "outside", "?", "all"):
    d = cls.get(key)
    if not d:
        continue
    if d["probes"]:
        m, se, nd, w, t, l = clustered(d["probes"])
        tail = f"{len(d['probes']):>6} {100 * m:>+15.2f}% {100 * se:>9.2f}% {nd:>5} {w:>4}/{t}/{l}"
    else:
        tail = f"{0:>6}"
    name = {"first": "the proposer's first", "second": "the proposer's second", "third": "the proposer's third (rich path)",
            "outside": "outside the searched moves"}.get(key, key)
    print(f"{name:34s} {d['n']:>5} {d['n'] / dec:>7.3f} {d['cpu'] / tot_cpu:>6.3f} {d['differ'] / d['n']:>21.3f} {tail}")
sel = [k for k in cls if k not in ("second", "all")]
print(f"the selective rule (reuse unless the recorded move is the proposer's second) reuses "
      f"{sum(cls[k]['n'] for k in sel)} decisions, {sum(cls[k]['cpu'] for k in sel) / tot_cpu:.3f} of the tuned setting's CPU; "
      f"plain reuse {cls['all']['cpu'] / tot_cpu:.3f}")
print(f"rich-path decisions where the rank rule reuses a move the search would have compared: {rule_diff['rank_reuses_menu_searches']} "
      f"({rule_diff['cpu'] / tot_cpu:.4f} of CPU)")
# the sum of a game's probe differences over the decisions each rule would reuse (the search's own units)
for name, keep in (("plain reuse", lambda c: True), ("selective", lambda c: c != "second")):
    per = collections.defaultdict(float)
    for key, d in cls.items():
        if key == "all" or not keep(key):
            continue
        for u, x in d["probes"]:
            per[u] += x
    xs = np.asarray([per.get(r["unit"], 0.0) for r in rows])
    idx = rng.integers(len(xs), size=(4000, len(xs)))
    print(f"sum of probe differences a game, {name}: mean {100 * xs.mean():+.2f} % (se {100 * xs[idx].mean(1).std():.2f}, {len(xs)} deals)")

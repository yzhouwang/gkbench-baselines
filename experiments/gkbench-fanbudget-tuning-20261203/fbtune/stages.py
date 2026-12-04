"""Stages as job lists (PLAN.md amendment A15): every stage after S1 is a committed file stages/<stage>.jobs.json that
any machine plays with `play.py <list> OUT --jobs` (a Colab block: `--slice A:B`), resumes from its rows, and shares
through claims as before. A stage dropped for the 09:00 deadline is one more list, made later from the same decision
files; nothing already played is played again (--exclude).

    stages.py make STAGE --settings A,B,... --units e2 --rr LO:HI [--and SETTINGS@LO:HI ...] [--exclude LIST,...]
        a generic stage: every setting on the units with LO <= rr < HI, plus each --and block (settings on their own
        rr range). Units are taken in (rr, key) order; for each unit its settings are adjacent (unit-major), and the
        --and blocks are interleaved at the same pace, so any prefix or slice covers every setting about equally.
        --exclude drops jobs already listed in other stages (a continuation never repeats a game).
    stages.py make-confirm STAGE --final NAME [--secondary COLL:SETTING,...] [--frozen-rr 13]
        the confirmation (§6, A15): arms control, NAME, NAME@22 on C1 (units/confirm.json) and C2
        (units/confirm-hifcore.json), interleaved by position so C1 and C2 progress together; "frozen" on C1 rr < 64
        next to its unit; secondary arms (C1 deals of their collection) last. The final may be a composed cell name.
    stages.py status STAGE ROWS[,MORE]
        jobs, rows present, and per units file the largest rr bound below which every job has its row
    stages.py prefix STAGE ROWS[,MORE] [--settings A,B]
        the same bounds as JSON, over the jobs of the settings named (confirm.py --complete-prefix: the main arms,
        the frozen check and each secondary arm separately, so an unfinished secondary arm never cuts the main one)

A list records the units files' sha256 and its own; play.py checks both.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
UNITS = {"e2": "units/e2.json", "c1": "units/confirm.json", "c2": "units/confirm-hifcore.json"}
STAGES = REPO / "stages"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def units_of(name):
    us = json.loads((REPO / UNITS[name]).read_bytes())["units"]
    return sorted(us, key=lambda u: (u["rr"], u["key"]))


def write(stage, jobs, used, meta):
    from fbtune.settings import known
    for s, _k, _u in jobs:
        base, _, model = s.partition("@")
        if s != "frozen" and (not known(base) or model not in ("", "22")):
            raise SystemExit(f"unknown setting {s}")
    keys = [f"{s}|{k}" for s, k, _u in jobs]
    if len(set(keys)) != len(keys):
        raise SystemExit("duplicate jobs")
    body = json.dumps(jobs, separators=(",", ":")).encode()
    doc = dict(stage=stage, meta=meta, units_files={n: dict(path=UNITS[n], sha256=sha(REPO / UNITS[n])) for n in used},
               n_jobs=len(jobs), jobs_sha256=hashlib.sha256(body).hexdigest(), jobs=jobs)
    STAGES.mkdir(exist_ok=True)
    out = STAGES / f"{stage}.jobs.json"
    if out.exists():
        raise SystemExit(f"{out} exists: a stage's list is never rewritten (make a new stage)")
    out.write_text(json.dumps(doc, separators=(",", ":")) + "\n")
    by = {}
    for s, _k, _u in jobs:
        by[s] = by.get(s, 0) + 1
    print(f"{out}: {len(jobs)} jobs, sha {doc['jobs_sha256'][:16]}; by setting {by}")


def excluded(arg):
    ex = set()
    for f in (arg or "").split(","):
        if f:
            ex |= {(s, k) for s, k, _u in json.loads((REPO / f).read_bytes())["jobs"]}
    return ex


def interleave(blocks):
    """Merge lists so that each advances at the same pace (by fractional position); stable within a list."""
    tagged = []
    for bi, b in enumerate(blocks):
        n = max(len(b), 1)
        tagged += [((i + 0.5) / n, bi, i, x) for i, x in enumerate(b)]
    tagged.sort(key=lambda t: (t[0], t[1], t[2]))
    return [t[3] for t in tagged]


def rng(s):
    lo, hi = s.split(":")
    return int(lo), int(hi)


def make(argv):
    stage = argv[0]
    opt = lambda k: argv[argv.index(k) + 1] if k in argv else None      # noqa: E731
    uname = opt("--units") or "e2"
    us = units_of(uname)
    blocks = []
    main_settings = opt("--settings").split(",") if opt("--settings") else []
    if main_settings:
        lo, hi = rng(opt("--rr"))
        blocks.append([[(s, u["key"], uname) for s in main_settings] for u in us if lo <= u["rr"] < hi])
    for i, a in enumerate(argv):
        if a == "--and":
            sets, _, r = argv[i + 1].partition("@")
            lo, hi = rng(r)
            blocks.append([[(s, u["key"], uname) for s in sets.split(",")] for u in us if lo <= u["rr"] < hi])
    ex = excluded(opt("--exclude"))
    jobs = [j for group in interleave([b for b in blocks if b]) for j in group if (j[0], j[1]) not in ex]
    write(stage, jobs, [uname], dict(kind="generic", argv=argv))


def make_confirm(argv):
    stage = argv[0]
    opt = lambda k: argv[argv.index(k) + 1] if k in argv else None      # noqa: E731
    final = opt("--final")
    if final == "control":
        raise SystemExit("the final setting is the control: no confirmation is played (A15)")
    frozen_rr = int(opt("--frozen-rr") or 13)          # §6's 64 deals: rr < 13, 13 a collection (confirm.FROZEN_RR)
    arms = ["control", final, final + "@22"]
    c1, c2 = units_of("c1"), units_of("c2")
    if {u["key"] for u in c1} & {u["key"] for u in c2}:
        raise SystemExit("C1 and C2 share unit keys")
    g1 = [[(a, u["key"], "c1") for a in arms] + ([("frozen", u["key"], "c1")] if u["rr"] < frozen_rr else [])
          for u in c1]
    g2 = [[(a, u["key"], "c2") for a in arms] for u in c2]
    jobs = [j for group in interleave([g1, g2]) for j in group]
    sec = dict(x.split(":") for x in opt("--secondary").split(",")) if opt("--secondary") else {}
    from fbtune.settings import known
    unknown = set(sec) - {u["collection"] for u in c1}
    if unknown:                      # a misspelt collection would otherwise add no games without a word
        raise SystemExit(f"--secondary names collections C1 does not have: {sorted(unknown)}")
    for coll, arm in sorted(sec.items()):
        if not known(arm):
            raise SystemExit(f"--secondary: unknown setting {arm}")
        if arm in arms:              # e.g. the control: its C1 games are already in the list (prediction 4 uses them)
            continue
        jobs += [(arm, u["key"], "c1") for u in c1 if u["collection"] == coll]
    write(stage, jobs, ["c1", "c2"], dict(kind="confirm", final=final, arms=arms, secondary=sec,
                                          frozen_rr=frozen_rr, argv=argv))


def prefix(stage, rows_arg, settings=None, rows_only=False, collection=None):
    """Per units file: jobs, done, and the largest rr below which every job (of SETTINGS, of COLLECTION) is done.
    By default .failed keys count as done (progress: a failed job is not retried). With ROWS_ONLY only keys with a
    row count (the hard stop's analysis, results review P1: a failure must not advance a bound)."""
    from fbtune.colab_claims import row_keys          # tolerant: files may be growing
    spec = json.loads((STAGES / f"{stage}.jobs.json").read_bytes())
    have = set()
    for p in rows_arg.split(","):
        have |= row_keys(p, failed=not rows_only)
    rr, coll = {}, {}
    for n in spec["units_files"]:
        us = json.loads((REPO / UNITS[n]).read_bytes())["units"]
        rr[n] = {u["key"]: u["rr"] for u in us}
        coll[n] = {u["key"]: u["collection"] for u in us}
    out = {}
    for n in spec["units_files"]:
        mine = [(rr[n][k], f"{s}|{k}") for s, k, u in spec["jobs"] if u == n and (settings is None or s in settings)
                and (collection is None or coll[n][k] == collection)]
        missing = [r for r, key in mine if key not in have]
        bound = None if not mine else min(missing) if missing else max(r for r, _ in mine) + 1
        out[n] = dict(jobs=len(mine), done=len(mine) - len(missing), complete_below_rr=bound)
    return dict(stage=stage, n_jobs=spec["n_jobs"], done=sum(v["done"] for v in out.values()), units=out)


def main():
    cmd = sys.argv[1]
    if cmd == "make":
        make(sys.argv[2:])
    elif cmd == "make-confirm":
        make_confirm(sys.argv[2:])
    elif cmd in ("status", "prefix"):
        sel = sys.argv[sys.argv.index("--settings") + 1].split(",") if "--settings" in sys.argv else None
        doc = prefix(sys.argv[2], sys.argv[3], sel)
        if cmd == "prefix":
            print(json.dumps(doc))
        else:
            print(f"{doc['stage']}: {doc['done']} of {doc['n_jobs']} jobs have rows")
            for n, v in doc["units"].items():
                print(f"  {n}: {v['done']} of {v['jobs']}; every job complete below rr {v['complete_below_rr']}")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    sys.exit(main())

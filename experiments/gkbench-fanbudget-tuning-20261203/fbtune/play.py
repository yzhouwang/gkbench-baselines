"""Play settings of the parametrised FanBudget on units (deal x setting jobs), one thread a game, no deadline.

    play.py UNITS.json OUT.jsonl.gz --settings A,B,... --rr-min M --rr-max N --workers W
            [--cache DB --cache-verify F] [--reverse] [--peer-file PEER] [--recycle R] [--limit N]
    play.py stages/STAGE.jobs.json OUT.jsonl.gz --jobs [--slice A:B] --workers W [...]   (amendment A15)

--threads T plays each game with T threads (the timing runs: 2, as on the site; default 1). A setting name may end in "@22": the same parameters with UINet 2.2 as the proposer (uinet22-models/v22). A job's key
is "<setting>|<unit key>"; jobs are ordered by unit (the units file's order: sha256 of the key), then by setting, so a
partial run covers every setting about equally. Two machines share the jobs as in uinet22 (one runs --reverse; claims
in OUT.started, env/peer_sync.sh). One gzip JSON line a game:

  key, setting, unit, question, collection, family, seed, rr, score, moves, cpu (process CPU of the game, one
  thread, referee included), wall, alloc counts (screen/ordinary/expanded/forced/early_stop), world_actions,
  native_searches (logical, cached calls included), cache_hits (calls), vcpu (cpu plus the stored CPU of cached
  calls), and per non-forced decision: dcpu, dwall, dvcpu, dkind (S screen stopped early, s screen, o ordinary,
  e expanded), dwa (world-actions), dneff (the proposer's effective number of moves), dhits (cached calls),
  dpick (rank of the chosen move in the proposer's order; from 2026-12-04) and dblk (search calls).

Progress lines carry no scores. OUT.manifest.json pins units, rr range, settings (full parameters), models and code.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import multiprocessing as mp
import os
import socket
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from fbtune import common as C            # noqa: E402

MODEL_22 = Path(os.environ.get("FBTUNE_MODEL22", C.WORKSPACE / "uinet22-models/v22/uinet22.onnx"))
SHA_22 = "935c7bae5593f9af"              # prefix; the full sha is checked against MODEL_22_SHA below
_W: dict = {}
FROZEN = "frozen"                        # setting name of the frozen FanBudget class (never cached: it has no cache)


def model22_sha():
    return C.sha(MODEL_22)


def runtime_id():
    """fbtune/runtime.py's portable digest, after checking this host against env/runtime-pins.json (plan review P0-3)."""
    from fbtune import runtime
    return runtime.portable_id(runtime.check())


def namespace():
    """The decision cache's namespace: the code that computes a search call and the frozen sources it imports."""
    parts = [C.sha(HERE / "search.py"), C.sha(C.FUSION_FREEZE), "rules67"]
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


def load_jobs(path, slc=None):
    """A stage's job list (fbtune/stages.py): its units come from the units files it names, each checked against
    the sha256 the list records; the list's own sha256 is checked too. Returns (spec, jobs) with jobs in the list's
    order, sliced by "A:B" if given."""
    spec = json.loads(Path(path).read_bytes())
    body = json.dumps(spec["jobs"], separators=(",", ":")).encode()
    if hashlib.sha256(body).hexdigest() != spec["jobs_sha256"]:
        raise SystemExit(f"{path}: job list sha mismatch")
    root = Path(path).resolve().parents[1]      # the repo that holds stages/ (play.py itself runs from a snapshot)
    units = {}
    for name, f in spec["units_files"].items():
        p = root / f["path"]
        if C.sha(p) != f["sha256"]:
            raise SystemExit(f"{p}: units file sha mismatch")
        units[name] = {u["key"]: u for u in json.loads(p.read_bytes())["units"]}
    jobs = [dict(key=f"{s}|{k}", setting=s, unit=units[uf][k]) for s, k, uf in spec["jobs"]]
    if len({j["key"] for j in jobs}) != len(jobs):
        raise SystemExit(f"{path}: duplicate job keys")
    if slc:
        lo, hi = (int(x) for x in slc.split(":"))
        jobs = jobs[lo:hi]
    return spec, jobs


def _init(started, peer, cache_path, cache_verify, need22, threads, rid=None):
    C.setup_engine()
    C.check_fusion_frozen()
    from fbtune import policy as P
    P.setup_paths(C.WORKSPACE)
    _W.update(started=started, peer=peer, policies={}, nets={}, threads=threads)
    _W["cache"] = None
    if cache_path:
        from fbtune.cache import DecisionCache
        _W["cache"] = DecisionCache(cache_path, namespace(), verify=cache_verify, runtime=rid)
    if os.environ.get("FBTUNE_FEATURE_AUDIT"):          # fbtune/feature_audit.py (plan review P0-3 check)
        from fbtune import feature_audit
        feature_audit.install(os.environ["FBTUNE_FEATURE_AUDIT"])
    if os.environ.get("FBTUNE_TABLE_AUDIT"):            # fbtune/table_audit.py (its follow-up at table level)
        from fbtune import table_audit
        table_audit.install(os.environ["FBTUNE_TABLE_AUDIT"])
    from screen_policy import PublicPolicy
    _W["nets"]["21"] = PublicPolicy(threads=threads)
    if need22:
        _W["nets"]["22"] = C.ProposerNet(MODEL_22, model22_sha(), threads=threads)


def policy_for(setting):
    if setting not in _W["policies"]:
        from fbtune import policy as P
        from fbtune.settings import params
        name, _, model = setting.partition("@")
        if name == FROZEN:                      # the frozen FanBudget class itself (PLAN.md §6's frozen check)
            _W["policies"][setting] = C.frozen_fan(threads=_W["threads"])
        else:
            _W["policies"][setting] = P.make_policy(params(name), threads=_W["threads"],
                                                    net=_W["nets"][model or "21"], cache=_W["cache"])
    return _W["policies"][setting]


def run_job(job):
    if C.taken_by_peer(_W["peer"], job["key"]):
        return dict(key=job["key"], skipped=True)
    C.mark_started(_W["started"], job["key"])
    u = job["unit"]
    f = policy_for(job["setting"])
    f.bank = 0
    if hasattr(f, "plan"):          # a worker keeps its policy between games: no record outlives its game (review
        f.plan, f.plan_why = None, ""           # pass 1, P1-1; before 12-04 13:30 only the bank was reset)
    from <engine package>.scenario import policy_search as PS
    feature_keys = len(PS._FEATURE_CACHE)
    r = C.referee(u["question"], u["seed"])
    alloc = dict(screen=0, ordinary=0, expanded=0, forced=0, early_stop=0, reused=0)
    tot = dict(world_actions=0, native_searches=0, cache_hits=0, cache_cpu=0.0)
    tp = dict(transplants=0, transplant_kept=0, transplant_cpu=0.0)      # fbtune/transplant.py (only with transplant=1)
    per = dict(dcpu=[], dwall=[], dvcpu=[], dkind=[], dwa=[], dneff=[], dhits=[], dpick=[], dblk=[], dplan=[],
               dpin=[], dpx=[], dpn=[], dwhy=[], dpk=[], dvotes=[], dxl=[])

    def record(_r, _a, meta, cpu, wall):
        if meta is None:
            alloc["forced"] += 1
            return
        kind = meta["allocation"]
        alloc[kind] += 1
        stop = int(meta.get("early_stop", 0))
        alloc["early_stop"] += stop
        tot["world_actions"] += int(meta["world_actions"])
        tot["native_searches"] += int(meta["native_searches"])
        tot["cache_hits"] += int(meta.get("cache_hits", 0))
        tot["cache_cpu"] += float(meta.get("cache_cpu", 0.0))
        for k in tp:
            tp[k] += meta.get(k, 0)
        per["dcpu"].append(round(cpu, 4))
        per["dwall"].append(round(wall, 4))
        per["dvcpu"].append(round(cpu + float(meta.get("cache_cpu", 0.0)), 4))
        per["dkind"].append({"screen": "S" if stop else "s", "ordinary": "o", "expanded": "e", "reused": "r"}[kind])
        per["dwa"].append(int(meta["world_actions"]))
        per["dneff"].append(round(float(meta["neff"]), 4))
        per["dhits"].append(int(meta.get("cache_hits", 0)))
        per["dpick"].append(int(meta.get("pick_rank", -1)))     # the chosen move's rank in the proposer's order
        per["dblk"].append(int(meta.get("blocks", 0)))          # search calls of the decision
        # reuse (fbtune/plan.py): -9 off; -1 no recorded move for this decision; 1 a recorded move (played, or in
        # the shadow mode equal to the search's pick); 0 shadow: the search picked another move
        per["dplan"].append(int(meta.get("plan", -9)))
        per["dpin"].append(int(meta.get("plan_in_menu", -9)))   # shadow: the recorded move was one of the searched
        per["dpn"].append(int(meta.get("plan_n", 0)))           # worlds behind the recorded move
        per["dwhy"].append(str(meta.get("plan_why", "")))       # why no recorded move could be played
        per["dpk"].append(str(meta.get("plan_kind", ""))[:1])   # how the recorded move was settled (c, u, a)
        if "votelog" in meta:                                   # reuse_log: every vote the reconciliation compared
            per["dvotes"].append([list(map(int, v)) for v in meta["votelog"]])
        if "xlog" in meta:                                      # reuse_log: [decision index] + policy's xlog
            per["dxl"].append([len(per["dkind"]) - 1] + list(meta["xlog"]))
        # shadow probe: (recorded move's sum - the pick's sum) / the pick's sum on new worlds; None without a probe
        per["dpx"].append(None if "probe" not in meta else round(float(meta["probe"]), 6))

    t0, w0 = time.process_time(), time.time()
    moves = C.play_fan(r, u["question"], u["seed"], f, record=record)
    cpu = round(time.process_time() - t0, 3)
    wall = round(time.time() - w0, 3)
    bank_end = int(f.bank)                      # credit left at the game's end: it bought no search (review P2)
    if os.environ.get("FBTUNE_FEATURE_AUDIT"):
        from fbtune import feature_audit
        feature_audit.dump()
    if os.environ.get("FBTUNE_TABLE_AUDIT"):
        from fbtune import table_audit
        table_audit.dump()
    C.trim_heap()
    per["dkind"] = "".join(per["dkind"])
    return dict(key=job["key"], setting=job["setting"], unit=u["key"], question=u["question"],
                collection=u["collection"], family=u["family"], seed=u["seed"], rr=u["rr"], score=int(r.score),
                moves=moves, cpu=cpu, wall=wall, vcpu=round(cpu + tot["cache_cpu"], 3), alloc=alloc, bank_end=bank_end,
                feature_keys_at_start=feature_keys,
                host=socket.gethostname(), **{k: (round(v, 3) if isinstance(v, float) else v) for k, v in tot.items()},
                **({k: (round(v, 3) if isinstance(v, float) else v) for k, v in tp.items()} if tp["transplants"] else {}),
                **per)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("units")
    p.add_argument("out")
    p.add_argument("--settings", default=None)
    p.add_argument("--rr-min", type=int, default=0)
    p.add_argument("--rr-max", type=int, default=None)
    p.add_argument("--jobs", action="store_true",
                   help="UNITS is a stage's job list (stages/<stage>.jobs.json, fbtune/stages.py), played in its order")
    p.add_argument("--slice", default=None, help="with --jobs: play only jobs[A:B] (a Colab block)")
    p.add_argument("--rotate-frac", type=float, default=None,
                   help="start the job list at this fraction of it, then wrap (a third machine mid-list)")
    p.add_argument("--workers", type=int, required=True)
    p.add_argument("--cache", default=None)
    p.add_argument("--cache-verify", type=float, default=0.0)
    p.add_argument("--reverse", action="store_true")
    p.add_argument("--peer-file", default=None)
    p.add_argument("--recycle", type=int, default=20)
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--amend-code", default=None)
    p.add_argument("--threads", type=int, default=1, help="threads a game (timing runs: 2, as the site)")
    p.add_argument("--rotate", default=None, help="start the job list at this setting's first job (then wrap)")
    p.add_argument("--order", choices=["unit", "setting"], default="unit",
                   help="job order: by unit then setting (default), or setting-major (the screen: settings that "
                        "share calls with the control run after it, so their calls are cached, not raced)")
    a = p.parse_args()
    a.units, a.out = str(Path(a.units).resolve()), str(Path(a.out).resolve())   # the engine changes the cwd
    # the peer file too, before runtime_id() imports the engine (2026-12-04 03:45: resolved after it, the path pointed
    # into the engine's folder, no peer file was ever read, and every machine of S1 played every job in its own order)
    peer = str(Path(a.peer_file).resolve()) if a.peer_file else None
    cache = str(Path(a.cache).resolve()) if a.cache else None
    if cache and a.threads != 1:
        raise SystemExit("a cached run plays one thread a game (plan review P0-3)")
    rid = runtime_id() if cache else None
    from fbtune.settings import known, params
    if a.jobs:                                  # a stage's job list (amendment A15, fbtune/stages.py)
        spec, jobs = load_jobs(a.units, a.slice)
        names = list(dict.fromkeys(j["setting"] for j in jobs))
    else:
        if not a.settings or a.rr_max is None:
            raise SystemExit("--settings and --rr-max are needed without --jobs")
        names = a.settings.split(",")
    for s in names:
        if s == FROZEN:
            continue
        if not known(s.partition("@")[0]) or s.partition("@")[2] not in ("", "22"):
            raise SystemExit(f"unknown setting {s}")
    need22 = any(s.endswith("@22") for s in names)
    sha22 = model22_sha() if need22 else None
    if need22 and not sha22.startswith(SHA_22):
        raise SystemExit("UINet 2.2 model sha mismatch")
    settings_doc = {s: ("fusion_policy.FanBudget, frozen" if s == FROZEN else params(s.partition("@")[0]))
                    for s in names}
    if a.jobs:
        where = dict(jobs_file=Path(a.units).name, jobs_sha=spec["jobs_sha256"], stage=spec["stage"],
                     slice=a.slice, units_files={k: v["sha256"] for k, v in spec["units_files"].items()})
        units = list({j["unit"]["key"]: 1 for j in jobs})
    else:
        units = [u for u in json.loads(Path(a.units).read_bytes())["units"] if a.rr_min <= u["rr"] < a.rr_max]
        if a.order == "setting":                # setting-major: a setting's calls are in the cache before the next
            jobs = [dict(key=f"{s}|{u['key']}", setting=s, unit=u) for s in names for u in units]
        else:
            jobs = [dict(key=f"{s}|{u['key']}", setting=s, unit=u) for u in units for s in names]
        where = dict(units=Path(a.units).name, units_sha=C.sha(a.units), rr_min=a.rr_min, rr_max=a.rr_max)
    C.manifest_check(a.out, dict(tool="fbtune.play", **where, settings=settings_doc,
                                 model21_sha=C.SHA_21, model22_sha=sha22, fusion_freeze_sha=C.sha(C.FUSION_FREEZE),
                                 namespace=namespace(), threads=a.threads, runtime=rid,
                                 code=C.code_shas("play.py", "policy.py", "search.py", "cache.py", "settings.py")),
                     amend=a.amend_code)
    done = {row["key"] for row in C.read_jsonl_gz(a.out, repair=True)}
    if a.rotate:                                # a third machine starts mid-list (the laptop, from 2026-12-03)
        k = next(i for i, j in enumerate(jobs) if j["setting"] == a.rotate)
        jobs = jobs[k:] + jobs[:k]
    if a.rotate_frac is not None:
        k = int(a.rotate_frac * len(jobs))
        jobs = jobs[k:] + jobs[:k]
    if a.reverse:
        jobs = jobs[::-1]
    if peer and not Path(peer).parent.is_dir():
        raise SystemExit(f"--peer-file: no folder {Path(peer).parent}")
    print(f"jobs {len(jobs)} done {len(done)} settings {len(names)} units {len(units)} reverse {a.reverse} "
          f"cache {cache} peer {peer}", flush=True)
    t0 = time.time()

    def log(row, n):
        print(f"{time.strftime('%H:%M:%S')} {n} {row['key']} cpu {row['cpu']:.1f}s hits {row['cache_hits']} "
              f"wall {time.time() - t0:.0f}s", flush=True)

    if cache:                                   # create the file (WAL) before the workers open it
        from fbtune.cache import DecisionCache
        DecisionCache(cache, namespace(), runtime=rid).db.close()
    ctx = mp.get_context("spawn")
    with ctx.Pool(a.workers, initializer=_init, initargs=(a.out + ".started", peer, cache, a.cache_verify, need22, a.threads, rid),
                  maxtasksperchild=a.recycle) as pool:
        written, skipped, failed = C.shared_passes(pool, run_job, jobs, a.out, peer, log, limit=a.limit)
    print(f"DONE play {a.out} written {written} skipped (peer) {skipped} failed {failed} "
          f"wall {time.time() - t0:.0f}s", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

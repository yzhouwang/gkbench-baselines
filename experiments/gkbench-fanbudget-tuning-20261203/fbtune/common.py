"""Shared setup of the tuning study (copied from uinet22-20261203/pipeline/common.py, sha256 4a9799aa..., and changed
where marked "fbtune"): the GKBench referee, the context the runner hands a player, the proposer network as a
parameter, gzip JSONL rows, run manifests and the two-machine unit sharing.

Paths follow the dev tree's layout under FBTUNE_WORKSPACE (the dev tree on the Mac, the fair judge's mirror on the
workstation), so the frozen studies' relative imports resolve unchanged.
"""
from __future__ import annotations

import copy
import functools
import gzip
import hashlib
import json
import os
import random
import sys
import time
from pathlib import Path
from types import SimpleNamespace

WORKSPACE = Path(os.environ["FBTUNE_WORKSPACE"])
REPO = Path(__file__).resolve().parents[1]
STUDY = WORKSPACE / "gkbench-six-20261201"
QUESTIONS = WORKSPACE / "gkbench-p3-full-20261201/questions"
FUSION_FREEZE = STUDY / "fusion/freeze-fan_budget.json"
MODEL_21 = WORKSPACE / "<UINet 2.1 release ONNX>"
SHA_21 = "5895807a112ca6eec82bbe2dd252a27b140add528e1f33db841eef7c92057824"
MAX_STEPS = 1024

_G: dict = {}


def sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def int_seed(text: str) -> int:
    return int.from_bytes(hashlib.sha256(text.encode()).digest()[:4], "big") & 0x7FFFFFFF


def question(qid: str) -> dict:
    return json.loads((QUESTIONS / f"{qid}.json").read_bytes())


def check_fusion_frozen():
    for rel, digest in json.loads(FUSION_FREEZE.read_bytes()).items():
        if sha(WORKSPACE / rel) != digest:
            raise ValueError(f"FanBudget source changed since the fusion freeze: {rel}")


def setup_engine():
    if "engine" in _G:
        return
    from gkbench import engine
    engine.setup()
    if engine.provenance()["rules_version"] != 67:
        raise ValueError("GKBench rules 67 required")
    for d in (STUDY / "fusion", WORKSPACE / "gkbench-p3-full-20261201"):
        if str(d) not in sys.path:
            sys.path.insert(0, str(d))
    from npc_runtime import install
    install()
    _G["engine"] = engine


def frozen_fan(threads: int = 1):
    """The frozen FanBudget itself (fusion_policy.FanBudget), for parity checks."""
    setup_engine()
    check_fusion_frozen()
    import fusion_policy
    return fusion_policy.FanBudget(threads=threads)


class ProposerNet:
    """PublicPolicy (gkbench-selective-20261201/screen_policy.py) with the model file as a parameter."""

    def __init__(self, model, model_sha=None, threads=1):
        import onnxruntime as ort
        from gkms_uinet import Policy
        setup_engine()
        model = Path(model)
        if model_sha is not None and sha(model) != model_sha:
            raise ValueError(f"Unexpected model {model}")
        self.model = model
        self.policy = Policy(model, _G["engine"].GKMS_ROOT / "<engine package>/ro/master/tables", threads=threads)
        self.run_options = ort.RunOptions()
        self.run_options.only_execute_path_to_fetches = True

    def probabilities(self, obs):
        import numpy as np
        count = len(obs["legal"])
        if count == 1:
            return [1.0]
        inputs = self.policy.encode(obs, self.policy.f)
        logits, = self.policy.sess.run(["logit"], {k: inputs[k] for k in self.policy.inputs}, self.run_options)
        s = logits[0, :count]
        w = np.exp(s - s.max())
        p = w / w.sum()
        if len(p) != count or not np.isfinite(p).all():
            raise ValueError("Invalid network scores")
        return p.tolist()

    def greedy(self, obs):
        """The network's top move, ties broken as FanBudget's propose (by the legal tuple)."""
        legal = [tuple(a) for a in obs["legal"]]
        p = self.probabilities(obs)
        return min(range(len(legal)), key=lambda i: (-p[i], legal[i]))


def referee(qid: str, seed: int):
    setup_engine()
    from gkbench.referee import Referee
    return Referee(question(qid), int(seed))


def as_true_game(ref, session):
    """A referee copy whose hidden state is SESSION (the fair judge's as_true_game)."""
    r = copy.copy(ref)
    b = ref.battle.clone()
    b.session = session
    r.battle = b
    r._log_len = len(r._log())
    return r


def world(ref, seed_text: str):
    """A screen-compatible world of the SDK sampler as a true game; its screen and legal moves must equal REF's."""
    r = as_true_game(ref, ref.sample_world(random.Random(seed_text)))
    if r.obs() != ref.obs() or sorted(r.legal()) != sorted(ref.legal()):
        raise ValueError("Sampled world changes the public screen")
    return r


def fan_ctx(r, qid: str, seed: int):
    """What the runner hands FanBudget's isolated child at decision r.decisions (as fairjudge.continue_game)."""
    from gkbench.worlds import export_world, import_world
    obs = r.obs()
    legal = r.legal()
    i = r.decisions
    blob = None
    if len(legal) > 1:
        blob = export_world(r.sample_world(random.Random(f"p4:scrub:{qid}:{seed}:{i}")))

    def worlds(count, blob=blob):
        if count != 1 or blob is None:
            raise ValueError("One scrubbed world request only")
        return [import_world(blob)]

    meta = r.public_meta()
    # fbtune: blob_key identifies the scrubbed world for the decision cache (None for a forced move)
    return SimpleNamespace(obs=obs, public_meta=meta, meta=meta, loadout=r.loadout_public, worlds=worlds,
                           rng=random.Random(hashlib.sha256(json.dumps(obs, sort_keys=True).encode()).hexdigest()),
                           logical_limit=0, budget=0, deadline=None, record_incumbent=None,
                           blob_key=None if blob is None else hashlib.sha256(blob).hexdigest())


def play_fan(r, qid, seed, f, record=None):
    """FanBudget plays R (a true game) to the end from its current decision; bank starts at 0 at a game's start.
    fbtune: RECORD also gets the decision's process CPU and wall seconds (the context's construction included)."""
    moves = []
    while not r.finished:
        if len(moves) >= MAX_STEPS:
            raise ValueError("Exceeded 1024 decisions")
        legal = r.legal()
        if len(legal) == 1:
            action = tuple(legal[0])
            if record is not None:
                record(r, action, None, 0.0, 0.0)
        else:
            c0, w0 = time.process_time(), time.perf_counter()
            ctx = fan_ctx(r, qid, seed)
            ans = f.decide(ctx)
            cpu, wall = time.process_time() - c0, time.perf_counter() - w0
            action = tuple(ans.action)
            if action not in legal:
                raise ValueError(f"Illegal move {action}")
            if record is not None:
                record(r, action, ans.meta or {}, cpu, wall)
        r.step(action)
        moves.append(list(action))
    return moves


def play_greedy(r, net, limit=MAX_STEPS):
    """The network plays R to the end, each move from R's public screen only."""
    n = 0
    while not r.finished:
        n += 1
        if n > limit:
            raise ValueError("Exceeded 1024 decisions")
        obs = r.obs()
        legal = [tuple(a) for a in obs["legal"]]
        r.step(legal[0] if len(legal) == 1 else legal[net.greedy(obs)])
    return int(r.score)


def write_jsonl_gz(path, rows):
    """Append ROWS as one gzip member; flushed and fsynced, so a kill can tear at most the last member."""
    data = "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in rows)
    with open(path, "ab") as fh:
        fh.write(gzip.compress(data.encode()))
        fh.flush()
        os.fsync(fh.fileno())


def read_jsonl_gz(path, repair=False):
    """Rows of PATH. A torn tail (a killed run) ends the read; with REPAIR the file is rewritten atomically with the
    good rows only (the torn copy kept as PATH.torn-<time>), so rows appended later are never hidden behind it."""
    if not Path(path).exists():
        return []
    out, torn = [], False
    try:
        with gzip.open(path, "rt") as f:
            for line in f:
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    torn = True
                    break
    except (EOFError, OSError):
        torn = True
    if torn and repair:
        tmp = f"{path}.tmp"
        Path(tmp).write_bytes(b"")
        if out:
            write_jsonl_gz(tmp, out)
        os.replace(path, f"{path}.torn-{int(time.time())}")
        os.replace(tmp, path)
        print(f"repaired torn tail of {path}: kept {len(out)} rows", flush=True)
    return out


def manifest_check(out, manifest, amend=None):
    """Write OUT.manifest.json on a fresh run; on resume refuse unless the stored manifest is identical.

    AMEND (a reason) lets a run resume under new code when every other setting is identical: the old code hashes, the
    rows written under them and the reason go to the manifest's code_history, so each row's code stays traceable."""
    mp_ = Path(f"{out}.manifest.json")
    if mp_.exists():
        old = json.loads(mp_.read_bytes())
        base = {k: v for k, v in old.items() if k != "code_history"}
        if base == manifest:
            return
        rest_old = {k: v for k, v in base.items() if k != "code"}
        rest_new = {k: v for k, v in manifest.items() if k != "code"}
        if amend and rest_old == rest_new:
            hist = old.get("code_history", []) + [dict(code=old["code"], rows=len(read_jsonl_gz(out)),
                                                       until=time.strftime("%Y-%m-%d %H:%M:%S"), reason=amend)]
            mp_.write_text(json.dumps(dict(manifest, code_history=hist), indent=1, sort_keys=True) + "\n")
            print(f"manifest: code amended ({amend}); {hist[-1]['rows']} rows under the old code", flush=True)
            return
        diff = {k: (old.get(k), manifest.get(k)) for k in set(base) | set(manifest) if base.get(k) != manifest.get(k)}
        raise SystemExit(f"{out} was started with other settings: {diff}")
    if Path(out).exists():
        raise SystemExit(f"{out} exists without a manifest")
    mp_.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")


PEER_TTL = 45 * 60      # a peer's "started" record older than this counts as free (longest pilot unit: ~6 min)
SWEEP_WAIT = 120


def mark_started(path, key):
    with open(path, "a") as fh:
        fh.write(f"{key}\t{int(time.time())}\n")


def peer_state(peer):
    """(done, fresh) keys of the other machine from PEER (lines "D<TAB>key" or "S<TAB>key<TAB>epoch"); a start older
    than PEER_TTL is not fresh, so its unit is free again (the other machine slept or died)."""
    done, fresh = set(), set()
    if not peer:
        return done, fresh
    try:
        lines = Path(peer).read_text().splitlines()
    except FileNotFoundError:
        return done, fresh
    now = time.time()
    for line in lines:
        parts = line.split("\t")
        if len(parts) == 2 and parts[0] == "D":
            done.add(parts[1])
        elif len(parts) == 3 and parts[0] == "S" and now - float(parts[2]) < PEER_TTL:
            fresh.add(parts[1])
    return done, fresh


def taken_by_peer(peer, key):
    done, fresh = peer_state(peer)
    return key in done or key in fresh


_LIBC = None


def trim_heap():
    """Hand free heap pages back to the system (glibc malloc_trim(0)); a no-op off Linux. On the workstation a
    worker's brk heap grows past 1.5 GB within minutes, mostly freed but fragmented engine allocations; the Mac's
    allocator does not show it. Called between decisions and units; it changes no result."""
    global _LIBC
    if not sys.platform.startswith("linux"):
        return
    if _LIBC is None:
        import ctypes
        _LIBC = ctypes.CDLL("libc.so.6")
    _LIBC.malloc_trim(0)


def guarded(fn, unit):
    """FN(unit), or {"key", "error": traceback text} if it raises: an exception object from the engine's modules does
    not unpickle in the main process, which killed the pool's result thread and hung the run (Mac, 2026-12-03)."""
    try:
        return fn(unit)
    except Exception:
        import traceback
        return dict(key=unit["key"], error=traceback.format_exc())


def shared_passes(pool, fn, units, out, peer, log, limit=None):
    """Play UNITS (in the order given) with POOL.imap_unordered(FN), appending rows to OUT; FN returns
    {"key", "skipped": True} for a unit the peer has taken and {"key", "error"} for a unit that raised (FN runs inside
    guarded). Then sweep until every unit is in OUT, done by the peer or failed here: units the peer started within
    PEER_TTL are waited for (SWEEP_WAIT s at a time), the rest are played here. A failed unit is logged ("UNIT ERROR"),
    appended to OUT.failed with its traceback and not retried by this process. So the run reaches its end whether or
    not the peer ever reports again. With LIMIT (smoke tests) one pass only."""
    written = skipped = 0
    failed: dict = {}
    own = {row["key"] for row in read_jsonl_gz(out)}
    p_done, _ = peer_state(peer)                   # units the peer has already done are not even handed to a worker
    todo = [u for u in units if u["key"] not in own and u["key"] not in p_done][:limit]
    sweep = 0
    while True:
        for row in pool.imap_unordered(functools.partial(guarded, fn), todo):
            if row.get("skipped"):
                skipped += 1
                continue
            if row.get("error"):
                failed[row["key"]] = row["error"]
                with open(f"{out}.failed", "a") as fh:
                    fh.write(json.dumps(dict(key=row["key"], at=time.strftime("%Y-%m-%d %H:%M:%S"),
                                             error=row["error"])) + "\n")
                print(f"{time.strftime('%H:%M:%S')} UNIT ERROR {row['key']}: {row['error'].strip().splitlines()[-1]}",
                      flush=True)
                if "CacheMismatch" in row["error"]:          # fbtune: plan review P0-1, a mismatch stops the run
                    print(f"{time.strftime('%H:%M:%S')} FATAL decision-cache mismatch in {row['key']}; run stopped",
                          flush=True)
                    raise SystemExit(3)
                continue
            write_jsonl_gz(out, [row])
            written += 1
            log(row, written)
        if limit is not None:
            break
        own = {row["key"] for row in read_jsonl_gz(out)}
        p_done, p_fresh = peer_state(peer)
        missing = [u for u in units if u["key"] not in own and u["key"] not in p_done and u["key"] not in failed]
        if not missing:
            break
        todo = [u for u in missing if u["key"] not in p_fresh]
        sweep += 1
        if not todo:
            print(f"{time.strftime('%H:%M:%S')} sweep {sweep}: {len(missing)} units started by the peer, waiting",
                  flush=True)
            time.sleep(SWEEP_WAIT)
        else:
            print(f"{time.strftime('%H:%M:%S')} sweep {sweep}: playing {len(todo)} free units "
                  f"({len(missing) - len(todo)} still with the peer)", flush=True)
    return written, skipped, len(failed)


def code_shas(*names):
    return {f"fbtune/{n}": sha(REPO / "fbtune" / n) for n in ("common.py",) + names}

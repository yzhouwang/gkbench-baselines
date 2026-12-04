"""Decision cache: the per-world score vectors of one call of the parametrised fan search, keyed by every input.

A call's result is a pure function of the public screen (obs), the scrubbed world the runner hands the player (its
blob, by sha256), the candidate list, the world count, the sampling seed and the search parameters (prefix, group,
transitions, stabilization, prior scale), plus the code that computes it (NAMESPACE: sha256 of the sources). Two
settings that reach the same screen with the same call therefore share the search; a setting differs from the control
only from its first different call on. This saves CPU and changes no result:

- a stored payload is compared with any later identical call that is computed again (`verify` share, and every
  INSERT that meets an existing row), and a mismatch raises (a nondeterminism would stop the run);
- the stored CPU (process seconds of the original call, one thread) lets cost be reported for cached decisions.

One SQLite file a machine (WAL; many readers, short writes). `merge_cache.py` copies one machine's rows into the
other's after checking every shared key agrees.

Plan review P0-3 (2026-12-03): the key names the call; the runtime that computes it (the core's sources and data, the
SDK, the UINet runtime package: fbtune/runtime.py's portable digest) is stamped into the file's `meta` table on first
use, and the file refuses to open under another runtime. play.py checks the native kernel against env/runtime-pins.json
and refuses a cached run at more than one thread. A mismatch raises CacheMismatch, which stops the whole run
(common.shared_passes), not just the game.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import sqlite3
import time
from pathlib import Path

SEARCH_KEYS = ("prefix", "group", "transitions", "stabilization", "prior_scale")


def sha_bytes(*parts: bytes) -> bytes:
    h = hashlib.sha256()
    for p in parts:
        h.update(len(p).to_bytes(8, "big"))
        h.update(p)
    return h.digest()


class CacheMismatch(RuntimeError):
    """The same call gave a different result: the run must stop (plan review P0-1)."""


def enc(x) -> bytes:
    return json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


class DecisionCache:
    def __init__(self, path, namespace: str, verify: float = 0.0, seed: int = 0, runtime: str | None = None):
        self.path = str(path)
        self.ns = namespace
        self.verify = verify
        self.rng = random.Random(seed ^ os.getpid())
        self.db = sqlite3.connect(self.path, timeout=120)
        for attempt in range(30):
            try:
                self.db.execute("PRAGMA journal_mode=WAL")
                self.db.execute("PRAGMA synchronous=NORMAL")
                self.db.execute("CREATE TABLE IF NOT EXISTS calls (k BLOB PRIMARY KEY, payload BLOB NOT NULL, "
                                "cpu REAL NOT NULL, host TEXT, at REAL) WITHOUT ROWID")
                self.db.execute("CREATE TABLE IF NOT EXISTS meta (name TEXT PRIMARY KEY, value TEXT NOT NULL)")
                if runtime is not None:
                    self.db.execute("INSERT OR IGNORE INTO meta VALUES ('runtime', ?)", (runtime,))
                self.db.commit()
                break
            except sqlite3.OperationalError:
                time.sleep(0.2 + 0.2 * attempt)
        else:
            raise RuntimeError("decision cache: cannot open " + self.path)
        row = self.db.execute("SELECT value FROM meta WHERE name='runtime'").fetchone()
        if runtime is not None and (row is None or row[0] != runtime):
            raise CacheMismatch(f"decision cache {self.path} was filled under runtime {row and row[0][:16]}, "
                                f"this process runs {runtime[:16]}")
        self.hits = self.misses = self.verified = 0

    def key(self, ctx, chosen, worlds, seed, q):
        blob = getattr(ctx, "blob_key", None)
        if blob is None:
            return None
        params = {k: q[k] for k in SEARCH_KEYS}
        return sha_bytes(self.ns.encode(), enc(ctx.obs), blob.encode(), enc([list(a) for a in chosen]),
                         enc([worlds, int(seed), params]))

    def get(self, ctx, chosen, worlds, seed, q):
        k = self.key(ctx, chosen, worlds, seed, q)
        if k is None:
            return None
        row = self._fetch(k)
        if row is None:
            self.misses += 1
            return None
        if self.verify and self.rng.random() < self.verify:
            self.verified += 1          # compute again; put() compares with the stored payload
            return None
        payload, cpu = row
        doc = json.loads(payload)
        result = {tuple(a): tuple(v) for a, v in doc["vectors"]}
        stats = dict(doc["stats"], cache_hit=True, cache_cpu=cpu)
        stats["root_values"] = [(tuple(a), v) for a, v in stats["root_values"]]
        self.hits += 1
        return result, stats

    def _fetch(self, k):
        for attempt in range(20):
            try:
                return self.db.execute("SELECT payload, cpu FROM calls WHERE k=?", (k,)).fetchone()
            except sqlite3.OperationalError:
                time.sleep(0.5 + attempt)
        raise RuntimeError("decision cache unreadable")

    def put(self, ctx, chosen, worlds, seed, q, result, stats, cpu):
        k = self.key(ctx, chosen, worlds, seed, q)
        if k is None:
            return
        keep = {x: stats[x] for x in ("native_searches", "completed_roots", "selected_roots", "legal_roots",
                                      "worlds", "world_actions", "search_fallbacks", "shared_decisions",
                                      "conflicting_decisions", "max_shared_depth") if x in stats}
        keep["root_values"] = [[list(a), v] for a, v in stats["root_values"]]
        payload = enc(dict(vectors=[[list(a), list(result[a])] for a in chosen], stats=keep))
        for attempt in range(20):
            try:
                with self.db:
                    self.db.execute("INSERT OR IGNORE INTO calls VALUES (?,?,?,?,?)",
                                    (k, payload, float(cpu), os.uname().nodename, time.time()))
                    stored = self.db.execute("SELECT payload FROM calls WHERE k=?", (k,)).fetchone()[0]
                break
            except sqlite3.OperationalError:
                time.sleep(0.5 + attempt)
        else:
            raise RuntimeError("decision cache unwritable")
        if bytes(stored) != payload:
            raise CacheMismatch("decision cache: the same call gave a different result (nondeterminism)")

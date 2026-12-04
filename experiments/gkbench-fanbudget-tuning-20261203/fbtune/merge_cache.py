"""Copy the decision-cache rows of SRC into DST; every key in both must hold the same payload (else exit 1), and both
files must carry the same runtime stamp (fbtune/cache.py, plan review P0-3).

    merge_cache.py DST.sqlite SRC.sqlite
    merge_cache.py --stamp DB.sqlite        stamp an unstamped file with this host's portable runtime id (once, for the
                                            Step 0 files filled before stamps existed; RUNS.md says why it is valid)
"""
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

SCHEMA = ("CREATE TABLE IF NOT EXISTS calls (k BLOB PRIMARY KEY, payload BLOB NOT NULL, cpu REAL NOT NULL, host TEXT, "
          "at REAL) WITHOUT ROWID", "CREATE TABLE IF NOT EXISTS meta (name TEXT PRIMARY KEY, value TEXT NOT NULL)")


def stamp_of(db, schema="main"):
    try:
        row = db.execute(f"SELECT value FROM {schema}.meta WHERE name='runtime'").fetchone()
    except sqlite3.OperationalError:
        return None
    return row and row[0]


def main():
    if sys.argv[1] == "--stamp":
        from fbtune import runtime
        rid = runtime.portable_id(runtime.check())
        db = sqlite3.connect(sys.argv[2], timeout=300)
        for s in SCHEMA:
            db.execute(s)
        old = stamp_of(db)
        if old is not None and old != rid:
            raise SystemExit(f"already stamped with another runtime {old[:16]}")
        with db:
            db.execute("INSERT OR IGNORE INTO meta VALUES ('runtime', ?)", (rid,))
        print(f"stamped {sys.argv[2]} runtime {rid[:16]} rows {db.execute('SELECT COUNT(*) FROM calls').fetchone()[0]}")
        return 0
    dst, src = sys.argv[1], sys.argv[2]
    db = sqlite3.connect(dst, timeout=300)
    db.execute("PRAGMA journal_mode=WAL")
    for s in SCHEMA:
        db.execute(s)
    db.execute("ATTACH DATABASE ? AS s", (src,))
    a, b = stamp_of(db), stamp_of(db, "s")
    if a is None or b is None or a != b:
        print(f"CONFLICT: runtime stamps differ or are missing (dst {a and a[:16]}, src {b and b[:16]}); nothing copied")
        return 1
    conflicts = db.execute("SELECT COUNT(*) FROM s.calls x JOIN main.calls y ON x.k = y.k "
                           "WHERE x.payload != y.payload").fetchone()[0]
    shared = db.execute("SELECT COUNT(*) FROM s.calls x JOIN main.calls y ON x.k = y.k").fetchone()[0]
    if conflicts:
        print(f"CONFLICT: {conflicts} of {shared} shared keys differ; nothing copied")
        return 1
    before = db.execute("SELECT COUNT(*) FROM main.calls").fetchone()[0]
    with db:
        db.execute("INSERT OR IGNORE INTO main.calls SELECT * FROM s.calls")
    after = db.execute("SELECT COUNT(*) FROM main.calls").fetchone()[0]
    print(f"merged: shared {shared} (all equal), added {after - before}, total {after}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

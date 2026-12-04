"""Claims for a Colab runtime's block (amendment A14), for env/peer_sync4.sh to add to every machine's peer file.

    colab_claims.py BLOCK.json [--release]

BLOCK.json (written by env/colab.sh block): {"name", "stage", "units", "settings": [...], "rr_min", "rr_max",
"rows": the Mac's copy of the runtime's output, "reserve_epoch"}; or, for a slice of a stage's job list (env/colab.sh
slice, amendment A15), "jobs_file" and "slice" ("A:B") in place of units, settings and the rr range. Prints "D<TAB>key" for every row in the Mac's copy
(and every key in its .failed file, as done_keys.py does) and "S<TAB>key<TAB>reserve_epoch" for every other job of
the block. play.py counts a "started" claim as fresh until 45 minutes after its epoch, and reserve_epoch lies hours
ahead, so the other machines leave the block alone until its rows reach the Mac or the block is released.
With --release only the D lines are printed: the block's unplayed jobs are free again.
"""
import gzip
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def row_keys(path, failed=True):
    keys = set()
    p = Path(path)
    if p.exists() and not failed:           # the analysis (rows only): the same complete members rows.load reads
        from fbtune.rows import read_members    # (results review pass 2, P2: a torn trailer could otherwise lend a key)
        for line in read_members(p).splitlines():
            if line.strip():
                try:
                    keys.add(json.loads(line)["key"])
                except (json.JSONDecodeError, KeyError):
                    break
        return keys
    if p.exists():
        try:
            with gzip.open(p, "rt") as fh:
                for line in fh:
                    try:
                        keys.add(json.loads(line)["key"])
                    except (json.JSONDecodeError, KeyError):
                        break
        except (EOFError, OSError):
            pass
    f = Path(str(path) + ".failed")
    if failed and f.exists():
        for line in f.read_text().splitlines():
            try:
                keys.add(json.loads(line)["key"])
            except (json.JSONDecodeError, KeyError):
                pass
    return keys


def main():
    block = json.loads(Path(sys.argv[1]).read_text())
    release = "--release" in sys.argv
    done = row_keys(REPO / block["rows"])
    if "jobs_file" in block:                    # a slice of a stage's job list (amendment A15)
        lo, hi = (int(x) for x in block["slice"].split(":"))
        jobs = [f"{s}|{k}" for s, k, _u in json.loads((REPO / block["jobs_file"]).read_bytes())["jobs"][lo:hi]]
    else:
        units = [u for u in json.loads((REPO / block["units"]).read_bytes())["units"]
                 if block["rr_min"] <= u["rr"] < block["rr_max"]]
        jobs = [f"{s}|{u['key']}" for s in block["settings"] for u in units]
    lines = [f"D\t{k}" for k in sorted(done)]
    if not release:
        lines += [f"S\t{k}\t{block['reserve_epoch']}" for k in jobs if k not in done]
    print("\n".join(lines))


if __name__ == "__main__":
    main()

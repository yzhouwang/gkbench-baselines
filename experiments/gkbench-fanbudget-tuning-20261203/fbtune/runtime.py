"""The runtime a search call depends on beyond the cache key (plan review P0-3): the core's sources and data, the SDK
and the UINet runtime package, and the native kernel this host loads.

    runtime.py show            print this host's digests (JSON)
    runtime.py check           compare with env/runtime-pins.json; exit 1 on any difference

`portable` digests (core, SDK, UINet package) must be identical on both machines; `native` is per host (the Mac's
dylib and the workstation's .so differ as files, and their equality of results is the machine-parity evidence of
PLAN.md §2). play.py refuses to run with a decision cache unless `check` passes, and the cache file stores the
portable digest and refuses to open under another (fbtune/cache.py).
"""
from __future__ import annotations

import hashlib
import json
import os
import socket
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
PINS = REPO / "env/runtime-pins.json"
SKIP_DIRS = {"__pycache__", ".git", "build", "linux", ".pytest_cache", "node_modules"}
SKIP_SUFFIX = (".pyc", ".so", ".dylib", ".o", ".a")
# Present on the Mac only and read by nothing on FanBudget's path (2026-12-03: no core source names the first; the
# other two belong to two other algorithms of the SDK, official_ai.py and evo.py). Every other file is identical.
SKIP_FILES = {"calibration-adjusted.json", "algos/evo_theta.json", "algos/native/official_ai_ext.cpp"}


def tree_digest(root: Path) -> str:
    h = hashlib.sha256()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            if name.endswith(SKIP_SUFFIX) or name == ".DS_Store":
                continue
            p = Path(dirpath) / name
            if p.relative_to(root).as_posix() in SKIP_FILES:
                continue
            rel = p.relative_to(root).as_posix().encode()
            h.update(len(rel).to_bytes(4, "big") + rel)
            h.update(hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()


def host_kind() -> str:
    return "mac" if sys.platform == "darwin" else "ws"


def digests() -> dict:
    from fbtune import common as C
    C.setup_engine()
    import gkbench
    import uinet
    import <engine package>
    core = Path(<engine package>.__file__).resolve().parent
    lib = Path(os.environ["KERNEL_LIB"])
    return dict(portable=dict(core=tree_digest(core), sdk=tree_digest(Path(gkbench.__file__).resolve().parent),
                              uinet=tree_digest(Path(uinet.__file__).resolve().parent)),
                native={host_kind(): hashlib.sha256(lib.read_bytes()).hexdigest()},
                host=socket.gethostname())


def portable_id(d: dict) -> str:
    return hashlib.sha256(json.dumps(d["portable"], sort_keys=True).encode()).hexdigest()


def check(d: dict | None = None) -> dict:
    d = d or digests()
    pins = json.loads(PINS.read_bytes())
    bad = [k for k, v in d["portable"].items() if pins["portable"].get(k) != v]
    kind = host_kind()
    if pins["native"].get(kind) != d["native"][kind]:
        bad.append("native:" + kind)
    if bad:
        raise SystemExit(f"runtime differs from env/runtime-pins.json: {bad}")
    return d


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "show"
    d = digests()
    if cmd == "check":
        check(d)
        print("runtime matches the pins", portable_id(d)[:16])
    print(json.dumps(d, indent=1))


if __name__ == "__main__":
    sys.exit(main())

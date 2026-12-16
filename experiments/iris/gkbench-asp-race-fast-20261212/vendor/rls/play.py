"""Play a panel with one arm of the two-action search and append a row a game (the ledger format of the policy-RL
study's rl/evalplay.py, so its rl/stats.py compares arms).

    env/run.sh mac rls/play.py --panel dev-hif --arm NAME --ckpt CKPT.pt --out DIR [--cfg params/FILE.json]
        [--set key=value ...] [--kmin K] [--kmax K] [--block B] [--shard I/N] [--offset N] [--limit N]

--cfg is a JSON of rls.search.Cfg fields; --set overrides single fields (JSON values). A panel is looked for in
this repository's panels/ first, then in the policy-RL study's. Rows go to DIR/PANEL.ARM.IofN.jsonl; a rerun skips
the keys already there; the last line printed is ``SHARD-DONE panel arm I/N games=.. refused=..``.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import asdict
from pathlib import Path

REPO = Path(os.environ.get("RLS_REPO") or Path(__file__).resolve().parents[1])
sys.path.insert(0, str(REPO))

from rls import core as C                 # noqa: E402
from rls.core import G                    # noqa: E402
from rls.search import Cfg, Player        # noqa: E402


def panel_units(name):
    for root in (REPO, C.PRL):
        f = root / "panels" / f"{name}.json"
        if f.exists():
            return json.loads(f.read_bytes())["units"]
    raise FileNotFoundError(name)


def in_block(units, block):
    per = {}
    for u in units:
        q = (u["set"], u["question"])
        per[q] = max(per.get(q, 0), u["k"] + 1)
    assert all(v % 4 == 0 for v in per.values()), "a question's deals do not divide into four blocks"
    return [u for u in units if u["k"] // (per[(u["set"], u["question"])] // 4) == block]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--panel", required=True)
    p.add_argument("--arm", required=True)
    p.add_argument("--ckpt", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--cfg", default=None)
    p.add_argument("--set", action="append", default=[])
    p.add_argument("--kmin", type=int, default=0)
    p.add_argument("--kmax", type=int, default=None)
    p.add_argument("--block", type=int, default=None)
    p.add_argument("--shard", default="0/1")
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--offset", type=int, default=0, help="skip this many units of the selection first")
    a = p.parse_args()
    over = {}
    for kv in a.set:
        k, v = kv.split("=", 1)
        over[k] = json.loads(v)
    cfg = Cfg.load(a.cfg if a.cfg else {}, **over)
    ckpt = Path(a.ckpt).resolve(strict=True)
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    i, n = (int(x) for x in a.shard.split("/"))
    units = panel_units(a.panel)
    if a.block is not None:
        units = in_block(units, a.block)
    units = [u for u in units if a.kmin <= u["k"] and (a.kmax is None or u["k"] < a.kmax)][i::n]
    units = units[a.offset:]
    if a.limit:
        units = units[:a.limit]
    path = out / f"{a.panel}.{a.arm}.{i}of{n}.jsonl"
    done = set()
    if path.exists():
        for line in path.read_text().splitlines():
            try:
                done.add(json.loads(line)["key"])
            except Exception:
                pass
    G.setup()
    import torch
    torch.set_num_threads(1)
    player = Player(G.Net(ckpt), cfg)
    extra = dict(model=ckpt.name, cfg=cfg.digest(), mode=cfg.mode)
    if not done:
        (out / f"{a.panel}.{a.arm}.cfg.json").write_text(json.dumps(asdict(cfg), indent=1, sort_keys=True) + "\n")
    n_ok = n_ref = 0
    t_all = time.perf_counter()
    for u in units:
        if u["key"] in done:
            continue
        row = {k: u[k] for k in ("key", "panel", "set", "question", "family", "part", "k", "seed")}
        row["arm"] = a.arm
        c0 = time.process_time()
        try:
            row.update(status="ok", **player.play(u))
            n_ok += 1
        except Exception as e:
            if type(e).__name__ != "NativeUnsupported":
                raise
            row.update(status=f"refused:{str(e)[:160]}")
            n_ref += 1
        row["cpu"] = round(time.process_time() - c0, 3)
        row.update(extra)
        with open(path, "a") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"SHARD-DONE {a.panel} {a.arm} {i}/{n} games={n_ok} refused={n_ref} already={len(done)} "
          f"wall={time.perf_counter() - t_all:.0f}s", flush=True)


if __name__ == "__main__":
    sys.exit(main())

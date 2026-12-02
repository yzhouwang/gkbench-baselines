"""Natural first divergence, paired forced actions, then the released FanBudget."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import multiprocessing
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import intervention as original

PANEL = HERE.parent / "fanbench/panel.json"
REP = HERE.parent / "replication"
PANEL_SHA = "0ce6a9d9d1b939fdfeedde0931b0ca538e50f751eb68952210b4def7c81a490d"


def run_one(job):
    original.BENCH = REP
    original.OUT = HERE / "receipts"
    return original.job(job)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("play", "verify"))
    verify = parser.parse_args().stage == "verify"
    assert original.sha(PANEL) == PANEL_SHA
    questions = original.read(PANEL)["questions"]
    manifest = original.sha(REP / "paired-freeze.json")
    assert len({q["family"] for q in questions}) == 20
    jobs = []
    verified = []
    audit = {(r["arm"], r["id"], r["slot"]): r for r in original.read(REP / "stock-replay.json")["verified"]}
    for q in questions:
        for slot, seed in enumerate(q["seeds"]):
            for arm in ("on", "off"):
                src = REP / "receipts/wall" / arm / q["id"] / f"{slot}.json"
                r = original.read(src)
                assert r["manifest_sha"] == manifest and r["scope_sha256"] == PANEL_SHA
                assert audit[arm, q["id"], slot]["receipt_sha"] == original.sha(src)
                assert (r["seed"], r["arm"], r["id"], r["deal"]) == (seed, arm, q["id"], slot)
            path = HERE / "receipts" / f"{q['id']}-{slot}" / "-1.json"
            if verify or not path.is_file():
                jobs.append((q, slot, -1, verify))
    if verify:
        stock = Path(os.environ["GKMS_ROOT"]) / "GakumasCLI/native/build/libgkmscore.dylib"
        os.environ["GKMSCLIGPU_LIB"] = os.environ["UINET_NATIVE_LIB"] = str(stock)
        assert original.trial.setup() == stock.resolve()
        assert len(jobs) == 60
    with ProcessPoolExecutor(2, mp_context=multiprocessing.get_context("spawn")) as pool:
        for future in as_completed([pool.submit(run_one, j) for j in jobs]):
            result = future.result()
            verified.append(result)
            print(result, flush=True)
    if verify:
        original.write(HERE / "stock-audit.json", dict(records=len(verified), kernel_sha=original.sha(stock),
            suffix_moves=sum(r[2] for r in verified), panel_sha=PANEL_SHA, paired_manifest_sha=manifest))


if __name__ == "__main__":
    main()

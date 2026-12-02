"""Paired hard-budget stress test on the frozen first seed of each new family."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import multiprocessing as mp
import os
from pathlib import Path

from capped import CappedPolicy, HERE, base, run, runner, scorer


def setup_job(job):
    base.HERE, base.STUDY, base.PANEL_SHA = HERE, run.PANEL, run.DIGEST
    base.scorer = scorer
    runner.IsolatedPolicy = CappedPolicy
    return base.play(job)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("arm", choices=("fan", "draw"))
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--limit-families", type=int)
    ap.add_argument("--smoke", action="store_true")
    args = ap.parse_args()
    qrows = base.read(run.PANEL)["questions"]
    output = HERE
    if args.smoke:
        output = HERE / "smoke"
        output.mkdir(exist_ok=True)
        qrows = [base.read(run.PREV / "calibrated/panel.json")["questions"][0]]
    assert runner.sha(run.PANEL) == run.DIGEST
    sources = [HERE / n for n in ("design.md", "capped.py", "play_cap.py")]
    sources += [run.PANEL, run.HERE / "run.py", run.HERE / "env.sh", runner.HERE / "runner.py",
                run.PREV / "bench/play.py", run.ROOT / "gkbench-baselines-release/algorithms/ghl_fan_budget.py"]
    if args.arm == "draw":
        sources += [HERE.parent / "model/draw_policy.py", HERE.parent / "model/draw-model.json",
                    run.PREV / "fan/fan_price.py"]
    manifest = {str(p.relative_to(run.ROOT)): runner.sha(p) for p in sources}
    manifest["engine"] = runner.sha(Path(os.environ["GKMSCLIGPU_LIB"]))
    manifest["uinet"] = runner.sha(Path(os.environ["GKMS_UINET_MODEL"]))
    sealed = output / f"{args.arm}-freeze.json"
    if sealed.exists():
        assert base.read(sealed) == manifest
    else:
        runner.write(sealed, manifest)
    jobs = []
    dest = output / "receipts"
    for q in qrows[:args.limit_families]:
        if not (dest / "wall" / args.arm / q["id"] / "0.json").exists():
            jobs.append(((q, 0, args.arm, "wall", 2, dest), runner.sha(sealed)))
    with ProcessPoolExecutor(args.workers, mp_context=mp.get_context("spawn")) as pool:
        for f in as_completed([pool.submit(setup_job, job) for job in jobs]):
            result = f.result()
            if result[-1] != "done":
                raise RuntimeError(result)
            print(*result, flush=True)


if __name__ == "__main__":
    main()

"""Run the frozen search policy in a private module with the one larger world budget."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
from importlib.util import module_from_spec,spec_from_file_location
import multiprocessing as mp
from pathlib import Path
import os
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/"replication"))
import play_rep as rep
from play_rep import orig


def make_player(arm,threads):
    # One dedicated policy process per game. Load the source under a fresh module
    # name so the original module used by the 16-world arms is never modified.
    spec=spec_from_file_location("info_budget_30",ROOT/"penalty_policy.py")
    mod=module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.WORLDS==16 and mod.TRANSITIONS==10000
    mod.WORLDS=30

    class ThirtyWorldOn(mod.PenaltyOn):
        name="gnrpa-recycle-on-30"

    class ThirtyWorldOff(mod.PenaltyOff):
        name="gnrpa-recycle-off-30"

    if arm=="on30":
        return ThirtyWorldOn(threads=threads)
    if arm=="off30":
        return ThirtyWorldOff(threads=threads)
    raise ValueError(arm)


class Monitor(orig.Metered):
    def __init__(self,arm,threads):
        self.policy=make_player(arm,threads)


def score_process(chan,arm,threads):
    orig.runner.MeteredBaseline=lambda threads:Monitor(arm,threads)
    orig.ORIGINAL_SCORER(chan,arm,threads)


def run(job):
    orig.HERE=HERE
    orig.STUDY=rep.PANEL
    orig.PANEL_SHA=rep.PANEL_SHA
    orig.runner.study=rep.proposal
    orig.scorer=score_process
    return orig.play(job)


def freeze():
    assert orig.runner.sha(rep.PANEL)==rep.PANEL_SHA
    f=ROOT/"operator-freeze.json"
    for name,digest in orig.read(f).items():assert orig.runner.sha(ROOT/name)==digest
    required=[HERE/"design.md",Path(__file__),ROOT/"bench/challenger-freeze.json",
              ROOT/"bench/operator_env.sh",ROOT/"bench/play.py",ROOT/"replication/play_rep.py",f,rep.PANEL]
    refs={os.path.relpath(x,HERE):orig.runner.sha(x) for x in required}
    # Cross-check the accelerated engine and network used in the primary study.
    upstream=orig.read(ROOT/"bench/challenger-freeze.json")
    assert orig.runner.sha(Path(os.environ["GKMSCLIGPU_LIB"]))==upstream["benchmark_kernel_sha"]
    assert orig.runner.sha(Path(os.environ["GKMS_UINET_MODEL"]))==upstream["onnx_sha"]
    refs.update(kernel=upstream["benchmark_kernel_sha"],network=upstream["onnx_sha"])
    dst=HERE/"freeze.json"
    if dst.exists() and orig.read(dst)!=refs:raise ValueError("30-world experiment drift")
    orig.runner.write(dst,refs)
    return orig.runner.sha(dst)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--arm",choices=["on30","off30","seal-only"],required=True)
    p.add_argument("--workers",type=int,default=2)
    opts=p.parse_args();mf=freeze()
    if opts.arm=="seal-only":
        print(mf);return
    dst=HERE/"receipts";jobs=[]
    for j in range(3):
        for q in rep.proposal()["questions"]:
            if not(dst/"wall"/opts.arm/q["id"]/f"{j}.json").exists() and not (HERE/"errors"/opts.arm/q["id"]/f"{j}.json").exists():
                jobs.append(((q,j,opts.arm,"wall",2,dst),mf))
    with ProcessPoolExecutor(opts.workers,mp_context=mp.get_context("spawn")) as pool:
        for f in as_completed([pool.submit(run,j) for j in jobs]):print(*f.result(),flush=True)


if __name__=="__main__":main()

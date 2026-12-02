"""Exact, fixed first-study controllers operating on the separately sealed 60-deal panel."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
import multiprocessing as mp
from pathlib import Path
import os
import sys

HERE=Path(__file__).resolve().parent
BENCH=HERE.parent/"bench"
sys.path.insert(0,str(BENCH))
import play as orig

PANEL=HERE.parent/"fanbench/panel.json"
PANEL_SHA="0ce6a9d9d1b939fdfeedde0931b0ca538e50f751eb68952210b4def7c81a490d"


def proposal():
    assert orig.runner.sha(PANEL)==PANEL_SHA
    p=orig.read(PANEL)
    return dict(**p,wall_seconds_per_move=10.0,logical_limit_per_move=0)


def run(job):
    orig.HERE=HERE;orig.STUDY=PANEL;orig.PANEL_SHA=PANEL_SHA
    orig.runner.study=proposal
    return orig.play(job)


def freeze(phase):
    panel=proposal()
    qs=panel["questions"]
    assert len({q["family"] for q in qs})==20
    families={q["family"] for q in qs}
    primary=orig.read(BENCH/"panel.json")["questions"]
    assert not families & {q["family"] for q in primary}
    assert not {s for q in qs for s in q["seeds"]} & {s for q in primary for s in q["seeds"]}
    assert len({s for q in qs for s in q["seeds"]})==60
    files=[HERE/"design.md",Path(__file__),PANEL,BENCH/"play.py",HERE.parent/"operator-freeze.json",
           BENCH/"env.sh",BENCH/"operator_env.sh",BENCH/"baseline-freeze.json",BENCH/"challenger-freeze.json"]
    upstream=orig.read(HERE.parent/"operator-freeze.json")
    for name,sha in upstream.items():
        assert orig.runner.sha(HERE.parent/name)==sha
    refs={os.path.relpath(p,HERE):orig.runner.sha(p) for p in files}
    refs.update(kernel=orig.runner.sha(Path(os.environ["GKMSCLIGPU_LIB"])),
                onnx=orig.runner.sha(Path(os.environ["GKMS_UINET_MODEL"])))
    dst=HERE/(phase+"-freeze.json")
    if dst.exists() and orig.read(dst)!=refs:raise ValueError("Frozen replication source drift")
    orig.runner.write(dst,refs)
    return orig.runner.sha(dst)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--phase",choices=["fan","paired"],required=True)
    parser.add_argument("--workers",type=int,default=2)
    opt=parser.parse_args();mf=freeze(opt.phase)
    arms=["fan"] if opt.phase=="fan" else ["off","on"]
    qs=proposal()["questions"];dst=HERE/"receipts";jobs=[]
    for slot in range(3):
        for i,q in enumerate(qs):
            for arm in (arms if (slot+i)%2==0 else reversed(arms)):
                if not (dst/"wall"/arm/q["id"]/f"{slot}.json").exists() and not (HERE/"errors"/arm/q["id"]/f"{slot}.json").exists():
                    jobs.append(((q,slot,arm,"wall",2,dst),mf))
    with ProcessPoolExecutor(opt.workers,mp_context=mp.get_context("spawn")) as pool:
        for f in as_completed([pool.submit(run,j) for j in jobs]):
            print(*f.result(),flush=True)


if __name__=="__main__":main()

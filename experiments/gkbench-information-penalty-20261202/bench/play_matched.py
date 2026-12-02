"""Run a pre-frozen fourth policy if algorithm development justified it."""
from concurrent.futures import ProcessPoolExecutor,as_completed
import multiprocessing as mp
from pathlib import Path
import argparse

import play as study


class MatchedPlayer(study.Metered):
    def __init__(self,arm,threads):
        if arm!="matched":
            raise ValueError(arm)
        from penalty_policy import PenaltyOffMatched
        self.policy=PenaltyOffMatched(threads=threads)


def matched_scorer(channel,arm,threads):
    study.runner.MeteredBaseline=lambda threads:MatchedPlayer(arm,threads)
    study.ORIGINAL_SCORER(channel,arm,threads)


def run(job):
    study.scorer=matched_scorer
    return study.play(job)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--workers",type=int,default=2)
    args=parser.parse_args()
    common=study.freeze(["on","off"])
    additional={"challenger_manifest":common,"matched_program":study.runner.sha(Path(__file__)),
                "protocol":study.runner.sha(study.HERE/"matched-design.md")}
    mf=study.HERE/"matched-freeze.json"
    if mf.exists() and study.read(mf)!=additional:
        raise ValueError("Matched source drift")
    study.runner.write(mf,additional)
    dst=study.HERE/"receipts"; jobs=[]
    for s in range(2):
        for q in study.read(study.STUDY)["questions"]:
            if not (dst/"wall"/"matched"/q["id"]/f"{s}.json").exists():
                jobs.append(((q,s,"matched","wall",2,dst),study.runner.sha(mf)))
    with ProcessPoolExecutor(args.workers,mp_context=mp.get_context("spawn")) as pool:
        for f in as_completed([pool.submit(run,j) for j in jobs]):print(*f.result(),flush=True)


if __name__=="__main__":main()

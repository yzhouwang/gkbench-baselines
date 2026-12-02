"""Price all first free actions on the preselected public openings with the same UINet tail."""
import hashlib
import json
from pathlib import Path
import random
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/"gkbench-context-draw-20261202/menu"))
import study
from gkbench.referee import Referee
from batch_rollout import many
from conditional import Plain, battle_view, view


def measure():
    learner=study.setup()
    questions=study.read(HERE.parent/"fullgames/selection.json")["alltypes"]
    for d in questions:
        q=d["q"]
        ref=Referee(study.config(q),d["seed"])
        forced=[]
        while not ref.finished and len(ref.legal())==1:
            forced.append(ref.legal()[0])
            ref.step(forced[-1])
        obs=ref.obs()
        legal=[tuple(a) for a in obs['legal']]
        assert len(legal)>1
        worlds=[ref.battle.session.clone()]+[ref.sample_world(random.Random(f"gkbench-2b-opening-20261202/{q}/{i}")) for i in range(8)]
        assert all(view(battle_view(w,obs))==obs for w in worlds)
        scores=many(worlds,obs,[Plain(a) for a in legal],learner)
        orig=study.read(ROOT/"gkbench-context-draw-20261202/greedy/receipts"/q/"0.json")
        action=tuple(orig["moves"][len(forced)]["action"])
        assert scores[legal.index(action)][0]==orig["score"]
        study.write(HERE/"rows"/(q+".json"),dict(**d,index=len(forced),legal=legal,uinet=action,scores=scores))
        print(q,flush=True)


if __name__=="__main__": measure()

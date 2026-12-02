"""Profile one development game, also check simulated UI against judge after unmasked legal steps."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import sys
import time
from types import SimpleNamespace

HERE=Path(__file__).resolve().parent
WS=HERE.parents[1]
sys.path.insert(0,str(HERE.parent/'learn'))
sys.path.insert(0,str(WS/'gkbench-p3-full-20261201'))
from gkbench import engine
from gkbench.referee import Referee
from public_policy import PublicPolicy
from conditional import ConditionalPlanner, battle_view, view


def main():
    engine.setup()
    from npc_runtime import install
    install()
    panel=json.loads((WS/'gkbench-six-20261201/bench/panel.json').read_text())
    q=panel['questions'][0]
    cfg=json.loads((WS/'gkbench-p3-full-20261201/questions'/(q['id']+'.json')).read_text())
    r=Referee(cfg,3010902); policy=ConditionalPlanner(PublicPolicy(mode='old',threads=1));policy.begin(None)
    events=[]; total=Counter(); matches=0
    while not r.finished and r.decisions<9:
        obs=r.obs()
        session=r.battle.session.clone()
        b=battle_view(session,obs)
        assert obs==view(b)
        ctx=SimpleNamespace(obs=obs,worlds=lambda n:[r.sample_world(random.Random('scrub'))],deadline=time.monotonic()+10)
        decision=policy.decide(ctx); a=decision.action
        r.step(a); b.step(a)
        if not r.finished: assert r.obs()==view(b)
        matches+=1; total.update(decision.meta)
        events.append(dict(step=r.decisions,action=a,meta=decision.meta))
        print(r.decisions,a,decision.meta,flush=True)
    data=dict(question=q['id'],ui_matches=matches,stats=dict(total),events=events)
    (HERE/'development-profile.json').write_text(json.dumps(data,indent=2)+'\n')

if __name__=='__main__':main()

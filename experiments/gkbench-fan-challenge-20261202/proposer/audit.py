"""Training-only public counterfactual at the first differing action of each primary seed-0 game."""
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import get_context
from pathlib import Path
from time import monotonic

from challenger import HERE, WORK
SIX = WORK / 'gkbench-six-20261201'
sys.path[:0] = [str(SIX/'fairjudge'),str(WORK/'gkbench-public-continuation-20261202/learn'),
                str(WORK/'gkbench-public-continuation-20261202/planner')]
import fairjudge
from batch_rollout import many
from conditional import Plain
from public_policy import PublicPolicy

_REUSE={}
def run(job):
    qid,deck=job
    fairjudge.setup(threads=2)
    new=json.loads((HERE/'receipts/wall/proposal'/qid/'0.json').read_bytes())
    old=json.loads((SIX/'headroom/receipts/primary/wall/A-fan_budget'/qid/'0.json').read_bytes())
    i=next((i for i,(a,b) in enumerate(zip(old['moves'],new['moves'])) if a['action']!=b['action']),None)
    if i is None: return
    old_move,new_move=old['moves'][i],new['moves'][i]
    roots=[tuple(old_move['action']),tuple(new_move['action'])]
    bank=int(old_move['metrics']['final_credit'])
    ref=fairjudge.rebuild(old,i)
    key=f'primary/{qid}/0/{i}'
    if 'net' not in _REUSE: _REUSE['net']=PublicPolicy('old',threads=1)
    # Independent domains for fast-screen ranking and the target executable FanBudget value.
    def fresh(j,domain):
        return fairjudge.sampled_deck(ref,key,j,domain)
    judge=[fairjudge.continue_game(fresh(deck,'proposer-audit-fan-v1'),old,a,bank) for a in roots]
    result=dict(question=qid,turn=i,deck=deck,roots=roots,fan_scores=[v['score'] for v in judge],
                cpu_fan=sum(v['cpu'] for v in judge))
    if deck == 0:
        worlds=[fresh(j,'proposer-audit-uinet-v1').battle.session for j in range(8)]
        start=monotonic()
        result['policy_scores']=many(worlds,ref.obs(),[Plain(a) for a in roots],_REUSE['net'],Counter())
        result['wall_uinet']=monotonic()-start
    path=HERE/'audit'/qid/f'{deck}.json'
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_text(json.dumps(result))
    print(qid,deck,flush=True)
if __name__=='__main__':
    qs=json.loads((SIX/'bench/panel.json').read_bytes())['questions']
    with ProcessPoolExecutor(max_workers=2,mp_context=get_context('spawn')) as pool:
        futures=[pool.submit(run,(q['id'],deck)) for deck in range(4) for q in qs
                 if not (HERE/'audit'/q['id']/f'{deck}.json').exists()]
        for f in as_completed(futures): f.result()

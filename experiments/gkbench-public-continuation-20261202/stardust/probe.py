"""Prospective within-card diagnostic of playing Stardust now or deferring with a public tail."""
import hashlib
import json
from pathlib import Path
import sys
from concurrent.futures import ProcessPoolExecutor,as_completed

HERE=Path(__file__).resolve().parent
WS=HERE.parents[1]
SRC=HERE.parent/'gaps'
sys.path.insert(0,str(SRC))
import run as gap
from gap_panel import read
from fairjudge import rebuild,sampled_deck
import fairjudge as fj
import order_audit
from gkbench.referee import Referee
from gkbench import engine
CARD='p_card-02-men-3_004'
def digest(s):return hashlib.sha256(s.encode()).hexdigest()
def predeclare():
    from importlib.util import spec_from_file_location,module_from_spec
    path=WS/'gkbench-p4-20261201/reveal/bench/prepare.py'
    spec=spec_from_file_location('known_families',path);mod=module_from_spec(spec);spec.loader.exec_module(mod)
    bank=WS/'gkbench-p3-full-20261201'
    catalog=[q for q in read(bank/'plan.json')['questions'] if q['kind']!='lesson']
    families=mod.families(catalog)
    training={x[1] for x in read(HERE.parent/'learn/plan.json')['train']}
    by={}
    for q in sorted(catalog,key=lambda q:digest('pub-continuation-stardust-exam-1/'+q['id'])):
        loc=bank/'questions'/(q['id']+'.json')
        fam=families[q['id']]
        if q['collection']!='hif' or fam in training or fam in by or CARD not in loc.read_text():continue
        by[fam]=dict(id=q['id'],family=fam,seed=1+int(digest('public-stardust-play-v1/'+q['id'])[:12],16)%(2**31-2))
        if len(by)==6:break
    doc=dict(card=CARD,questions=list(by.values()),protocol='First and last available decision on distinct turns of a new old-UINet trajectory where Stardust and a different action are legal. Pick best Stardust copy and best defer action on 4 common decks; score both on 8 independent conditional decks using the identical frozen old policy afterwards. Deferred Stardust remains playable later. Report all preselected families, incl. no second turn. These are natural early/late opportunities, not causal effects of elapsed turns. Excludes all fitting families. No results used for selection.')
    dest=HERE/'panel.json'
    if dest.exists():assert read(dest)==doc
    else:dest.write_text(json.dumps(doc,indent=2)+'\n')
    return doc['questions']
def sample(q):
    gap.setup('old')
    pol=gap.POLICIES['old']
    loc=WS/'gkbench-p3-full-20261201/questions'/(q['id']+'.json')
    ref=Referee(read(loc),q['seed']);moves=[];occasions=[]
    while not ref.finished:
        obs=ref.obs(); legal=list(map(tuple,obs['legal']))
        target=[a for a in legal if a[0]=='play' and gap.semantic(obs,a)==CARD]
        if target and len(target)<len(legal):occasions.append((ref.decisions,obs['exam']['turn']))
        a=pol.act(obs);moves.append(dict(action=a));ref.step(a)
    doc=dict(**q,moves=moves,score=ref.score)
    d=HERE/'rows';d.mkdir(exist_ok=True)
    receipt=d/(q['id']+'-source.json');receipt.write_text(json.dumps(doc)+'\n')
    indices=[('first',occasions[0])] if occasions else []
    if len(occasions)>1 and occasions[-1][1]>occasions[0][1]:indices.append(('last',occasions[-1]))
    flags=order_audit.audit_game(str(receipt),{v[0] for _,v in indices},'gkstardust-1/'+q['id']) if indices else {}
    cases=[]
    for phase,(step,turn) in indices:
        ref=rebuild(doc,step);obs=ref.obs();ranked=pol.rank(obs); key=f"{q['id']}.{step}"
        target=[a for a in ranked if a[0]=='play' and gap.semantic(obs,a)==CARD]
        fj._PINS={key:[(c['number'],c['end']) for c in flags[step]['cards'] if c['pinned']]}
        rows=[];cache={}
        for domain,n in [('fit',4),('test',8)]:
            for j in range(n):
                w=sampled_deck(ref,key,j,'stardust-probe-v1/'+domain)
                vals=[]
                for act in ranked:
                    v=gap.take_action(w.battle.clone(),step,act,pol,cache)
                    vals.append(v['score'])
                rows.append(dict(domain=domain,j=j,scores=vals))
        cases.append(dict(stage=phase,step=step,turn=turn,remaining=obs['exam']['limit']-turn+1,
                 ranked=ranked,target=[ranked.index(a) for a in target],action_names=[gap.semantic(obs,a) for a in ranked],rows=rows,obs=obs))
    (d/(q['id']+'.json')).write_text(json.dumps(dict(**q,total_opportunities=len(occasions),cases=cases),ensure_ascii=False)+'\n')
    return(q['id'],len(cases))
if __name__=='__main__':
    cases=predeclare()
    with ProcessPoolExecutor(max_workers=2) as pool:
        for f in as_completed([pool.submit(sample,q) for q in cases]):print(f.result(),flush=True)

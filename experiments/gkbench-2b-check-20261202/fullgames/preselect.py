from common import *
from ghl_policies import GHLBridge
def main():
    setup()
    bridge = GHLBridge()
    questions = read(PANEL)['questions']
    order = ['hajime','hif','nia','idolroad','u-yzhouwang-723768']
    wanted = [['PLAN3','PLAN2'],['PLAN1','PLAN3'],['PLAN2','PLAN3'],['PLAN1','PLAN3'],['PLAN2','PLAN2']]
    cover = []
    for q in questions:
        ref = referee(q, 0)
        rec = dict(id=q['id'],collection=q['collection'],plan=q['plan'])
        try:
            bridge.request(op='preflight',policy='model',loadout=ref.loadout_public)
            p = bridge.request(op='model_prompt',obs=ref.obs(), loadout=ref.loadout_public)
            assert len(p['options'])==len(ref.legal())
            rec['opening']='ok'
        except ValueError as e:
            rec['opening']=str(e)
        cover.append(rec)
    bridge.close()
    def job(q,slot):
        return dict(q=q['id'],slot=slot,seed=q['seeds'][slot],plan=q['plan'],collection=q['collection'])
    old=[]
    new=[]
    for col, plans in zip(order,wanted):
        group=[q for q in questions if q['collection']==col]
        elig=[q for q in group if any(r['id']==q['id'] and r['opening']=='ok' for r in cover)]
        if elig:
            old += [job(elig[0],0), job(elig[min(1,len(elig)-1)],int(len(elig)==1))]
        used=set()
        for plan in plans:
            q=next(q for q in group if q['plan']==plan and q['id'] not in used)
            used.add(q['id'])
            new.append(job(q,0))
    manifest=dict(panel_sha=digest(PANEL),selector_sha=digest(Path(__file__)),legacy_bridge_sha=digest(OLD/'ghl_logic_bridge.mjs'),eligibility=cover,legacy=old,alltypes=new)
    path=HERE/'selection.json'
    if path.exists(): assert read(path)==manifest
    else: write(path,manifest)
    print('eligible',[(r['collection'],r['id']) for r in cover if r['opening']=='ok'])
    print('legacy/full',len(old),len(new))
if __name__=='__main__': main()

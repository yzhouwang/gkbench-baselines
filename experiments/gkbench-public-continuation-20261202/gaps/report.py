"""Use discovery decks to nominate a policy and report its realized value on new paired decks."""
from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path
from statistics import fmean
import numpy as np
from gap_panel import HERE,read

def key(action):return json.dumps(action,separators=(',',':'))
def rank_score(xs):return fmean(math.log1p(x) for x in xs)
def sub_score(a,b):return rank_score(a)-rank_score(b)
def scores(doc,domain,action,field='score'):
    return [r['scores'][action][field] for r in doc['rows'] if r['domain']==domain]

def intervals(by_state):
    # Keep early/late screens together in each sampled family; resample paired decks within each screen.
    by=defaultdict(lambda:defaultdict(list))
    for x in by_state:by[x['specialty']][x['family']].append(x['logs'])
    rng=np.random.default_rng(33029)
    if not all(len(f)==2 and all(len(s)==2 and all(len(ds)==8 for ds in s) for s in f.values()) for f in by.values()):
        return None
    data=np.array([list(v.values()) for v in by.values()])
    fi=rng.integers(2,size=(10000,len(by),2,1,1))
    fixed=np.take_along_axis(data[None],fi,axis=2)
    di=rng.integers(8,size=fixed.shape)
    draws=np.take_along_axis(fixed,di,axis=4).mean(axis=(1,2,3,4))
    return (100*np.expm1(np.quantile(draws,[.025,.975]))).tolist()

def main():
    families=read(HERE/'panel.json');out=[];detail=[];diagnostic=Counter();aux=[]
    for case in families['states']:
        tag=f"{case['id']}.{case['slot']}.{case['index']}"
        old,new,plan=[read(HERE/'rows'/which/(tag+'.json')) for which in ('old','new','plans')]
        x=old['meta'];assert all(m['meta']['public_fingerprint']==x['public_fingerprint'] for m in [new,plan])
        for z in (new,plan):assert [(r['deck'],r['j'],r['domain']) for r in z['rows']]==[(r['deck'],r['j'],r['domain']) for r in old['rows']]
        assert len({r['deck'] for r in old['rows']})==12
        rank=[key(a) for a in x['rank']];menu=[key(a) for a in x['menu']]
        def best(menu):return max(menu,key=lambda k:rank_score(scores(old,'select',k)))
        winner=best(rank); top=best(rank[:2]); archive=key(x['actual']); fit_menu=best(menu); setup=key(x['setup'])
        def record(name,src1,a,src0,b,other='score'):
            val1=scores(src1,'test',a);val0=scores(src0,'test',b,other); pairs=list(zip(val1,val0));pos=[math.log(i/j) for i,j in pairs if min(i,j)>0]
            out.append(dict(tag=tag,specialty=x['specialty'],family=x['family'],name=name,logs=pos,
                            wins=sum(i>j for i,j in pairs),ties=sum(i==j for i,j in pairs),losses=sum(i<j for i,j in pairs),
                            diff=fmean(i-j for i,j in pairs),zero=8-len(pos)))
        record('all_vs_top2',old,winner,old,top)
        record('rerank_vs_fan_menu',old,fit_menu,old,archive)
        record('learned_forced_root',new,setup,old,setup)
        tail_wins=sub_score(scores(new,'select',setup),scores(old,'select',setup))>0
        record('select_tail',new if tail_wins else old,setup,old,setup)
        diagnostic.update(screens=1,legal_roots=len(rank),resource_screens=x['resource'],outside_top2=winner not in rank[:2],
                          fan_reranks=fit_menu!=archive,tail_switches=tail_wins,order_flagged=x['flagged'],pinned_cases=bool(x['pinned']))
        options=plan['meta']['plans']; selected=None; gain=0
        for i,p in enumerate(options):
            pi=str(i); act=key(p['root'])
            for r in plan['rows']:
                if 'plain_check' in r['scores'][pi]:
                    assert r['scores'][pi]['plain_check']==scores(old,r['domain'],act)[0],(tag,act,r['domain'])
            gap=sub_score(scores(plan,'select',pi),scores(old,'select',act))
            if gap>gain:selected=pi;gain=gap
        if selected is not None:
            act=key(options[int(selected)]['root'])
            record('conditional_vs_plain',plan,selected,old,act)
            record('conditional_vs_fixed',plan,selected,plan,selected,'fixed_response')
            diagnostic['selected_plans']+=1
            for r in plan['rows']:
                if r['domain']=='test':
                    ev=r['scores'][selected]['events']
                    for k in ['option_hits','option_opportunities','post_draw_hits','post_draw_opportunities','unseen_hand_hits']:
                        diagnostic[k]+=int(ev.get(k,0))
        else:
            record('conditional_vs_plain',old,setup,old,setup)
            record('conditional_vs_fixed',old,setup,old,setup)
        star=[i for i,a in enumerate(rank) if x['names'][a]=='p_card-02-men-3_004']
        fs=[r['scores'][setup]['first_follow'] for r in old['rows'] if r['domain']=='test'];fs=[v for v in fs if v]
        aux.append(dict(tag=tag,resource=x['resource'],fixed_root=setup,setup_name=x['names'][setup],
                        test_postsetup_public_hands=len({tuple(v[0]) for v in fs}),test_postsetup_followup_actions=len({v[1] for v in fs}),
                        old_direct_choice=rank[0],archived_fan_action=archive,root_winner=winner,root_top2=top,
                        root_menu_rerank=fit_menu,selected_contingent_plan=selected,stardust_ranks=star))
    assert len(out)==6*24
    summary={}
    for metric in sorted({r['name'] for r in out}):
        rows=[r for r in out if r['name']==metric]; logs=[l for r in rows for l in r['logs']]
        assert all(len(r['logs'])>0 for r in rows)
        summary[metric]=dict(pct=100*math.expm1(fmean(logs)),ci=intervals(rows),positive=len(logs),delta=fmean(r['diff'] for r in rows),wtl=[sum(r[k] for r in rows) for k in ('wins','ties','losses')])
        for r in rows:
            detail.append(dict(metric=metric,tag=r['tag'],family=r['family'],pct=100*math.expm1(fmean(r['logs'])),score_difference=r['diff'],wins=r['wins'],ties=r['ties'],losses=r['losses']))
    with (HERE/'per-screen.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(detail[0]));w.writeheader();w.writerows(detail)
    (HERE/'summary.json').write_text(json.dumps(dict(summary=summary,diagnostics=diagnostic,screens=aux),ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(dict(summary=summary,diagnostics=diagnostic)))
if __name__=='__main__':main()

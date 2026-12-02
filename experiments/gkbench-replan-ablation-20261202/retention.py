"""Exploratory three-candidate union, after observing the 7 menu changes in the fixed study.

For every action, reuse its four paired public-policy rollouts exactly. A separate
timing run measures the real three-action cost, and reconstructs its choices.
"""
import argparse
import csv
import json
import math
from collections import Counter
from pathlib import Path
import statistics
import time

import numpy as np

from report import HERE, read, bootstrap, pct


def union_choice(d):
    if d["status"]!="decision":
        return None
    m,n=d["metrics"]["B"],d["metrics"]["C"]
    assert (m["completed_blocks"],n["completed_blocks"])==(2,2)
    if not m["menu_changed"]:
        assert d["actions"]["B"]==d["actions"]["C"]
        return d["actions"]["C"]
    assert m["menu"][0]==n["menu"][0] and m["menu"][1] not in n["menu"]
    if abs(m["total_log1p"][0]-n["total_log1p"][0])>1e-10:
        raise ValueError("The common action has different returns on supposedly identical worlds")
    scores=[*n["total_log1p"],m["total_log1p"][1]]
    menu=[*n["menu"],m["menu"][1]]
    choice=menu[max(range(3),key=scores.__getitem__)]
    assert choice in [d["actions"]["B"],d["actions"]["C"]]
    return choice


def decide_timed(case,d,extended,net):
    import controllers as k
    import referee_trial as trial
    ref=trial.at_branch(case,d)
    obs=ref.obs()
    # Match the frozen B/C timers, which also start with a supplied public sample.
    supplied=trial.scrub(ref,obs)
    start,cpu=time.monotonic(),time.process_time()
    end=start+9.75
    ranked=net.rank(obs)
    hint=tuple(d["hint"])
    menu=list(ranked[:2])
    if extended: menu.append(hint)
    assert hint not in ranked[:2] and hint in ranked
    canonical=k.canonical_world(supplied.clone(),k.decision_seed(obs))
    stream=k.world_stream(canonical,obs,k.SELECTION_DOMAIN,4)
    totals=[0.]*len(menu);stats=Counter();cache={}
    completed=0
    try:
        for _ in range(2):
            k.check(end)
            scores=k.many([next(stream),next(stream)],obs,[k.Plain(a) for a in menu],net,stats=stats,deadline=end,cache=cache)
            k.check(end)
            for j,v in enumerate(scores):
                assert len(v)==2
                totals[j]+=sum(math.log1p(s) for s in v)
            completed+=1
    except k.Expired:
        pass
    winner=list(menu[max(range(len(menu)),key=totals.__getitem__)])
    return dict(winner=winner,totals=totals,completed=completed,cpu=time.process_time()-cpu,wall=time.monotonic()-start,
                network_evaluations=stats['policy_evaluations'],moves=stats['rollout_steps'])


def timing():
    import controllers
    import referee_trial as trial
    trial.setup()
    net=controllers.create_policy(2)
    output=[]
    for idx,p in enumerate(sorted((HERE/"decisions").glob("*.json"))):
        d=read(p)
        if d["status"]!="decision" or not d["metrics"]["B"]["menu_changed"]:continue
        case=read(HERE/"cases"/p.name)
        row={"key":d["key"],"order":(["C","D"] if len(output)%2==0 else ["D","C"])}
        for which in row["order"]:
            row[which]=decide_timed(case,d,which=="D",net)
            expected=union_choice(d) if which=="D" else d["actions"]["C"]
            row[which]["same_returned_action"]=row[which]["winner"]==expected
            if row[which]["completed"]==2:
                assert row[which]["same_returned_action"]
                prior=d["metrics"]["C"]["total_log1p"]
                if which=="D":prior=prior+[d["metrics"]["B"]["total_log1p"][1]]
                assert np.allclose(row[which]["totals"],prior,atol=1e-9,rtol=0)
        output.append(row)
    (HERE/"retention-timing.json").write_text(json.dumps(output,indent=2)+"\n")


def summarize():
    panel=read(HERE/"panel.json")
    questions=panel["questions"]
    cols=list(dict.fromkeys(q["collection"] for q in questions))
    values={split:[] for split in ("natural","conditional")}
    examples=[]
    common,extra,changed=0,0,0
    for c in cols:
        by_split={split:[] for split in values}
        for q in (q for q in questions if q["collection"]==c):
            family_vals={split:[] for split in values}
            for slot in range(4):
                key=f"{q['id']}-{slot}"
                d=read(HERE/"decisions"/(key+".json"))
                union=union_choice(d)
                ac=d["actions"]
                diff=bool(ac and union!=ac["C"])
                if d['status']=='decision':
                    common+=1
                    if d['metrics']['B']['menu_changed']:
                        extra+=1
                        examples.append(dict(key=key,changes_B=d['actions']['B']!=ac['C'],changes_D=diff,
                            chosen_D=union,top1=d['metrics']['C']['menu'][0],top2=d['metrics']['C']['menu'][1],hint=d['hint'],
                            totals=[*d['metrics']['C']['total_log1p'],d['metrics']['B']['total_log1p'][1]]))
                changed+=int(diff)
                for split,indices in (("natural",[-1]),("conditional",list(range(8)))):
                    diffs=[0.]*len(indices)
                    if diff:
                        assert union==ac["B"]
                        diffs=[]
                        for i in indices:
                            t=read(HERE/"terminals"/key/f"{i}.json")["scores"]
                            diffs.append(math.log1p(t["B"])-math.log1p(t["C"]))
                    family_vals[split].append(diffs)
            for split in values:by_split[split].append(family_vals[split])
        for split in values:values[split].append(by_split[split])
    result=dict(exploratory=True,screens=common,extended_menus=extra,changed_against_top_two=changed,details=examples)
    for split,v in values.items():
        x=np.array(v)
        result[split]=dict(pct=pct(x.mean()),interval=bootstrap(x),wtl=[int((x>0).sum()),int((x==0).sum()),int((x<0).sum())])
    (HERE/"retention.json").write_text(json.dumps(result,indent=2)+"\n")
    print(result["extended_menus"],result["changed_against_top_two"],result["natural"],result["conditional"])


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("stage",choices=["timing","summarize"])
    if ap.parse_args().stage=="timing":timing()
    else:summarize()

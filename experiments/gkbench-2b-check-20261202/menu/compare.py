"""Compare 2B proposer alone and at FanBudget's actual shortlist width on frozen screens."""
import argparse
import importlib.util
import json
import math
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[1] / "gkbench-context-draw-20261202/menu"
sys.path[:0] = [str(HERE.parent), str(STUDY)]
import public_2b
import study

stats_spec = importlib.util.spec_from_file_location("menu_stats", STUDY/"report.py")
stats = importlib.util.module_from_spec(stats_spec)
stats_spec.loader.exec_module(stats)


def prepare():
    study.setup()
    pairs=[]
    for case in study.read(STUDY/"panel.json")["screens"]:
        ref = study.rebuild(case)
        payload = public_2b.prompt(ref.obs(), ref.loadout_public)
        actions = ref.obs()["legal"]
        assert len(payload["options"]) == len(actions)
        pairs.append(dict(case=case, legal=actions, prompt=payload))
    study.write(HERE/"prompts.json",pairs)


def run():
    rows = study.read(HERE/"prompts.json")
    api = public_2b.client()
    out = HERE/public_2b.MODEL
    for i,item in enumerate(rows):
        path = out/(item["case"]["public_sha"]+".json")
        if path.exists():continue
        picked, meta = api.ask(item["prompt"])
        probs=meta["probabilities"]
        assert set(probs)==set(str(i+1) for i in range(len(item["legal"])))
        ordered=sorted(probs, key=lambda k:(k!=picked,-probs[k],int(k)))
        study.write(path, dict(model=api.model,metadata=meta,order=[item["legal"][int(k)-1] for k in ordered],public_sha=item["case"]["public_sha"]))
        print(i+1, len(rows), flush=True)


def report():
    cases=study.read(STUDY/"panel.json")["screens"]
    data=[]; changed=0; outside=0
    for s in cases:
        base=study.read(STUDY/"rows"/(s["public_sha"]+".json"))
        response=study.read(HERE/public_2b.MODEL/(s["public_sha"]+".json"))
        assert response["model"]==public_2b.MODEL and response["public_sha"]==s["public_sha"]
        new=[base["actions"].index(a) for a in response["order"]]
        width=len(s["menu"])
        newmenu=new[:width]
        oldmenu=list(range(width))
        assert set(map(tuple,s["menu"]))==set(map(tuple,base["actions"][:width]))
        changed+=set(newmenu)!=set(oldmenu)
        outside+=new[0] not in oldmenu
        means=[sum(math.log1p(y) for y in v)/len(v) for v in base["scores"]["select"]]
        base['newmenu']=max(newmenu,key=lambda i:(means[i],-i))
        base['newtop']=new[0]
        data.append(base)
    contrasts={(a+"_"+b):{c:stats.comparison(data,a,b,c) for c in ("test","natural")} for a,b in (("newmenu","menu"),("newtop","top"))}
    study.write(HERE/(public_2b.MODEL+"-summary.json"),dict(screens=len(data),changed_menu=changed,first_outside_old=outside,contrasts=contrasts))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("stage",choices=["prepare","run","report"])
    args=parser.parse_args()
    {"prepare":prepare,"run":run,"report":report}[args.stage]()

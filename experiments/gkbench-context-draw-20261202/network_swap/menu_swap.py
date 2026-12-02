"""Replace just the shortlisted candidates on sealed public root screens."""
from collections import Counter
import math
import sys
import numpy as np
from g3a import HERE,agent,MODEL,EXPECTED,sha
from run_greedy import read,write

MENU=HERE.parent/"menu"
sys.path.insert(0,str(MENU))
import study
import importlib.util
_spec=importlib.util.spec_from_file_location("frozen_menu_statistics",MENU/"report.py")
_stats=importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_stats)
comparison=_stats.comparison


def main():
    net=agent()
    screens=read(MENU/"panel.json")["screens"]
    detail=[]
    all_rows=[]
    biggest=0.
    for case in screens:
        r=read(MENU/"rows"/f"{case['public_sha']}.json")
        assert r["screen"]==case
        ref=study.rebuild(case)
        o=ref.obs()
        net.reset()
        probabilities=net.probabilities(o)
        original=net.native.decide(o)
        largest_abs=max(abs(x-y) for x,y in zip(probabilities,original["probs"],strict=True))
        biggest=max(biggest,largest_abs)
        ordered=sorted(range(len(probabilities)),key=lambda i:-probabilities[i])
        assert o["legal"][ordered[0]]==original["action"] and largest_abs<1e-5
        old_actions=list(map(tuple,r["actions"]))
        rank=[old_actions.index(tuple(o["legal"][i])) for i in ordered]
        k=len(case["menu"])
        assert len(rank)==len(set(rank))==len(old_actions)
        means=[sum(math.log1p(x) for x in v)/len(v) for v in r["scores"]["select"]]
        r["g3amenu"]=max(rank[:k],key=lambda index:means[index])
        r["g3a_top"]=rank[0]
        assert r["menu"]==max(range(k),key=lambda index:means[index])
        all_rows.append(r)
        detail.append(dict(id=case["id"],public_hash=case["public_sha"],old_menu=old_actions[:k],g3a_menu=[old_actions[i] for i in rank[:k]],
                    width=k,changed_members=set(rank[:k])!=set(range(k)),changed_order=rank[:k]!=list(range(k)),
                    selected_changed=r["g3amenu"]!=r["menu"],top_changed=rank[0]!=0,
                    old_picked=old_actions[r["menu"]],g3a_picked=old_actions[r["g3amenu"]],
                    logits_only_vs_reference_max_abs_probability=largest_abs))
    reports={f"{a}_vs_{b}":{d:comparison(all_rows,a,b,d) for d in ("test","natural")} for a,b in
             [("g3amenu","menu"),("g3a_top","top")]}
    metadata=dict(input_version=net.native.obs,inputs=net.native.inputs,metadata=net.meta,sha_model=EXPECTED,
                  encoder_hashes=net.hashes,onnx_reference_max_abs_prob=biggest,screens=len(screens))
    assert not any(k.startswith("uihorizon") for k in sys.modules)
    write(HERE/"menu-rows.json",detail)
    write(HERE/"encoder-parity.json",metadata)
    counters={k:sum(x[k] for x in detail) for k in ("changed_members","changed_order","selected_changed","top_changed")}
    summary=dict(screens=len(screens),width=Counter(x["width"] for x in detail),counts=counters,contrasts=reports)
    write(HERE/"menu-summary.json",summary)
    print(summary)


if __name__=="__main__":
    main()

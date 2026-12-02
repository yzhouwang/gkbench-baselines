"""Isolate weights on the same public tensors; verify whether the production public tags actually differ."""
from collections import Counter
import os
import sys
from time import process_time_ns
import numpy as np
from g3a import HERE,ROOT,agent
from run_greedy import read,write
sys.path.insert(0,str(HERE.parent/"menu"))
import study


def main():
    g=agent()
    sys.path.insert(0,str(ROOT/"gkbench-baselines-release/algorithms"))
    from ghl_uinet_prior import PublicPolicy
    cur=PublicPolicy(threads=1)
    session21=cur.policy.sess
    s_old=g.native.sess
    results=[]
    for i,screen in enumerate(read(HERE.parent/"menu/panel.json")["screens"]):
        o=study.rebuild(screen).obs()
        g.reset()
        x=g.native.enc.encode(o)
        old_feed={k:x[k] for k in g.native.inputs}
        y=cur.policy.encode(o,cur.policy.f)
        new_feed={k:y[k] for k in cur.policy.inputs}
        assert list(old_feed)==list(new_feed)
        diffs={k:None if x[k].shape!=y[k].shape else float(np.max(abs(x[k]-y[k]),initial=0)) for k in old_feed}
        n=len(o["legal"])
        net21=session21.run(["logit"],old_feed,cur.run_options)[0][0,:n]
        own21=session21.run(["logit"],new_feed,cur.run_options)[0][0,:n]
        net3=s_old.run(["logit"],old_feed,g.opts)[0][0,:n]
        rank=lambda v: np.argsort(-v,kind="stable").tolist()
        results.append(dict(screen=screen["public_sha"],identical=all(v==0 for v in diffs.values()),
                          field_differences={k:v for k,v in diffs.items() if v!=0},
                          same_21_ranking=rank(net21)==rank(own21),shape21=cur.policy.version,
                          genuine_weight_ranking_change=rank(net3)!=rank(net21),same_21_top=(rank(net21)[0]==rank(own21)[0]),
                          logit_21_max_abs=float(abs(net21-own21).max())))
    fields=Counter(k for r in results for k in r["field_differences"])
    out=dict(screens=len(results),identical_all_input_tensors=sum(r["identical"] for r in results),
             same_complete_v21_ranking=sum(r["same_21_ranking"] for r in results),
             same_top_v21=sum(r["same_21_top"] for r in results),
             distinct_rankings_between_weights_on_identical_input=sum(r["genuine_weight_ranking_change"] for r in results),
             max_v21_logit_delta=max(r["logit_21_max_abs"] for r in results),
             discrepant_fields=fields,details=results)
    write(HERE/"same-input.json",out)
    print({k:v for k,v in out.items() if k!="details"})


if __name__=="__main__":main()

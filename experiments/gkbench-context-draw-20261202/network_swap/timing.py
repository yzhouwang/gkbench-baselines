"""Counterbalance the encoders and ONNX weights on identical public screen tensors."""
from collections import defaultdict
import json
from pathlib import Path
import sys
import time
import numpy as np
from g3a import HERE,ROOT,agent
from run_greedy import read,write
sys.path.insert(0,str(HERE.parent/"menu"))
import study

def measure(fn):
    c,w=time.process_time_ns(),time.perf_counter_ns()
    v=fn()
    return v,(time.process_time_ns()-c)*1e-6,(time.perf_counter_ns()-w)*1e-6

def main():
    g=agent()
    sys.path.insert(0,str(ROOT/"gkbench-baselines-release/algorithms"))
    from ghl_uinet_prior import PublicPolicy
    cur=PublicPolicy(threads=1)
    screens=read(HERE.parent/"menu/panel.json")["screens"]
    sets=[study.rebuild(s).obs() for s in screens]
    # Warm both ORT sessions and imports without warming case-specific encoder caches.
    for snapshot in sets[:3]:
        for p in (cur.probabilities,g.probabilities):p(snapshot)
    rows=[]
    for i,(case,o) in enumerate(zip(screens,sets)):
        g.reset()
        order=("g3a","v21") if i%2==0 else ("v21","g3a")
        encode={"g3a":lambda:g.native.enc.encode(o),"v21":lambda:cur.policy.encode(o,cur.policy.f)}
        x={}
        d={}
        for tag in order:
            x[tag],d["encode_"+tag],_ = measure(encode[tag])
        assert all(np.array_equal(x["g3a"][k],x["v21"][k]) for k in cur.policy.inputs)
        feed={k:x["g3a"][k] for k in g.native.inputs}
        sess={"g3a":(g.native.sess,g.opts),"v21":(cur.policy.sess,cur.run_options)}
        for tag in reversed(order):
            s,opts=sess[tag]
            _,d["infer_"+tag],_=measure(lambda:s.run(["logit"],feed,opts))
        rows.append(dict(public_hash=case["public_sha"],order=order,**d))
    totals={k:sum(x[k] for x in rows) for k in ("encode_g3a","encode_v21","infer_g3a","infer_v21")}
    out=dict(n=62,machine="Mac",unit="process CPU milliseconds",totals=totals,
             ratio_shared_tensors_inference=totals["infer_g3a"]/totals["infer_v21"],
             ratio_public_encoders=totals["encode_g3a"]/totals["encode_v21"],rows=rows)
    write(HERE/"matched-timing.json",out)
    print(totals,out["ratio_shared_tensors_inference"],out["ratio_public_encoders"])
if __name__=="__main__":main()

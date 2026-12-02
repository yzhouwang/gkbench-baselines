"""Endpoint parity and independent, same-route raw/adjusted checks on a development root."""
from collections import Counter
from pathlib import Path
import json, random,sys
from types import SimpleNamespace
from calibrated_price import BETA,module_at
HERE=Path(__file__).resolve().parent
STUDY=HERE.parent
ROOT=STUDY.parent
sys.path[:0]=[str(STUDY),str(STUDY/'fan'),str(ROOT/'gkbench-p3-full-20261201')]
from calibrate import scenarios,read
from gkbench import engine
from gkbench.referee import Referee
from npc_runtime import install
import fan_price as original

def main():
    engine.setup();install()
    q,receipt,index=scenarios()[0]
    ref=Referee(read(ROOT/'gkbench-p3-full-20261201/questions'/f"{q['id']}.json"),receipt['seed'])
    for m in receipt['moves'][:index]:ref.step(tuple(m['action']))
    obs=ref.obs();world=ref.sample_world(random.Random('fan-calibrated-development-gate-v1'))
    make_ctx=lambda:SimpleNamespace(obs=obs,worlds=lambda n:[world.clone()] if n==1 else [],deadline=None,budget=0.,record_incumbent=lambda a:None)
    arms={'orig0':original.FanPriceOff,'zero':module_at(0.).FanPriceOn,'orig1':original.FanPriceOn,'one':module_at(1.).FanPriceOn,'calibrated':module_at(BETA).FanPriceOn}
    module=module_at(BETA);stock_audit=module.PriceSearch._audit;observed=[];gate_rows={}
    def checked(search,line):
        stock_audit(search,line)
        prepared=search.priced;s=line.origin.clone();unit_scale=original.scale(obs)
        assert prepared.scale==BETA*unit_scale
        arr=prepared.weights
        try:
            prepared.lib.gk_info_begin(s._core,arr,len(arr),unit_scale)
            for a in (*line.ancestry,*line.path):s.step(a,observe=False)
            p,events=module.inspect_ledger(prepared.lib,s)
            assert s.finished and int(s.state.score)==line.raw and events==line.events
            err=abs(line.score-(line.raw-BETA*p));assert err<1e-6
            observed.append(dict(raw=line.raw,unit_price=p,scaled_price=line.full_price,adjusted=line.score,events=events,error=err,prefix_events=line.prefix_events))
        finally:prepared.lib.gk_info_clear()
    module.PriceSearch._audit=checked
    for tag,cls in arms.items():
        alg=cls(threads=2);alg.bank=0
        if tag=='calibrated':alg.audit=[]
        answer=alg.decide(make_ctx());gate_rows[tag]={'a':list(answer.action),'meta':{k:v for k,v in answer.meta.items() if k!='info_price'}}
    assert gate_rows['orig0']==gate_rows['zero'] and gate_rows['orig1']==gate_rows['one']
    priced=[r for r in observed if abs(r['unit_price'])>1e-8];assert priced
    out={'development_family':q['family'],'question':q['id'],'zero_moves_and_values_match':True,'one_moves_and_values_match':True,'audited_routes':len(observed),'nonzero_routes':len(priced),'routes_with_priced_prefix':sum(bool(r['prefix_events']) for r in observed),'max_error':max(r['error'] for r in observed),'example':priced[0],'slope':BETA}
    (HERE/'gate.json').write_text(json.dumps(out,indent=2)+'\n');print(out)
if __name__=='__main__':main()

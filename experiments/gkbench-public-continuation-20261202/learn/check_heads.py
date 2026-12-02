"""Evaluate frozen value and paired advantage predictions on the twelve held-out families."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys
import numpy as np

import public_policy as m

GAPS=m.HERE.parent/'gaps'
sys.path.insert(0,str(m.WORK/'gkbench-six-20261201/fairjudge'))
import fairjudge
from gkbench import engine

def main():
    engine.setup()
    panel=json.loads((GAPS/'panel.json').read_bytes())
    pol=m.PublicPolicy('new')
    train=set(pol.model['folds']); rows=[]; snapshot=hashlib.sha256(m.WEIGHTS.read_bytes()).hexdigest()
    for case in panel['states']:
        assert case['family'] not in train
        label=f"{case['id']}.{case['slot']}.{case['index']}"
        d=json.loads((GAPS/'rows/old'/f'{label}.json').read_bytes())
        ref=fairjudge.rebuild(json.loads((m.WORK/case['receipt']).read_bytes()),case['index'])
        obs=ref.obs()
        old=tuple(d['meta']['rank'][0]); new=pol.act(obs)
        keys=lambda a:json.dumps(a,separators=(',',':'))
        test=[r for r in d['rows'] if r['domain']=='test']
        assert len(test)==8
        oldreturns=np.log1p(np.array([r['scores'][keys(old)]['score'] for r in test]))
        legal=list(map(tuple,obs['legal']))
        matrix=np.array([[np.log1p(w['scores'][keys(a)]['score']) for a in legal] for w in test])
        actual=matrix.mean(axis=0)-oldreturns.mean()
        hat=pol.advantages(obs); predicted=np.array([hat[a] for a in legal])
        newvalue=pol.value(obs); logits,_,original=pol.heads(obs)
        i,j=np.triu_indices(len(legal),1)
        target_pair=actual[i]-actual[j]
        keep=abs(target_pair)>1e-8
        def agreement(scores):
            if not keep.any():
                return None
            signed=np.sign((scores[i]-scores[j])[keep])*np.sign(target_pair[keep])
            return float(np.mean((signed+1)/2))
        # Equal screen weight; omit the identically zero baseline-action comparison.
        mask=np.array([a!=old for a in legal])
        rows.append(dict(key=label,family=case['family'],predicted_new_value=newvalue, original_value=original,
                         target=float(oldreturns.mean()),old=old,new=new, n=len(legal),
                         adv_mae=float(np.abs(actual-predicted)[mask].mean()), zero_adv_mae=float(np.abs(actual)[mask].mean()),
                         standalone_delta=float(actual[legal.index(new)]),
                         adv_pair_order=agreement(predicted), prior_pair_order=agreement(logits)))
    mean=lambda vals:float(np.mean(vals))
    summary=dict(positions=len(rows),families=len({r['family'] for r in rows}),validation_worlds_per_state=8,
                 old_value_mae=mean([abs(r['original_value']-r['target']) for r in rows]),
                 fitted_value_mae=mean([abs(r['predicted_new_value']-r['target']) for r in rows]),
                 fitted_adv_mae=mean([r['adv_mae'] for r in rows]), zero_adv_mae=mean([r['zero_adv_mae'] for r in rows]),
                 adv_pair_order=mean([r['adv_pair_order'] for r in rows if r['adv_pair_order'] is not None]),
                 prior_pair_order=mean([r['prior_pair_order'] for r in rows if r['prior_pair_order'] is not None]),
                 changed=sum(r['old']!=r['new'] for r in rows),
                 root_only_log_effect=mean([r['standalone_delta'] for r in rows]),weights=snapshot)
    (m.HERE/'head-audit.json').write_text(json.dumps(dict(summary=summary,rows=rows),indent=2)+'\n')
    print(json.dumps(summary))
if __name__=='__main__':main()

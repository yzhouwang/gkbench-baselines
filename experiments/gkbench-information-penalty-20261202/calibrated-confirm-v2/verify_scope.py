"""Check corrected family exclusions, frozen operator identity, and test-time receipt origins."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
HERE=Path(__file__).resolve().parent
PARENT=HERE.parent

def read(path):return json.loads(path.read_bytes())
def sha(path):return sha256(path.read_bytes()).hexdigest()

def main():
    panel=read(HERE/'panel.json');prior=read(PARENT/'calibrated-confirm/panel.json')['questions'];sub=read(PARENT/'calibrated/panel.json')['questions'];flags=read(PARENT/'value/drift-design.json')['families'];train=read(PARENT/'value/training.json')['train_families'];
    dev=set(flags);fams={q['family'] for q in panel['questions']};same={q['family']:q for q in prior};keep=0
    for q in panel['questions']:
        x=same.get(q['family'])
        if x:
            assert all(q[k]==x[k] for k in x);keep+=1
    assert keep==23 and not fams&(dev|set(train)|{q['family'] for q in sub});assert len(fams)==25 and len({i for q in panel['questions'] for i in q['seeds']})==100
    ids={q['id'] for q in panel['questions']}; assert len(ids)==25
    common={};arms={}
    for arm in ('fan','priced'):
        first=read(PARENT/'calibrated'/f'{arm}-freeze.json');second=read(HERE/f'{arm}-freeze.json');same=dict((k,v) for k,v in first.items() if k in second);assert len(same)>=10
        assert all(second[k]==v for k,v in same.items());common[arm]=sorted(same)
        assert all(first[k]==v for k,v in second.items() if k.startswith('gkbench-baselines-release/') or '/fan/' in k or '/native/' in k or '/value/' in k or '/calibrated/' in k or k in ('runtime','onnx'))
        repaths=list((HERE/'receipts/wall'/arm).glob('*/*.json'));counts=Counter()
        for path in repaths:
            rcpt=read(path);assert rcpt['scope_sha256']==sha(HERE/'panel.json') and rcpt['manifest_sha']==sha(HERE/f'{arm}-freeze.json');counts[rcpt['id']]+=1
        assert set(counts)==ids and all(n==4 for n in counts.values());arms[arm]=len(repaths)
    result={'panel_sha256':sha(HERE/'panel.json'),'disjoint_slope_fit_count':len(dev),'disjoint_card_fit_count':len(train),'disjoint_previous_panel_families':len(sub),'family_ids':sorted(fams),'same_rows_preserved':keep,'replacements':panel['prior_replaced'],'marked_wiring_gate_exposure':[q['id'] for q in panel['questions'] if q['calibrated_wiring_gate_exposure']],'unchanged_source_digests':common,'fresh_receipts_with_v2_sha':arms,'quarantined_v1_receipts_reused':0}
    (HERE/'scope-audit.json').write_text(json.dumps(result,indent=2)+'\n');print(arms)
if __name__=='__main__':main()

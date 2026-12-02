"""Join disjoint stock-replay and reverse-construction receipts; assert full planned coverage."""
import json
from pathlib import Path
HERE=Path(__file__).resolve().parent
def read(path):return json.loads(path.read_bytes())
if __name__=='__main__':
    q=read(HERE/'summary.json');n=q['counts'];splits=[(0,12),(12,20),(20,40)]
    stocks=[read(HERE/f'stock-{a}-{b}.json') for a,b in splits]
    inv=[read(HERE/f'inverse-{a}-{b}.json') for a,b in splits]
    for records in (stocks,inv):assert [(r['start'],r['stop']) for r in records]==splits
    out={k:sum(d.get(k,0) for d in stocks) for k in ('games','natural_moves','b_continuations','b_moves','zero_controls','pregrave_available','pregrave_exact')}
    assert out['games']==n['games']==sum(d['natural_games'] for d in inv)
    assert out['natural_moves']==n['natural_moves'] and out['b_moves']==n['alternate_moves']
    out['reverse_constructed_bit_identical']=sum(d['bit_identical_post_action_states'] for d in inv)
    assert out['reverse_constructed_bit_identical']==out['b_continuations']==n['paired_labels']
    assert out['zero_controls']==n['identical_twin_poststates']
    out['public_policy_independently_recomputed']=read(HERE/'public-policy-check.json')
    out['stock_kernel_sha256']=stocks[0]['stock_sha256']
    out['inverse_kernel_sha256']=inv[0]['inverse_library_sha256']
    (HERE/'audit.json').write_text(json.dumps(out,indent=2)+'\n'); print(out)

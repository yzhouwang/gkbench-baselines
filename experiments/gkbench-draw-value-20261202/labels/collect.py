"""Freeze the complete paired-training file once all planned roll-ins finish."""
from collections import Counter,defaultdict
from hashlib import sha256
import json,math,statistics
from pathlib import Path
HERE=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_bytes())
def key(c):return c['id'],c['u']
def main():
    qset=read(HERE/'manifest.json')['questions']
    counts=Counter();by_split=Counter();by_collection=Counter();by_plan=Counter();by_family=Counter()
    diff=[];pools=[];times=[];cards=set();rows=[];same=Counter();distinct=Counter()
    for q in qset:
        for s,seed in enumerate(q['seeds']):
            p=HERE/'games'/q['family']/f'{s}.json'
            g=read(p);assert g['seed']==seed and g['id']==q['id'] and g['family']==q['family']
            counts['games']+=1;counts['natural_moves']+=len(g['moves_a']);counts['identical_twin_poststates']+=g['twins']
            if not g['rows']:counts['no_eligible_draw_games']+=1
            for r,e in zip(g['rows'],g['evidence'],strict=True):
                assert q['split']==r['split'] and r['score_a']==g['score_a']
                assert 0<=r['inside']<r['k']<=r['outside']<r['n'] and r['action']==g['moves_a'][r['decision']]
                pi=r['inside'];po=r['outside'];x=e['pre_order'][:]
                x[pi],x[po]=x[po],x[pi]
                assert x==e['post_order']
                counts['paired_labels']+=1;counts['alternate_moves']+=len(e['moves_b'])
                target=same if key(r['card_a'])==key(r['card_b']) else distinct
                change=r['score_a']-r['score_b']
                target['pairs']+=1;target['unequal_raw_final_scores']+=change!=0
                counts['nonzero_label']+=change!=0
                by_split[r['split']]+=1;by_family[r['family']]+=1
                by_collection[r['collection']]+=1;by_plan[r['plan']]+=1
                diff.append(abs(change)/r['root_scale']);times.append(r['turn']/r['limit']);pools.append(r['n'])
                cards|={key(r['card_a']),key(r['card_b'])}
                rows.append(json.dumps(r,ensure_ascii=False,sort_keys=True,separators=(',',':')))
    assert len(rows)==counts['paired_labels'] and len(set(by_family))==len(qset) and counts['games']==1400
    blob=('\n'.join(rows)+'\n').encode();target=HERE/'pairs.jsonl'
    if target.exists():assert target.read_bytes()==blob
    else:
        tmp=target.with_suffix('.tmp');tmp.write_bytes(blob);tmp.replace(target)
    out=dict(counts=dict(counts),by_split=dict(by_split),by_family=dict(by_family),by_collection=dict(by_collection),
             by_plan=dict(by_plan),master_plus_upgrade_variants=len(cards),by_card_identity=dict(same=dict(same),distinct=dict(distinct)),
             median_pool_size=statistics.median(pools),median_fraction_of_turns=statistics.median(times),
             median_absolute_change_in_public_scale=statistics.median(diff),mean_absolute_change_in_public_scale=statistics.mean(diff),
             labels_sha256=sha256(blob).hexdigest(),manifest_sha256=sha256((HERE/'manifest.json').read_bytes()).hexdigest())
    (HERE/'summary.json').write_text(json.dumps(out,indent=2)+'\n');print(out['counts'],out['by_split'],out['labels_sha256'])
if __name__=='__main__':main()

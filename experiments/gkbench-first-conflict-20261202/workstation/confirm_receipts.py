"""Audit the Linux shard's exact 24 full triples and traceable implementation digests."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIRM = HERE.parent/'confirm'

def read_json(p):
    return json.loads(p.read_bytes())


def main():
    panel = read_json(CONFIRM/'panel.json')
    panel_digest = sha256((CONFIRM/'panel.json').read_bytes()).hexdigest()
    source_digest = sha256((CONFIRM/'source.json').read_bytes()).hexdigest()
    match = read_json(HERE/'lan.json')
    arms = ('base','first','base12')
    stats = {arm:Counter() for arm in arms}
    expected = {}
    loaded = {}
    for q in panel['questions'][1::2]:
        for slot, seed in enumerate(q['seeds']):
            for arm in arms:
                key = q['id'],slot,arm
                p = CONFIRM/'receipts/wall'/arm/q['id']/f'{slot}.json'
                expected[key] = p
                if not p.exists():
                    continue
                r=read_json(p)
                assert r['host']==match['host'] and r['kernel_sha256']==match['sha256_kernel']
                assert r['scope_sha256']==panel_digest and r['policy_manifest_sha256']==source_digest
                assert r['model_sha256']=='5895807a112ca6eec82bbe2dd252a27b140add528e1f33db841eef7c92057824'
                assert (r['id'],r['deal'],r['arm'])==key and r['seed']==seed
                assert r['mode']=='wall' and r['threads']==2 and r['replay_verified'] and r['finished']
                s = stats[arm]
                s['games']+=1
                for move in r['moves']:
                    m=move['metrics']
                    s['moves']+=1
                    if not m.get('hard_timeout'):
                        assert m['native_transition_cap'] == (12000 if arm=='base12' else 10000)
                        assert m.get('requested_transitions',0)==m.get('verified_requests',0)*m['native_transition_cap']
                    s['hard_timeouts']+=bool(m.get('hard_timeout'))
                    s['soft_cutoffs']+=bool(m.get('cutoff'))
                    s['expansions']+=m.get('native_expansions',0)
                loaded[key]=sha256(p.read_bytes()).hexdigest()
    completed=sum(all((qid,slot,arm) in loaded for arm in arms) for qid,slot in {(q,s) for q,s,_ in expected})
    print('LAN',len(loaded),'of',len(expected),'receipts,',completed,'of 24 complete triples', flush=True)
    if len(expected)==len(loaded):
        doc=dict(panel_sha256=panel_digest,policy_manifest_sha256=source_digest,host=match['host'],kernel_sha256=match['sha256_kernel'],
                 receipts=len(loaded),paired_triples=completed,arm_stats=stats,
                 receipt_sha256={str(p.relative_to(CONFIRM)):loaded[k] for k,p in sorted(expected.items())})
        (HERE/'confirmation-shard.json').write_text(json.dumps(doc,indent=2)+'\n')


if __name__=='__main__':
    main()

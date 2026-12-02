"""Compare the same frozen rule-67 measurement on Apple ARM and the Linux workstation."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
CONFIRM=HERE.parent
FIELDS=['root_values','shadow_root_values','shadow_action','shadow_comparable','initial_credit',
        'final_credit','legal_count','allocation','world_actions','sampled_worlds','width','blocks',
        'completed_roots','selected_roots','native_searches','native_expansions','native_rollouts',
        'verified_requests','requested_transitions','native_transition_cap','cutoff','hard_timeout',
        'early_stop','public_steps','first_conflicts','completed_first_comparisons','first_flips',
        'shadow_root_changed','search_fallbacks','zero_expansion_calls','above_10000_calls','below_10000_calls']
def read(path):return json.loads(path.read_bytes())
def sha(path):return sha256(path.read_bytes()).hexdigest()


def main():
    plan=read(CONFIRM/'panel.json')
    row=plan['questions'][1]
    q=row['id']
    results=[]
    for arm in ('base','first','base12'):
        rel=Path('wall')/arm/q/'0.json'
        mp,lp=HERE/'mac'/rel,CONFIRM/'receipts'/rel
        m,l=read(mp),read(lp)
        assert m['machine']=='arm64' and l['machine']=='x86_64'
        for doc in (m,l):
            assert doc['id']==q and doc['deal']==0 and doc['seed']==row['seeds'][0]
            assert doc['arm']==arm and doc['threads']==2 and doc['replay_verified'] and doc['finished']
        mismatches=Counter()
        examples=[]
        for key in ['arm','id','scope_sha256','policy_manifest_sha256','model_sha256','kind','runtime','score','mode','threads','plan','set']:
            if m[key]!=l[key]:mismatches['receipt.'+key]+=1
        if len(m['moves'])!=len(l['moves']):mismatches['moves.length']+=1
        actual_fields=set()
        for i,(a,b) in enumerate(zip(m['moves'],l['moves'])):
            if a['action']!=b['action']:mismatches['action']+=1
            for k in FIELDS:
                left,right=a['metrics'].get(k),b['metrics'].get(k)
                if left is not None or right is not None:actual_fields.add(k)
                if left!=right:
                    mismatches[k]+=1
                    if len(examples)<6:examples.append(dict(step=i,field=k,mac=left,linux=right))
        counts={k:[sum(x['metrics'].get(k,0) for x in doc['moves']) for doc in (m,l)]
                for k in ('native_searches','native_expansions','verified_requests','requested_transitions','cutoff','hard_timeout')}
        results.append(dict(arm=arm,mac_host=m['host'],linux_host=l['host'],mac_kernel=m['kernel_sha256'],
                            linux_kernel=l['kernel_sha256'],scores=[m['score'],l['score']],moves=[len(m['moves']),len(l['moves'])],
                            counts=counts,fields_present=sorted(actual_fields),mismatches=dict(mismatches),examples=examples,
                            mac_sha256=sha(mp),linux_sha256=sha(lp)))
    verified=not any(r['mismatches'] for r in results)
    summary=dict(verified=verified,question=q,slot=0,seed=row['seeds'][0],configuration='2 native threads, 10s per move; each Mac duplicate ran one at a time.',
                 scores_include_duplicate_games=False,runtime_includes_duplicate_games=False,fields_tested=FIELDS,
                 omissions='Host-specific native binary hashes and timing are descriptive and not equated. Neural entropy floating-point values excluded.',
                 scope_sha256=sha(CONFIRM/'panel.json'),policy_manifest_sha256=sha(CONFIRM/'source.json'),rows=results)
    (HERE/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    print('verified',verified,q,'slot=0',[(r['arm'],r['scores'],r['moves'],r['mismatches'],r['counts']['native_expansions']) for r in results],flush=True)
    if not verified:raise SystemExit(1)

if __name__=='__main__':
    main()

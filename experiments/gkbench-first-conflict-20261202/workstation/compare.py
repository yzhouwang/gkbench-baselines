"""Verify every same-input action, work counter and scored world on both machines before summarizing times."""
from collections import Counter
import json
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE/name).read_text())


def main():
    hosts = {label:read(label+'.json') for label in ('lan', 'mac')}
    for k in ('sha256_policy','sha256_inputs','sha256_runner','native_threads','repetitions','warmup_rounds_discarded'):
        assert hosts['lan'][k] == hosts['mac'][k], k
    index = {(r['id'],r['arm']):r for r in hosts['lan']['rows'] if r['rep']==0}
    assert len(index) == 10
    raw = read('../parity.json')
    ref_index = {f"{c['question']}.{c['deal']}.{c['decision']}":c for c in raw['checks']}
    dims = Counter()
    for (qid,arm), row in index.items():
        for batch in row['vectors']:
            for _, vec, shadow in batch:
                dims['scored_worlds'] += len(vec)
                dims['shadow_worlds'] += len(shadow)
        r = ref_index[qid]
        key = 'old' if arm=='base' else 'new'
        totals = Counter()
        for batch in row['vectors']:
            for a, vals, _ in batch:
                totals[tuple(a)] += sum(vals)
        assert dict(totals)=={tuple(a):v for a,v in r[key+'_values']}
        assert r[key+'_native']==row['counters']['native_searches']
        assert r[key+'_expansions']==row['counters']['native_expansions']
        assert row['action']==r['published_action' if arm=='base' else 'new_action']
    metrics = ('action', 'counters', 'vectors')
    summary = {'panel_positions':len(ref_index), 'unique_arm_positions':len(index),'once_per_unique_arm_position':dict(dims),'hosts':{}}
    for label, host in hosts.items():
        rows = host['rows']
        assert len(rows) == len(index)*(host['repetitions']+1)
        for r in rows:
            expected = index[(r['id'],r['arm'])]
            for k in metrics:
                assert r[k] == expected[k], (label,r['id'],r['rep'],r['arm'],k)
        out = dict(host=host['host'],load=host['loads'],verified_decisions_including_warmup=len(rows),arms={})
        for arm in ('base', 'first'):
            selected = [r for r in rows if r['arm']==arm and r['rep']>=0]
            out['arms'][arm] = dict(decisions=len(selected),wall=sum(r['seconds'] for r in selected),cpu=sum(r['cpu_seconds'] for r in selected),
                                    native_calls=sum(r['counters']['native_searches'] for r in selected),native_expansions=sum(r['counters']['native_expansions'] for r in selected),
                                    individual_panel_walls=[sum(r['seconds'] for r in selected if r['rep']==i) for i in range(host['repetitions'])],
                                    individual_panel_cpu=[sum(r['cpu_seconds'] for r in selected if r['rep']==i) for i in range(host['repetitions'])],
                                    median_wall_by_screen={key:median(r['seconds'] for r in selected if r['id']==key) for key in ref_index})
        out['ratio_first_over_base']={k:out['arms']['first'][k]/out['arms']['base'][k] for k in ('wall','cpu','native_calls','native_expansions')}
        summary['hosts'][label]=out
    summary['timing_interpretation']='LAN is the independent fixed-work timing run. Mac was shared with other studies; its timings are descriptive.'
    (HERE/'summary.json').write_text(json.dumps(summary, indent=2)+'\n')
    print('All actions, block vectors, shadow vectors and work counters reproduced exactly.\n',json.dumps(summary['once_per_unique_arm_position']))
    for host, r in summary['hosts'].items():
        print(host, json.dumps(r['ratio_first_over_base']))


if __name__=='__main__':
    main()

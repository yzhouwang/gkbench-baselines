"""Post-hoc score sensitivity. Keep the registered estimate and weights intact."""
import csv,json,math
from collections import defaultdict
from pathlib import Path
from statistics import mean,median
HERE=Path(__file__).resolve().parent

def main():
    rows=list(csv.DictReader((HERE/'scores.csv').open()));by=defaultdict(list);sets=defaultdict(dict)
    for r in rows:
        r['log_ratio']=math.log(int(r['priced_score'])/int(r['fan_score']));by[r['family']].append(r)
    def estimate(exclude_family=None,exclude_pair=None):
        groups=defaultdict(list)
        for f,pairs in by.items():
            if f==exclude_family:continue
            active=[r['log_ratio'] for r in pairs if (r['question'],r['slot'])!=exclude_pair]
            if active:groups[pairs[0]['collection']].append(mean(active))
        return 100*math.expm1(mean(mean(v) for v in groups.values()))
    rank=sorted(rows,key=lambda r:r['log_ratio']); extreme=[rank[0],rank[-1]]
    excluded_families={f:estimate(exclude_family=f) for f in by}
    output={'posthoc':True,'registered_pct':estimate(),'leave_one_family_out_range_collections_equal':list((min(excluded_families.values()),max(excluded_families.values()))),
            'leave_one_family_out_pct':excluded_families,'extreme_fresh_games':[]}
    for r in extreme:
        output['extreme_fresh_games'].append(dict(question=r['question'],family=r['family'],collection=r['collection'],seed=int(r['seed']),raw=[int(r['priced_score']),int(r['fan_score'])],ratio=math.exp(r['log_ratio']),without_pair_pct=estimate(exclude_pair=(r['question'],r['slot'])),without_family_pct=excluded_families[r['family']]))
    output['paired_median_ratio_delta_pct']=100*math.expm1(median([r['log_ratio'] for r in rows]));print(json.dumps({k:v for k,v in output.items() if k!='leave_one_family_out_pct'},indent=2));(HERE/'influence.json').write_text(json.dumps(output,indent=2)+'\n')
if __name__=='__main__':main()

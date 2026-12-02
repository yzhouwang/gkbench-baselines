"""Descriptive per-family leave-one-out influence on independent panel scores."""
from collections import defaultdict
from pathlib import Path
import csv,json,math
from statistics import mean
HERE=Path(__file__).resolve().parent
def main():
    rows=list(csv.DictReader((HERE/'scores.csv').open()));out={}
    for a,b in [('on','off'),('on','fan')]:
        grouped=defaultdict(list);pairs=[]
        for r in rows:
            x,y=r[a+'_score'],r[b+'_score']
            if not x or not y:continue
            x,y=int(x),int(y)
            if min(x,y)<=0:continue
            d=math.log(x/y);grouped[r['id']].append(d)
            pairs.append(dict(id=r['id'],slot=r['slot'],collection=r['collection'],left=x,right=y,log_gain=d))
        means={f:mean(v) for f,v in grouped.items()}
        leave={k:100*math.expm1(mean(v for f,v in means.items() if f!=k)) for k in means}
        out[a+'/'+b]=dict(largest=max(pairs,key=lambda r:r['log_gain']),smallest=min(pairs,key=lambda r:r['log_gain']),
                           per_family_pct={k:100*math.expm1(v) for k,v in means.items()},without_family_pct=leave)
    (HERE/'influence.json').write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':main()

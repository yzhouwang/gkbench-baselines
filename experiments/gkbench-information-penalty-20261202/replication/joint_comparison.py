"""Compare earned scores across two architectures on identical deals; CPU is host-normalized."""
import argparse,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'bench'))
from report import summarize_scores,policy_times

def read(p):return json.loads(p.read_bytes())

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--include-30',action='store_true');opts=ap.parse_args()
    agreement=read(HERE/'stock-fan-cross-host.json')
    assert agreement['complete']==60 and agreement['different_trajectories']==0
    # All constituent receipts must first be independently accepted by the stock referee.
    for p in [HERE/'stock-replay.json',ROOT/'fanbench/stock-replay.json']:
        assert p.exists()
    if opts.include_30:
        assert (ROOT/'budget30/stock-replay-on30-off30.json').exists() or (ROOT/'budget30/stock-replay-on30.json').exists()
    qs=read(ROOT/'fanbench/panel.json')['questions']
    result={}
    for a,directory in [('on',HERE)]+([('on30',ROOT/'budget30')] if opts.include_30 else []):
        cells=[]
        relative_cpu={}
        for q in qs:
            for s in range(3):
                p=directory/'receipts/wall'/a/q['id']/f'{s}.json';t=ROOT/'fanbench/receipts/wall/priced'/q['id']/f'{s}.json'
                if not p.exists() or not t.exists():continue
                left,right=read(p),read(t)
                mac=read(HERE/'receipts/wall/fan'/q['id']/f'{s}.json')
                lan=read(ROOT/'fanbench/receipts/wall/fan'/q['id']/f'{s}.json')
                assert mac['score']==lan['score']
                cells.append((q,s,left,right))
                for k,v in ((a,left),('priced',right),('mac_fan',mac),('lan_fan',lan)):
                    relative_cpu.setdefault(k,[]).append(v)
        r=summarize_scores(cells)
        costs={k:policy_times(rows) for k,rows in relative_cpu.items()}
        metric='scorer_lifetime_cpu_s' if any(c['hard'] for c in costs.values()) else 'decision_cpu_s'
        r.update(cpu_vs_own_host_released_fan={k:100*(costs[k][metric]/costs[ref][metric]-1) for k,ref in [(a,'mac_fan'),('priced','lan_fan')]},
                 cpu_metric=metric)
        result[a+'/priced']=r
    (HERE/'joint-architectures.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()

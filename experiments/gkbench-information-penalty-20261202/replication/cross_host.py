"""Compare release-policy trajectories on independently run Mac and LAN shards."""
from pathlib import Path
import json
import hashlib
HERE=Path(__file__).resolve().parent
LAN=HERE.parent/'fanbench'
def read(path):return json.loads(path.read_bytes())
def main():
    qs=read(LAN/'panel.json')['questions']
    out=[]
    for q in qs:
        for slot,seed in enumerate(q['seeds']):
            rel=Path('receipts/wall/fan')/q['id']/f'{slot}.json'
            mac,lan=read(HERE/rel),read(LAN/rel)
            assert mac['id']==lan['id']==q['id'] and mac['seed']==lan['seed']==seed and mac['host']!=lan['host']
            am=[tuple(t['action']) for t in mac['moves']]
            al=[tuple(t['action']) for t in lan['moves']]
            i=next((i for i,(a,b) in enumerate(zip(am,al)) if a!=b),None)
            first= i if i is not None else (min(len(am),len(al)) if len(am)!=len(al) else None)
            out.append(dict(id=q['id'],family=q['family'],slot=slot,mac_score=mac['score'],lan_score=lan['score'],
                mac_moves=len(am),lan_moves=len(al),first_different_move=first,
                mac_soft=sum(bool(t['metrics'].get('cutoff')) for t in mac['moves']),
                lan_soft=sum(bool(t['metrics'].get('cutoff')) for t in lan['moves']),
                mac_hard=sum(bool(t['metrics'].get('hard_timeout')) for t in mac['moves']),
                lan_hard=sum(bool(t['metrics'].get('hard_timeout')) for t in lan['moves'])))
    summary=dict(complete=len(out),different_trajectories=sum(x['first_different_move'] is not None for x in out),
                 different_scores=sum(x['mac_score']!=x['lan_score'] for x in out),moves_mac=sum(x['mac_moves'] for x in out),
                 moves_lan=sum(x['lan_moves'] for x in out),rows=out)
    (HERE/'stock-fan-cross-host.json').write_text(json.dumps(summary,indent=2)+'\n')
    print({k:v for k,v in summary.items() if k!='rows'})
if __name__=='__main__':main()

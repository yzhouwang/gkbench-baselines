"""Inspect the first public move difference in the two largest full-game log score contrasts."""
from pathlib import Path
import json,os
from collections import Counter
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
def read(p):return json.loads(p.read_bytes())
def main():
    stock=Path(os.environ['GKMS_ROOT'])/'GakumasCLI/native/build/libgkmscore.dylib'
    os.environ['GKMSCLIGPU_LIB']=os.environ['UINET_NATIVE_LIB']=str(stock)
    from gkbench import engine
    from gkbench.referee import Referee
    engine.setup()
    records=Path(os.environ['GKMS_ROOT'])/'GakumasCLI/ro/master/tables/ProduceCard.jsonl'
    names={(r['id'],r.get('upgradeCount',0)):r['name'] for line in records.open() if (r:=json.loads(line).get('decoded'))}
    ids=read(HERE/'influence.json')['on/off'];rows=[]
    for tag,kk in [('worst',ids['smallest']),('best',ids['largest'])]:
        qid,slot=kk['id'],int(kk['slot'])
        g=[read(HERE/'receipts/wall'/a/qid/f'{slot}.json') for a in ['on','off']]
        i=next(i for i,(a,b) in enumerate(zip(g[0]['moves'],g[1]['moves'])) if a['action']!=b['action'])
        ref=Referee(read(ROOT/'gkbench-p3-full-20261201/questions'/f'{qid}.json'),g[0]['seed'])
        for row in g[0]['moves'][:i]:ref.step(tuple(row['action']))
        ob=ref.obs()
        def desc(a):
            if a[0]=='end':return '结束回合'
            if a[0]=='drink':return ob['drinks'][a[1]]
            c=ob['hand'][a[1]];return names[c['id'],c.get('u',0)]
        details=[]
        for d in g:
            m=d['moves'][i]['metrics'];a=d['moves'][i]['action']
            details.append(dict(arm=d['arm'],choice=a,card=desc(a),final_score=d['score'],raw_sums=m['raw_sums'],
                                objective_sums=m['objective_sums'],worlds=m['completed_worlds'],
                                n_events=m['winning_path_events'],root_menu=[desc(x) for x in m['root_menu']]))
        rows.append(dict(tag=tag,id=qid,slot=slot,index=i,turn=ob['exam']['turn'],limit=ob['exam']['limit'],
                         player_score=ob['num']['score'],alternatives=details))
    dst=HERE/'extreme-moves.json';dst.write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps(rows,ensure_ascii=False))
if __name__=='__main__':main()

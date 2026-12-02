"""Mechanistic summaries after the confirmatory endpoint is fixed and audited."""
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent

def accumulate(by, m):
    c=Counter()
    for k in ('native_searches','world_actions','proposer_evaluated','proposer_changed'):
        c[k]=m.get(k,0)
    by.update(c)

def main():
    s=json.loads((HERE/'summary.json').read_text())
    pairs=list(csv.DictReader((HERE/'paired.csv').open()))
    assert len(pairs)==s['pairs']
    by_arm=defaultdict(Counter)
    changed_games=Counter()
    for r in pairs:
        game_changes=0
        for a in ('fan','challenger'):
            p=HERE/'receipts/wall'/a/r['id']/(r['slot']+'.json')
            doc=json.loads(p.read_text())
            for m in doc['moves']:
                accumulate(by_arm[a],m['metrics'])
                if a=='challenger':
                    game_changes+=m['metrics'].get('proposer_changed',0)
        if game_changes:
            changed_games[r['specialty']]+=1
    data={'arm_counts':{k:dict(v) for k,v in by_arm.items()},'games_selecting_new_move':sum(changed_games.values()),'by_specialty':dict(changed_games)}
    (HERE/'interventions.json').write_text(json.dumps(data,indent=2)+'\n')
    print(json.dumps(data))
if __name__=='__main__':main()

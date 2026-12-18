"""Independent local referee replay, without policy calls. Audit public hand changes."""
from pathlib import Path
from collections import Counter
import csv, json, os, hashlib
from gkbench.referee import Referee

D=Path(__file__).resolve().parent
Q=Path(os.environ['PRL_QUESTIONS'])

def card(key):
    from uinet import engine
    name=engine.master().cards.get(key,{}).get('name',key[0])
    return name if not key[1] or name.endswith('+') else name+'+'*key[1]

def identify(o,act):
    if act[0]=='play':
        h=o['hand'][act[1]]
        return card((h['id'],int(h['u'])))
    if act[0]=='drink':
        return o['drinks'][act[1]]
    return '结束回合' if act[0]=='end' else str(act)

def replay(r, out):
    load=(Q/(r['question']+'.json')).read_bytes()
    ref=Referee(json.loads(load),r['seed'])
    trace={e['i']:e['joint'] for e in r['events'] if 'joint' in e}
    expected=None
    last_turn=None
    for i,a in enumerate(r['actions']):
        o=ref.obs()
        assert not ref.finished and o['i']==i and a in o['legal']
        if i in trace:
            t=trace[i]
            assert t['chosen']==a and t['stock'] in o['legal']
            turn=o['exam']['turn']
            hand=[(h['id'],int(h['u'])) for h in o['hand']]
            new=list((Counter(hand)-Counter(expected)).elements()) if t['old'] else []
            changed_turn=int(bool(t['old']) and turn!=last_turn)
            assert bool(new or changed_turn)==t['fresh'] and turn==t['turn']
            if t.get('response','').startswith('post/'):
                assert t['old'] and (t['old'][3] or t['fresh'])
            out.append(dict(index=r['index'],question=r['question'],step=i+1,turn=turn,
                            hand=' | '.join(map(card,hand)),new=' | '.join(map(card,new)),
                            turn_change=changed_turn,stance=str(o['stance'][0]),old=t['old'][0] if t['old'] else '',
                            status=t['status'],response=t.get('response',''),stock=identify(o,t['stock']),
                            joint=identify(o,a),plan=t['new'][0] if t['new'] else '',
                            change=int(t['changed']),took_new=int(bool(a[0]=='play' and hand[a[1]] in new))))
            if a[0]=='play':
                hand.pop(a[1])
            expected=hand
            last_turn=turn
        ref.step(tuple(a))
    assert ref.finished and ref.score==r['score']
    return hashlib.sha256(load).hexdigest()

if __name__=='__main__':
    out=[]; hashes={}
    paths=(D/'games.jsonl').read_text().splitlines()
    for line in paths:
        r=json.loads(line)
        hashes[r['question']]=replay(r,out)
    follow=[t for t in out if t['status']=='carry' and t['change'] and t['response'].startswith('post/')]
    summary=dict(replayed=len(paths),policy_events=len(out),post_changes=len(follow),
                 visible_additions=sum(bool(t['new']) for t in follow),
                 same_turn_additions=sum(bool(t['new']) and not t['turn_change'] for t in follow),
                 later_post=sum(not t['new'] and not t['turn_change'] for t in follow),
                 changed_turn=sum(t['turn_change'] for t in follow),
                 new_card_type_played=sum(t['took_new'] for t in follow),
                 question_sha256=hashes)
    assert len(paths)==704 and len(hashes)==11
    assert hashes==json.loads((D/'question_hashes.json').read_text())
    assert summary==json.loads((D/'replay.json').read_text())
    with (D/'hands.csv').open(encoding='utf-8-sig', newline='') as f:
        recorded=list(csv.DictReader(f))
    assert recorded==[{k:str(v) for k,v in row.items()} for row in out]
    print('Verified 704 scores and',len(out),'public hand observations.')

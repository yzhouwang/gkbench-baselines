"""Seal the fresh-world action-intervention sample before opening any game receipts."""
from collections import defaultdict
from pathlib import Path
import hashlib
import json

HERE = Path(__file__).resolve().parent
PANEL = HERE.parent/'match/panel.json'
SHA = '842eb60479bcdb7f3615b78e59f166772237af40b67bc857f50d4347d1db2a35'
DOMAIN = 'first-conflict-v1-frozen-policy-audit-20261202'
hashkey = lambda text: hashlib.sha256((DOMAIN + '/' + text).encode()).hexdigest()
if __name__ == '__main__':
    assert hashlib.sha256(PANEL.read_bytes()).hexdigest()==SHA
    groups=defaultdict(list)
    for q in json.loads(PANEL.read_bytes())['questions']:
        groups[q['specialty']].append(q)
    assert len(groups)==6 and all(len(v)==2 for v in groups.values())
    types=sorted(groups,key=hashkey)
    order=[sorted(groups[s],key=lambda q:hashkey(q['family']))[i]['id'] for i in (0,1) for s in types]
    plan=dict(panel_sha=SHA,domain=DOMAIN,order=order,max_families=8,worlds_primary=4,worlds_expanded=8,
        created='2026-12-02 13:42 HKT, before either prospective arm produced a paired receipt',
        inclusion='Each deal contributes its first actual action divergence only. At the first divergence both moves must be complete, matched in starting credit, post-decision credit, width and sampled worlds. Reject a deal if either policy previously had a soft/hard cutoff. Select slot 0 if eligible; otherwise try slot 1. At most one state per family, first 8 eligible in frozen family order (one per specialty in first wave). Selection reads actions and search metadata only.',
        endpoint='Paired new-world log score ratio against the frozen FanBudget root action. Each candidate uses the same four newly redrawn game worlds per state and the same published FanBudget (one thread, no cutoff) thereafter, initialized with the common post-decision bank, with only scrubbed observations. Equal family weight; report each state, W/T/L, positive-pair count, and exploratory paired family/world bootstrap. Expand all selected states from four to eight pairs before cutoff if possible; expanded findings secondary.',
        population='Conditional on these matched-first-divergence screens only; no extrapolation to all moves or all true deals.',
        sampler='SDK redraws conditional on visible state with historical public-end pin audit. Separate randomness for scoring-world simulations and independent validation decks. No exact posterior claimed for partially constrained random inserts.',
        cutoff_epoch=1796180000)  # overwritten below with experiment-local Hong Kong-time cutoff
    from datetime import datetime
    from zoneinfo import ZoneInfo
    plan['cutoff_epoch']=int(datetime(2026,12,2,14,37,tzinfo=ZoneInfo('Asia/Hong_Kong')).timestamp())
    path=HERE/'plan.json'
    if path.exists():assert json.loads(path.read_bytes())==plan
    else:path.write_text(json.dumps(plan,indent=2,ensure_ascii=False)+'\n')
    print('Pinned',hashlib.sha256(path.read_bytes()).hexdigest(),order)

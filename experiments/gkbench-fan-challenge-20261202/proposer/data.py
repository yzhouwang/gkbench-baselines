"""Extract training-only pairwise public and teacher targets."""
import hashlib
import json
import math
import csv
from collections import defaultdict
from pathlib import Path
import numpy as np
from challenger import features, HERE, WORK
from gkbench import engine
engine.setup()
from gkbench.referee import Referee
from ghl_uinet_prior import PublicPolicy

SIX = WORK/'gkbench-six-20261201'
QUESTIONS = json.loads((SIX/'bench/panel.json').read_bytes())['questions']
VALID = {q['id'] for q in QUESTIONS}
records = []
seen = set()
fair = defaultdict(lambda: defaultdict(list))
for row in csv.DictReader((SIX/'fairjudge/judged-rows.csv').open()):
    parts = row['key'].split('/')
    if parts[0]=='primary' and parts[1] in VALID:
        fair[row['key']][tuple(json.loads(row['candidate']))].append(float(row['ln_score']))
net = PublicPolicy(threads=1)
for q in QUESTIONS:
    qid=q['id']
    spec=json.loads((WORK/'gkbench-p3-full-20261201/questions'/f'{qid}.json').read_bytes())
    for kind, prefix in [('A','wall/A-fan_budget'),('B','oracle/B-oracle_proposer'),('D','oracle/D-oracle_full')]:
        for path in sorted((SIX/'headroom/receipts/primary'/prefix/qid).glob('*.json')):
            receipt = json.loads(path.read_bytes())
            ref=Referee(spec,receipt['seed'])
            matched = {}
            if kind=='A':
                matched={x['turn']:x for x in map(json.loads,(SIX/'headroom/matched/primary'/qid/f'{path.stem}.jsonl').read_text().splitlines())}
            for i,m in enumerate(receipt['moves']):
                score=m['metrics']
                vals={}
                key=f'primary/{qid}/{path.stem}/{i}'
                if kind=='A' and i in matched:
                    vals={tuple(json.loads(a)): v for a,v in matched[i]['judge_means'].items()}
                elif kind!='A' and 'oracle_vectors' in score:
                    vals={tuple(a): float(np.mean(v)) for a,v in score['oracle_vectors']}
                if len(vals)>2:
                    obs=ref.obs()
                    public_key=hashlib.sha256(json.dumps(obs,sort_keys=True).encode()).hexdigest()
                    if public_key not in seen:
                        seen.add(public_key)
                        legal=list(map(tuple,obs['legal']))
                        if 'uinet_probs' in score:
                            probs={tuple(a):p for a,p in zip(score['uinet_ranking'],score['uinet_probs'])}
                        else:
                            probs=dict(zip(legal,net.probabilities(obs)))
                        x=features(obs,legal,probs)
                        rec={'family':q['family'],'x':x.tolist(),'legal':legal,'menu':sorted(range(len(legal)),key=lambda j:(-probs[legal[j]],legal[j]))[:2],
                             'y':[math.log(max(1.,vals[a])) for a in legal], 'public':[None]*len(legal)}
                        if kind=='A' and key in fair:
                            for a,logs in fair[key].items():
                                rec['public'][legal.index(a)]=float(np.mean(logs))
                        records.append(rec)
                ref.step(tuple(m['action']))
    print(qid,len(records),flush=True)
(HERE/'examples.json').write_text(json.dumps(records,separators=(',',':')))

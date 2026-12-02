"""Replay each receipt with the original rules-67 native library in a fresh process."""
import hashlib
import json
import os
from pathlib import Path
import sys
import platform

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
stock=Path(os.environ['GKMS_ROOT'])/'GakumasCLI/native/build'/('libgkmscore.dylib' if platform.system()=='Darwin' else 'libgkmscore.so')
os.environ['GKMSCLIGPU_LIB']=os.environ['UINET_NATIVE_LIB']=str(stock)
from gkbench import engine
from gkbench.referee import Referee

def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    engine.setup()
    assert engine.provenance()['rules_version']==67 and Path(engine.native()[0].lib._name).resolve()==stock.resolve()
    panel={q['id']:q for q in read(HERE/'panel.json')['questions']}
    config=ROOT/'gkbench-p3-full-20261201/questions'
    replay=[]
    for p in sorted((HERE/'receipts/wall').glob('*/*/*.json')):
        d=read(p);q=panel[d['id']];src=config/(d['id']+'.json')
        assert q['seeds'][d['deal']]==d['seed'] and sha(src)==q['sha256']
        r=Referee(read(src),d['seed'])
        for row in d['moves']:
            act=tuple(row['action'])
            assert act in r.legal()
            r.step(act)
        assert r.finished and r.score==d['score']
        replay.append(dict(arm=d['arm'],id=d['id'],deal=d['deal'],moves=len(d['moves']),score=r.score,receipt_sha=sha(p)))
    assert len(replay)==60
    (HERE/'stock-replay.json').write_text(json.dumps({'kernel':sha(stock),'rules':67,'replay':replay},indent=2)+'\n')
    print(len(replay),'games;',sum(x['moves'] for x in replay),'moves')
if __name__=='__main__':main()

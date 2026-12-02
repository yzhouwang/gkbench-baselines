"""Replay each submitted practice trace through an independently loaded stock referee."""
import argparse
import hashlib
import json
import os
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
PANEL=HERE.parent/'panel.json'

def read(p):
    return json.loads(p.read_bytes())

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('arm',choices=('fan','draw','context'))
    args=parser.parse_args()
    stock=Path(os.environ['GKMS_ROOT'])/'GakumasCLI/native/build/libgkmscore.dylib'
    os.environ['GKMSCLIGPU_LIB']=os.environ['UINET_NATIVE_LIB']=str(stock)
    from gkbench import engine
    from gkbench.referee import Referee
    engine.setup()
    assert engine.provenance()['rules_version']==67 and Path(engine.native()[0].lib._name).resolve()==stock.resolve()
    panel=read(PANEL)['questions']; panel_sha=sha(PANEL)
    freeze=HERE/f'{args.arm}-freeze.json'
    inputs=read(freeze)
    for path, expected in inputs.items():
        if path not in ('engine','onnx'):
            assert sha(ROOT/path)==expected,path
    seal=sha(freeze)
    verified=[];failed=[]
    for q in panel:
        cfg=ROOT/'gkbench-p3-full-20261201/questions'/f"{q['id']}.json"
        assert sha(cfg)==q['sha256']
        for slot,seed in enumerate(q['seeds'][:1]):
            receipt=HERE/'receipts/wall'/args.arm/q['id']/f'{slot}.json'
            if not receipt.exists():
                failure=read(HERE/'errors'/args.arm/q['id']/f'{slot}.json')
                assert failure['manifest_sha']==seal
                failed.append({'id':q['id'],'slot':slot,'reason':failure['traceback'].splitlines()[-1]})
                continue
            d=read(receipt)
            assert (d['manifest_sha'],d['kernel_sha256'],d['scope_sha256'],d['id'],d['deal'],d['seed'],d['threads'],d['arm'])==(seal,inputs['engine'],panel_sha,q['id'],slot,seed,2,args.arm)
            ref=Referee(read(cfg),seed)
            for m in d['moves']:
                a=tuple(m['action'])
                assert a in ref.legal()
                ref.step(a)
            assert ref.finished and d['finished'] and d['replay_verified'] and ref.score==d['score']
            verified.append({'arm':args.arm,'id':q['id'],'seed':seed,'slot':slot,'score':ref.score,'moves':len(d['moves']),'receipt_sha':sha(receipt)})
    doc=dict(panel_sha=panel_sha,manifest_sha=seal,stock_sha=sha(stock),verified=verified,failed=failed)
    (HERE/f'verified-{args.arm}.json').write_text(json.dumps(doc,indent=2)+'\n')
    print(args.arm,len(verified),sum(x['moves'] for x in verified),len(failed))

if __name__=='__main__': main()

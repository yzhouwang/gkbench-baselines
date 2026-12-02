"""Official referee replay for budget-calibrated controllers, separate from study kernels."""
import argparse,hashlib,json,os
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
STOCK=Path(os.environ['GKMS_ROOT'])/'GakumasCLI/native/build/libgkmscore.dylib'
os.environ['GKMSCLIGPU_LIB']=os.environ['UINET_NATIVE_LIB']=str(STOCK)

def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--arms',nargs='+',required=True,choices=['on30','off30'])
    args=p.parse_args()
    from gkbench import engine
    from gkbench.referee import Referee
    engine.setup()
    assert engine.provenance()['rules_version']==67 and Path(engine.native()[0].lib._name).resolve()==STOCK.resolve()
    panel=HERE.parent/'fanbench/panel.json';panel_sha=sha(panel)
    frozen=sha(HERE/'freeze.json');rows=[];bad=[]
    for arm in args.arms:
        for q in read(panel)['questions']:
            cfg=ROOT/'gkbench-p3-full-20261201/questions'/(q['id']+'.json')
            assert sha(cfg)==q['sha256']
            for s,seed in enumerate(q['seeds']):
                path=HERE/'receipts/wall'/arm/q['id']/f'{s}.json'
                if not path.exists():
                    e=read(HERE/'errors'/arm/q['id']/f'{s}.json')
                    assert (e['arm'],e['id'],e['slot'],e['manifest_sha'])==(arm,q['id'],s,frozen)
                    bad.append(dict(arm=arm,id=q['id'],slot=s,error=e['traceback'].strip().splitlines()[-1]))
                    continue
                d=read(path)
                assert (d['id'],d['seed'],d['arm'],d['deal'],d['scope_sha256'],d['manifest_sha'])==(q['id'],seed,arm,s,panel_sha,frozen)
                ref=Referee(read(cfg),seed)
                for m in d['moves']:
                    legal=ref.legal();act=tuple(m['action']);assert act in legal
                    if len(legal)>1 and not m['metrics'].get('hard_timeout'):
                        meta=m['metrics']
                        assert (meta['enabled'],meta['requested_worlds'],meta['transitions_per_search'])==(arm=='on30',30,10000)
                    ref.step(act)
                assert ref.finished and ref.score==d['score'] and d['finished'] and d['replay_verified']
                rows.append(dict(arm=arm,id=q['id'],slot=s,score=ref.score,receipt_sha=sha(path),moves=len(d['moves'])))
    assert len(rows)+len(bad)==60*len(args.arms)
    dst=HERE/('stock-replay-'+'-'.join(args.arms)+'.json')
    dst.write_text(json.dumps(dict(verified=rows,failed=bad,stock_sha=sha(STOCK),panel_sha=panel_sha),indent=2)+'\n')
    print(len(rows),'stock-replayed',len(bad),'failed')

if __name__=='__main__':main()

"""Replay every completed public diagnostic deal in the original official native library."""
import hashlib,json,os
from pathlib import Path
from card_value import HERE
ROOT=HERE.parents[1]
stock=Path(os.environ['GKMS_ROOT'])/'GakumasCLI/native/build/libgkmscore.dylib'
os.environ['GKMSCLIGPU_LIB']=str(stock)
os.environ['UINET_NATIVE_LIB']=str(stock)
from gkbench import engine
from gkbench.referee import Referee

def main():
    engine.setup()
    assert engine.provenance()['rules_version']==67 and Path(engine.native()[0].lib._name).resolve()==stock.resolve()
    counts={};moves=0;fails=[];unique=set()
    for name in ['drift-games.jsonl','drift-extra-games.jsonl']:
        rows=[json.loads(s) for s in (HERE/name).open()]
        assert len(rows)==(240 if name=='drift-games.jsonl' else 1680)
        for row in rows:
            key=(row['id'],row['seed'],row['policy']);assert key not in unique;unique.add(key)
            if 'error' in row:fails.append(list(key)+[row['error']]);continue
            cfg=json.loads((ROOT/'gkbench-p3-full-20261201/questions'/(row['id']+'.json')).read_bytes())
            ref=Referee(cfg,row['seed'])
            for action in row['moves']:
                assert tuple(action) in ref.legal()
                ref.step(tuple(action));moves+=1
            assert ref.finished and ref.score==row['score']
            counts[row['policy']]=1+counts.get(row['policy'],0)
    out=dict(rules=67,stock_kernel_sha=hashlib.sha256(stock.read_bytes()).hexdigest(),verified_games=counts,moves=moves,failed=fails)
    (HERE/'stock-replay.json').write_text(json.dumps(out,indent=2)+'\n');print(counts,moves)
if __name__=='__main__':main()

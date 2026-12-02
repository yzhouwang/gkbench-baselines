"""Run the released public observation network again on one frozen seed per family."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import os,json,zlib,base64,multiprocessing
HERE=Path(__file__).resolve().parent
os.environ['GKMSCLIGPU_LIB']=os.environ['UINET_NATIVE_LIB']=str(Path(os.environ['GKMS_ROOT'])/'GakumasCLI/native/build/libgkmscore.dylib')
from generate import read,config,init,policy
from verify import export_to,state_struct
from gkbench.referee import Referee
def check(q):
    init()
    data=read(HERE/'games'/q['family']/'0.json');b=Referee(config(q['id']),data['seed']).battle
    stats=Counter(natural_games=1)
    by={row['decision']:(row,e) for row,e in zip(data['rows'],data['evidence'])}
    for i,m in enumerate(data['moves_a']):
        assert tuple(m)==policy(b)[1]
        stats['natural_actions']+=1
        if i in by:
            r,e=by[i];post=e['post'];branch=b.clone();export_to(branch,state_struct(branch,zlib.decompress(base64.b64decode(post['state']))))
            branch.steps=post['step'];branch._turn=post['turn'];branch.played=post['played']
            stats['alternate_continuations']+=1
            for new in e['moves_b']:
                assert tuple(new)==policy(branch)[1],(q['id'],i,new)
                stats['alternate_actions']+=1;branch.step(tuple(new))
            assert branch.finished and branch.score==r['score_b']
        b.step(tuple(m))
    assert b.score==data['score_a'];return stats
if __name__=='__main__':
    qs=read(HERE/'manifest.json')['questions'];res=Counter()
    with ProcessPoolExecutor(2,mp_context=multiprocessing.get_context('spawn')) as pool:
        for stats in pool.map(check,qs):res.update(stats)
    (HERE/'public-policy-check.json').write_text(json.dumps(dict(res),indent=2)+'\n')
    print(dict(res))

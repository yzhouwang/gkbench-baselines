"""Review cases where reordering the grave before the entire action does not reproduce the in-action swap."""
from collections import Counter
from pathlib import Path
import base64,zlib,json,os
from verify import original_swap,export_to,state_struct
from generate import HERE,ROOT,read,config
from gkbench import engine
from gkbench.referee import Referee
def main():
    from npc_runtime import install
    engine.setup();install();mismatches=[]
    for q in read(HERE/'manifest.json')['questions']:
        for s in range(2):
            g=read(HERE/'games'/q['family']/f'{s}.json')
            b=Referee(config(g['id']),g['seed']).battle
            rows={r['decision']:(r,e) for r,e in zip(g['rows'],g['evidence'])}
            for i,m in enumerate(g['moves_a']):
                if i in rows:
                    r,e=rows[i];a=tuple(m);alternative=original_swap(b,a,r,e)
                    if alternative is not None:
                        post=e['post'];expected=b.clone()
                        export_to(expected,state_struct(expected,zlib.decompress(base64.b64decode(post['state']))))
                        expected.steps=post['step'];expected._turn=post['turn'];expected.played=post['played']
                        if expected.session.portable_bytes()!=alternative.session.portable_bytes():
                            screen=expected.obs();other=alternative.obs()
                            mismatches.append(dict(question=q['id'],family=q['family'],seed=g['seed'],index=i,action=m,
                                diff_fields=[k for k in screen if screen[k]!=other[k]],
                                correct_after_rng=expected.session.deck.rng.state,
                                before_action_alternative_rng=alternative.session.deck.rng.state))
                b.step(tuple(m))
    (HERE/'pregrave-diagnostic.json').write_text(json.dumps(mismatches,indent=2)+'\n');print(mismatches)
if __name__=='__main__':main()

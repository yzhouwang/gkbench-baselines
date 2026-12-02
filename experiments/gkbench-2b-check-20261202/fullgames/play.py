"""Use local, identity-checked 2B and the rules-67 referee. Scores are read only for the final comparison."""
from common import *
import argparse
import os
import time
import urllib.error
from types import SimpleNamespace
from ghl_models import GHLV3, SystemOneClient
ENDPOINT=os.environ['GK2B_URL']

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('policy',choices=['legacy','alltypes'])
    args=parser.parse_args()
    setup()
    selection=read(HERE/'selection.json')
    assert selection['panel_sha']==digest(PANEL)
    ref_engine=Path(os.environ['GKMSCLIGPU_LIB'])
    questions={q['id']:q for q in read(PANEL)['questions']}
    if args.policy=='legacy':
        model=GHLV3(base_url=ENDPOINT,honor_budget=False,timeout=90)
        assert digest(OLD/'ghl_logic_bridge.mjs')==selection['legacy_bridge_sha']
        build_sha=digest(OLD/'ghl_models.py')
    else:
        sys.path.insert(0,str(HERE.parent))
        from public_2b import choose, client as alltypes_client
        client=alltypes_client()
        build_sha=digest(HERE.parent/'public_2b.py')
    policy_id='legacy-v3' if args.policy=='legacy' else 'alltypes-'+os.environ['GK2B_MODEL']
    paired_rows=selection[args.policy][::2]+selection[args.policy][1::2]
    for row in paired_rows:
        q=questions[row['q']]
        seed=row['seed'];slot=row['slot']
        assert q['seeds'][slot]==seed
        out=HERE/policy_id/f"{q['id']}-{slot}.json"
        if out.exists():
            prior=read(out)
            assert prior['build_sha']==build_sha and prior['selection_sha']==digest(HERE/'selection.json') and prior['seed']==seed and prior['runtime']==os.environ['GK2B_RUNTIME']
            if prior['finished'] or prior['error']['kind']=='ValueError': continue
        ref=referee(q,slot)
        receipt=dict(**row,policy=policy_id,engine_sha=digest(ref_engine),build_sha=build_sha,selection_sha=digest(HERE/'selection.json'),moves=[],runtime=os.environ['GK2B_RUNTIME'], runner_sha=digest(Path(__file__)))
        try:
            if args.policy=='legacy':
                model.begin(SimpleNamespace(loadout=ref.loadout_public))
                health=model.client.health_snapshot
            else:
                health=client.check_identity()
            receipt['health']={k:health.get(k) for k in ('model','device','base_model','checkpoint','dtype')}
            while not ref.finished:
                start=time.monotonic()
                obs=ref.obs()
                if len(obs['legal'])==1:
                    action=tuple(obs['legal'][0])
                    extra={}
                elif args.policy=='legacy':
                    decision=model.decide(SimpleNamespace(obs=obs,loadout=ref.loadout_public,budget=10))
                    action=tuple(decision.action);extra=decision.meta
                else:
                    action,extra=choose(obs,ref.loadout_public)
                assert action in ref.legal()
                wall=time.monotonic()-start
                receipt['moves'].append(dict(action=action,legal=len(obs['legal']),wall=wall,**{k:extra[k] for k in ('input_tokens','server_latency_ms','fallback','choice','confidence','probabilities') if k in extra}))
                ref.step(action)
            receipt['score']=ref.score
        except (ValueError,TimeoutError,ConnectionError,urllib.error.HTTPError) as e:
            receipt['error']=dict(kind=type(e).__name__,detail=str(e))
        receipt['finished']=ref.finished
        write(out,receipt)
        print(q['id'],slot,'done' if ref.finished else receipt['error'],len(receipt['moves']),flush=True)
    if args.policy=='legacy':
        model.close()
if __name__=='__main__': main()

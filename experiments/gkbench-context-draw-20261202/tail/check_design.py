from common import *

def main():
    p=ROOT/'gkbench-context-draw-20261202/tail'
    stage=p/'extension'
    cases=read(stage/'cases.json'); oldcases=read(PAST/'examples/cases.json')
    prevdraw={json.loads(line)['public_hash'] for line in (PAST/'labels/pairs.jsonl').open()}
    olddraw={r['rng'] for g in read(PAST/'examples/paired.json') for r in g['rows']}
    extseeds={c['seed'] for c in cases}
    train={s for q in read(PAST/'labels/manifest.json')['questions'] for s in q['seeds']}
    prior={s for q in read(PAST/'bench/panel.json')['questions'] for s in q['seeds']}
    assert not extseeds.intersection(train | prior) and len(extseeds)==8
    assert not {c['public_hash'] for c in cases}.intersection(prevdraw | {c['public_hash'] for c in oldcases})
    assert {c['family'] for c in cases}==set(read(PAST/'labels/manifest.json')['dev_families'])
    m=read(stage/'manifest.json');base=read(p/'manifest.json')
    def sample(folder,jobs):
        result=[]
        for j in jobs:
            f=folder/'states'/j['path']
            assert sha(f)==j['sha']
            result.append(read(f)['rng'])
        assert len(result)==len(set(result))
        return set(result)
    new=sample(stage,m['jobs'])
    assert not new.intersection(olddraw|sample(p,base['jobs']))
    codes=[p/f for f in ['run.py','analyze.py','common.py','prepare.py','inverse_check.py','select_extension.py','check_design.py','render.py','predict.py','env.sh']]
    codes += [ROOT/'gkbench-baselines-release/algorithms'/f for f in ('ghl_p3.py','ghl_fan_budget.py','ghl_neural_top_two.py','ghl_public_history_p3.py','ghl_uinet_prior.py','ghl_fan_weights.json')]
    codes.extend([PAST/'examples/repeated_draws.py',PAST/'labels/generate.py',Path('/private/tmp/gkbench-p3-sdk-20261201/gkbench/worlds.py'),Path('/private/tmp/gkbench-p3-sdk-20261201/gkbench/referee.py')])
    write(stage/'scope.json',dict(
            jobs=len(new),different_from_old_training_and_demonstration_rng=True,distinct_label_screen_hashes=len(prevdraw),
            old_screen_hash_overlaps=0,initial_seed_overlaps=0,collections=sorted({c['collection'] for c in cases}),
            plans=sorted({c['plan'] for c in cases}),rules=67,
            sources={str(x.relative_to(ROOT)) if x.is_relative_to(ROOT) else str(x):sha(x) for x in codes},
            panel=sha(stage/'manifest.json'),frozen_models=sha(stage/'frozen-predictions.json'),
            uinet_sha=sha(ROOT/'third_party/gkmsuinet/repo/model/gkms_uinet.onnx')))
if __name__=='__main__':main()

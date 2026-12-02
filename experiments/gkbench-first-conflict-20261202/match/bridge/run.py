"""Run the first challenger move with the published FanBudget suffix on the original deals."""
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import json
import multiprocessing as mp
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
MATCH = HERE.parent
STUDY = MATCH.parent
sys.path.insert(0, str(STUDY/'fair'))
import audit


def protocol():
    inputs = [HERE/'run.py', STUDY/'fair/freeze.json', MATCH/'first-divergences.json',
              MATCH/'panel.json', MATCH/'freeze-base.json', MATCH/'freeze-first.json']
    names = {str(p.relative_to(STUDY)): audit.fj.sha(p) for p in inputs}
    return dict(selection='Post-hoc after full-game and fresh conditional results; every first action divergence, no performance filter.',
                worlds='True original card deal and game RNG, no deck resampling; live policy receives publicly scrubbed worlds only.',
                released='36c111ff452be8307806d17440698fe3d2ae5645', threads=2, scorer_deadline=None,
                population='24 original deals; two unchanged log legs for 14 action-identical games.',
                inputs=names)


def compute(case):
    audit.setup()
    from ghl_fan_budget import FanBudget
    audit.fj._G.update(fan=FanBudget(threads=2),threads=2)
    q,slot,turn=case['id'],case['slot'],case['turn']
    doc,ref,_=audit.build(q,slot,turn)
    before=hashlib.sha256(audit.fj._screen(ref).encode()).hexdigest()
    frozen=next(row for row in audit.read(MATCH/'first-divergences.json') if (row['id'],row['slot'])==(q,slot))
    assert before==frozen['public_screen_sha256'] and turn==frozen['decision_index']
    assert case['eligible'] and case['base']==frozen['base_action'] and case['first']==frozen['first_action']
    assert frozen['evidence_raw_same'] and not any(frozen['cutoff'])
    for arm in ('base','first'):
        record=audit.read(audit.game_path(arm,q,slot))
        assert case['fingerprints'][arm]==audit.fj.sha(audit.game_path(arm,q,slot))
        assert all(not m['metrics'].get('cutoff') and not m['metrics'].get('hard_timeout') for m in record['moves'])
    # The fair audit already independently checked complete original FanBudget suffixes on eight of these deals.
    control_path=audit.out_path(case,-1)
    if control_path.exists():
        control=audit.read(control_path)
        provenance=dict(reused_fair_control=str(control_path.relative_to(STUDY)),sha256=audit.fj.sha(control_path))
    else:
        control=audit.test_true(case)
        provenance=dict(rerun_here=True)
    assert control['key']==case['key'] and all(control['checks'].values()) and not control['baseline_interrupted_later']
    true=audit.fj.as_true_game(ref,ref.battle.session.clone())
    assert audit.fj.deck_hash(true)==audit.fj.deck_hash(ref)
    hybrid=audit.fj.continue_game(true,doc,case['first'],case['bank'],full_trace=True)
    assert true.finished and not hybrid['cutoffs']
    path=HERE/'rows'/(case['key']+'.json')
    output=dict(case=case,public_screen_sha256=before,base=doc['score'],first=record['score'],
                hybrid=hybrid,kernel=audit.fj._G['kernel'],baseline_control=dict(**provenance,**control['checks']),
                rule=67,threads=2,scope_sha256=audit.fj.sha(HERE/'protocol.json'))
    audit.write(path,output)
    return case['key'],doc['score'],hybrid['score'],record['score']


def main():
    target=HERE/'protocol.json'
    if target.exists():
        assert audit.read(target)==protocol()
    else:
        audit.write(target,protocol())
    panel=audit.read(MATCH/'panel.json')
    cases=[audit.classify(q['id'],slot) for q in panel['questions'] for slot in (0,1)]
    cases=[c for c in cases if c['status']!='identical']
    assert len(cases)==10 and all(c['eligible'] for c in cases)
    with ProcessPoolExecutor(max_workers=2,mp_context=mp.get_context('spawn')) as pool:
        running=[pool.submit(compute,c) for c in cases if not (HERE/'rows'/(c['key']+'.json')).exists()]
        for task in as_completed(running):
            print(*task.result(),flush=True)


if __name__=='__main__':
    main()

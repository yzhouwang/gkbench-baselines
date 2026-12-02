"""Compare the first action-tuple difference and its public successor on two stock referees."""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIGS = HERE.parent / 'gkbench-p3-full-20261201/questions'
STOCK = Path(os.environ['GKMS_ROOT']) / 'GakumasCLI/native/build/libgkmscore.dylib'
os.environ['GKMSCLIGPU_LIB'] = os.environ['UINET_NATIVE_LIB'] = str(STOCK)
from gkbench import engine
from gkbench.referee import Referee

def read(path):
    return json.loads(path.read_bytes())

def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()

def public_action(obs, action):
    kind = action[0]
    if kind in ('play', 'drink'):
        items = obs['hand' if kind == 'play' else 'drinks']
        assert len(action) == 2 and 0 <= action[1] < len(items)
        return [kind, items[action[1]]]
    return list(action)

def slot_invariant(obs):
    # Every field outside these three is left intact, including the order of played cards.
    # Sorted lists preserve duplicate/empty counts. Unsupported indexed actions are left literal.
    out = dict(obs)
    for key in ('hand', 'drinks'):
        out[key] = sorted(obs[key], key=digest)
    out['legal'] = sorted((public_action(obs, a) for a in obs['legal']), key=digest)
    return out

def relation(left, right):
    if left == right:
        return 'exact'
    if slot_invariant(left) == slot_invariant(right):
        return 'slot_only'
    return 'different'

def changed_keys(left, right):
    return sorted(k for k in set(left) | set(right) if left.get(k) != right.get(k))

def audit_game(config, seed, runs):
    referees = [Referee(config, seed), Referee(config, seed)]
    moves = [[tuple(m['action']) for m in d['moves']] for d in runs]
    result = {'tuple_diverged': False}
    for index, actions in enumerate(zip(*moves)):
        if not result['tuple_diverged'] and actions[0] == actions[1]:
            for ref, action in zip(referees, actions):
                ref.step(action)
            continue
        before = [ref.obs() for ref in referees]
        choices = [public_action(ob, act) for ob, act in zip(before, actions)]
        if not result['tuple_diverged']:
            assert before[0] == before[1]
            same_item = (choices[0] == choices[1] and actions[0][0] in ('drink', 'play'))
            result = {'tuple_diverged': True, 'first_index': index, 'turn': before[0]['exam']['turn'],
                      'current_score': before[0]['num']['score'], 'actions': actions, 'public_items': choices,
                      'identical_item_different_slot': same_item}
        for ref, action in zip(referees, actions):
            assert action in ref.legal()
            ref.step(action)
        after = [ref.obs() for ref in referees]
        state_relation = relation(*after)
        if index == result['first_index']:
            result.update(next_observation=state_relation, next_different_fields=changed_keys(*after),
                          next_slot_invariant_different_fields=changed_keys(*map(slot_invariant, after)),
                          next_observation_hashes=list(map(digest, after)))
        if choices[0] != choices[1] or state_relation == 'different':
            result.update(first_distinct_public_action_or_outcome=index,
                          first_substantive_actions=choices,
                          first_substantive_event='different_action' if choices[0] != choices[1] else 'different_public_successor')
            return result
    # Both arms ended in lockstep if all semantically equivalent decisions were exhausted.
    assert len(moves[0]) == len(moves[1]) and all(ref.finished for ref in referees)
    assert all(ref.score == src['score'] for ref, src in zip(referees, runs))
    result['first_distinct_public_action_or_outcome'] = None
    return result

def main():
    engine.setup()
    stock_sha = sha256(STOCK.read_bytes()).hexdigest()
    assert engine.provenance()['rules_version'] == 67
    assert Path(engine.native()[0].lib._name).resolve() == STOCK.resolve()
    rows = []; tally = {}; filenames = {}
    for suite, panel_dir, arms in [('fanbench','fanbench',('priced','fan')), ('fanreplica','fanreplica',('priced','fan')),
                                   ('bench','bench',('on','off')), ('replication','fanbench',('on','off'))]:
        base = HERE / suite
        checks = read(base / ('stock-replay-fan-on-off-matched.json' if suite == 'bench' else 'stock-replay.json'))
        assert checks.get('stock_kernel_sha', checks.get('stock', checks.get('kernel'))) == stock_sha
        hashes = {(v.get('id',v.get('qid')), v['slot'],v['arm']): v['receipt_sha'] for v in checks['verified']}
        counts = Counter()
        for q in read(HERE / panel_dir / 'panel.json')['questions']:
            path = CONFIGS / (q['id']+'.json'); assert sha256(path.read_bytes()).hexdigest()==q['sha256']
            cfg=read(path)
            for slot, seed in enumerate(q['seeds']):
                runs = []
                for arm in arms:
                    receipt = base / 'receipts/wall' / arm / q['id'] / f'{slot}.json'
                    assert sha256(receipt.read_bytes()).hexdigest() == hashes[q['id'],slot,arm]
                    run=read(receipt); assert (run['seed'],run['arm'],run['id']) == (seed,arm,q['id']); runs.append(run)
                r = dict(study=suite, arms=arms, id=q['id'], collection=q['collection'], family=q['family'],
                         slot=slot, seed=seed, scores=[d['score'] for d in runs], **audit_game(cfg,seed,runs))
                rows.append(r); counts['pairs'] += 1
                if r['tuple_diverged']:
                    counts['tuple_diverged'] += 1
                    if r['identical_item_different_slot']:
                        counts['same_item_'+r['actions'][0][0]] += 1
                        counts['same_item_successor_'+r['next_observation']] += 1
                        counts['same_item_then_'+('later_substantive' if r['first_distinct_public_action_or_outcome'] is not None else 'never_substantive')] += 1
                    counts['first_successor_'+r['next_observation']] += 1
                if r['first_distinct_public_action_or_outcome'] is not None:
                    counts['substantive_diverged'] += 1
        tally[suite] = dict(counts)
    assert len(rows)==185
    total=Counter()
    for counts in tally.values(): total.update(counts)
    result=dict(rules=67, stock_sha=stock_sha, meaning='Compare public item identity including all UIObs card fields and drink ID. Exact = identical full immediate UIObs. Slot-only = same full UIObs after permuting hand and drink order and resolving legal indexed actions to public items. Neither guarantees equivalent future private state or whole policy. first_distinct_public_action_or_outcome follows actual recorded arms until a selected public item differs or the normalized public successors differ. The two architectures share 60 deals.', by_study=tally, all_architecture_deal_pairs=dict(total), rows=rows)
    (HERE/'semantic-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(tally,ensure_ascii=False));print(json.dumps(dict(total)));print(json.dumps([r for r in rows if r['study']=='fanbench' and r['id']=='AS-5FKYASRK'],ensure_ascii=False))

if __name__ == '__main__':
    main()

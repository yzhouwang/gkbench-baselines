"""Rebuild a fixed fan-allocation panel and compare control, shadow and published decisions."""
from pathlib import Path
import hashlib
import json
import random
from types import SimpleNamespace

from policy import BaseFan, FirstConflictFan, FanBudget
from gkbench import engine
from gkbench.referee import Referee
from gkbench.worlds import export_world, import_world

HERE = Path(__file__).resolve().parent
WS = HERE.parent
PANEL = [('AS-2JMM58RD', 0, 0), ('AS-2JMM58RD', 0, 32), ('AS-2REWJHRC', 0, 21),
         ('AS-2REWJHRC', 1, 23), ('AS-43ZNEAEE', 0, 44)]


def main():
    engine.setup()
    published, control, challenge = [k(threads=2) for k in (FanBudget, BaseFan, FirstConflictFan)]
    records = []
    for qid, slot, index in PANEL:
        question = json.loads((WS/'gkbench-p3-full-20261201/questions'/f'{qid}.json').read_text())
        rec = json.loads((WS/'gkbench-six-20261201/fusion/receipts/primary/wall/fan_budget'/qid/f'{slot}.json').read_text())
        ref = Referee(question, rec['seed'])
        for move in rec['moves'][:index]:
            ref.step(tuple(move['action']))
        obs = ref.obs()
        seed = rec['seed']
        sample = export_world(ref.sample_world(random.Random(f'p4:scrub:{qid}:{seed}:{index}')))
        ctx = SimpleNamespace(obs=obs, worlds=lambda n: [import_world(sample)])
        bank = rec['moves'][index]['metrics']['initial_credit']
        for algo in (published, control, challenge):
            algo.bank = bank
        orig, base, new = [algo.decide(ctx) for algo in (published, control, challenge)]
        assert orig.action == base.action and all(base.meta[k] == v for k,v in orig.meta.items()), (qid, index, orig, base)
        assert base.meta['shadow_action'] == base.action
        assert base.meta['shadow_root_values'] == orig.meta['root_values']
        assert base.meta['native_expansions'] > 0 and base.meta['native_rollouts'] > 0
        if new.meta['shadow_comparable']:
            assert new.meta['shadow_root_values'] == orig.meta['root_values'], (qid, index, orig, new)
            assert new.meta['shadow_action'] == orig.action
            assert challenge.bank == published.bank
        row = dict(question=qid, deal=slot, decision=index, allocation=base.meta['allocation'], worlds=base.meta['sampled_worlds'],
                   parity=True, published_action=orig.action, new_action=new.action, comparable=new.meta['shadow_comparable'],
                   old_values=base.meta['root_values'], new_values=new.meta['root_values'], old_native=base.meta['native_searches'],
                   new_native=new.meta['native_searches'], old_expansions=base.meta['native_expansions'], new_expansions=new.meta['native_expansions'],
                   first_conflicts=new.meta['first_conflicts'], internal_flips=new.meta['first_flips'])
        print(qid, index, row['allocation'], row['worlds'], row['old_native'], row['new_native'], flush=True)
        records.append(row)
    assert len({(r['allocation'], r['worlds']) for r in records}) == 5
    assert all(r['comparable'] for r in records)
    doc = dict(policy_sha256=hashlib.sha256((HERE/'policy.py').read_bytes()).hexdigest(), published_git='36c111ff452be8307806d17440698fe3d2ae5645', checks=records)
    (HERE/'parity.json').write_text(json.dumps(doc,indent=2)+'\n')


if __name__ == '__main__':
    main()

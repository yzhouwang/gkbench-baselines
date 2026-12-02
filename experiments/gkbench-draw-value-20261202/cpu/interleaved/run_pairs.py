"""Re-run the frozen Mac paired CPU test with balanced arm order."""
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import json
import multiprocessing as mp
import os
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from capped import CappedPolicy, base, run, runner, scorer


def retain(path, data):
    if path.exists():
        assert path.read_bytes() == data, path
    else:
        path.write_bytes(data)


def fixed_inputs():
    digests = {}
    for arm in ('fan', 'draw'):
        source = HERE.parent / f'{arm}-freeze.json'
        files = base.read(source)
        for key, wanted in files.items():
            path = {'engine': os.environ['GKMSCLIGPU_LIB'],
                    'uinet': os.environ['GKMS_UINET_MODEL']}.get(key, run.ROOT / key)
            assert runner.sha(Path(path)) == wanted, key
        retain(HERE / source.name, source.read_bytes())
        digests[arm] = runner.sha(source)
    assert runner.sha(run.PANEL) == run.DIGEST
    return digests


def order_for(q):
    return hashlib.sha256(f'mac-draw-crossover-v1/{q["family"]}'.encode()).hexdigest()


def pair_job(entry, digests):
    q, arms = entry
    base.HERE, base.STUDY, base.PANEL_SHA = HERE, run.PANEL, run.DIGEST
    base.scorer = scorer
    runner.IsolatedPolicy = CappedPolicy
    dest = HERE / 'receipts'
    events = []
    for arm in arms:
        begin = time.time_ns()
        result = base.play(((q, 0, arm, 'wall', 2, dest), digests[arm]))
        if result[-1] != 'done':
            raise RuntimeError(result)
        events.append({'arm': arm, 'start_ns': begin, 'end_ns': time.time_ns()})
        print(*result, flush=True)
    runner.write(HERE / 'timing' / (q['id'] + '.json'), events)


def main():
    digests = fixed_inputs()
    questions = sorted(base.read(run.PANEL)['questions'], key=order_for)
    assert len(questions) == len({q['family'] for q in questions}) == 31
    entries = [(q, ('fan','draw') if i % 2 == 0 else ('draw','fan'))
               for i, q in enumerate(questions)]
    schedule = [dict(id=q['id'], family=q['family'], collection=q['collection'], seed=q['seeds'][0],
                     hash=order_for(q), arms=arms) for q, arms in entries]
    protocol = dict(workers=2, threads_per_policy=2, slot=0, panel_sha=run.DIGEST, manifests=digests,
                    schedule=schedule, runner_sha=runner.sha(Path(__file__)))
    retain(HERE / 'schedule.json', (json.dumps(protocol, indent=2) + '\n').encode())
    with ProcessPoolExecutor(2, mp_context=mp.get_context('spawn')) as pool:
        futures = [pool.submit(pair_job, entry, digests) for entry in entries
                   if not (HERE / 'timing' / (entry[0]['id'] + '.json')).exists()]
        for future in as_completed(futures):
            future.result()


if __name__ == '__main__':
    main()

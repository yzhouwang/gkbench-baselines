"""Time one decision at a time with two native threads. Store every world's score for cross-host comparison."""
import argparse
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import socket
import sys
from time import perf_counter, process_time
from types import SimpleNamespace
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import policy
from gkbench.worlds import import_world


def digest_file(p):
    return sha256(Path(p).read_bytes()).hexdigest()


def run(output, repeats):
    data = json.loads((HERE/'public-inputs.json').read_text())
    arms = {'base':policy.BaseFan(threads=2), 'first':policy.FirstConflictFan(threads=2)}
    original = policy.run_batch
    receipts = []
    for rep in range(-1, repeats):
        for index, item in enumerate(data):
            state = base64.b64decode(item['world'])
            ctx = SimpleNamespace(obs=item['obs'], worlds=lambda n:[import_world(state)])
            order = ('base','first') if (rep+index)%2==0 else ('first','base')
            for arm in order:
                model = arms[arm]
                model.bank = item['bank']
                vectors = []
                def trace(*args, **kwargs):
                    values, old, stats = original(*args, **kwargs)
                    vectors.append([[a,v,old[a]] for a,v in values.items()])
                    return values, old, stats
                with patch.object(policy, 'run_batch', trace):
                    start_cpu, start_wall = process_time(), perf_counter()
                    decision = model.decide(ctx)
                    wall, cpu = perf_counter()-start_wall, process_time()-start_cpu
                assert not decision.meta['cutoff'] and decision.meta['shadow_comparable']
                counters = {k:decision.meta.get(k,0) for k in ('native_searches','native_expansions','native_rollouts','world_actions','first_conflicts','first_flips')}
                receipts.append(dict(id=item['id'], rep=rep, order=order, arm=arm, action=decision.action, counters=counters, vectors=vectors,
                                     seconds=wall, cpu_seconds=cpu, native_seconds=decision.meta.get('native_elapsed_seconds_sum',0)))
        print('completed round',rep, flush=True)
    out = dict(host=socket.gethostname(), platform=platform.platform(), python=platform.python_version(),
               sha256_policy=digest_file(HERE.parent/'policy.py'), sha256_inputs=digest_file(HERE/'public-inputs.json'),
               sha256_runner=digest_file(__file__), loads=os.getloadavg(), sha256_kernel=digest_file(os.environ['GKMSCLIGPU_LIB']),
               native_threads=2, repetitions=repeats, warmup_rounds_discarded=1, rows=receipts)
    output.write_text(json.dumps(out, ensure_ascii=False)+'\n')


if __name__ == '__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('output',type=Path)
    ap.add_argument('--repeats',type=int,default=4)
    args=ap.parse_args()
    run(args.output.resolve(), args.repeats)

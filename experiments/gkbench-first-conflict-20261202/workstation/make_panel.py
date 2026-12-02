"""Freeze the five public real-screen inputs from the native parity check."""
import base64
import json
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from verify_published import PANEL, WS
from gkbench import engine
from gkbench.referee import Referee
from gkbench.worlds import export_world


def main():
    engine.setup()
    panel = []
    for qid, slot, step in PANEL:
        rec = json.loads((WS/'gkbench-six-20261201/fusion/receipts/primary/wall/fan_budget'/qid/f'{slot}.json').read_text())
        seed = rec['seed']
        q = json.loads((WS/'gkbench-p3-full-20261201/questions'/f'{qid}.json').read_text())
        ref = Referee(q, seed)
        for move in rec['moves'][:step]:
            ref.step(tuple(move['action']))
        scrubbed = ref.sample_world(random.Random(f'p4:scrub:{qid}:{seed}:{step}'))
        panel.append(dict(id=f'{qid}.{slot}.{step}', obs=ref.obs(), bank=rec['moves'][step]['metrics']['initial_credit'],
                          world=base64.b64encode(export_world(scrubbed)).decode('ascii')))
    (HERE/'public-inputs.json').write_text(json.dumps(panel, ensure_ascii=False)+'\n')


if __name__ == '__main__':
    main()

"""One same-deal arm-by-arm Mac duplicate, excluded from the prospective score panel."""
import json
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import run_confirm as bench

def main():
    bench.seal()
    question=json.loads(bench.PANEL.read_bytes())['questions'][1]
    for arm in ('first','base12','base'):
        out=HERE/'mac'
        target=out/'wall'/arm/question['id']/'0.json'
        if not target.exists():
            print(*bench.one((question,0,arm,'wall',2,out)),flush=True)

if __name__=='__main__':
    main()

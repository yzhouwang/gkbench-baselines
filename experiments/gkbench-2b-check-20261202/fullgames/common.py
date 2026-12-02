import hashlib
import json
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
DEV = HERE.parents[1]
OLD = DEV / 'gkbench-submission-20261115/algorithms'
PREVIOUS = DEV / 'gkbench-context-draw-20261202'
PANEL = PREVIOUS / 'bench/panel.json'
sys.path[:0] = [str(OLD), str(DEV / 'gkbench-p3-full-20261201')]
from gkbench import engine
from gkbench.referee import Referee

def read(p):
    return json.loads(p.read_bytes())

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def write(p, contents):
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix('.tmp')
    tmp.write_text(json.dumps(contents, ensure_ascii=False, indent=2)+'\n')
    tmp.replace(p)

def referee(q, slot):
    path = DEV / f"gkbench-p3-full-20261201/questions/{q['id']}.json"
    assert digest(path) == q['sha256']
    return Referee(read(path), q['seeds'][slot])

def setup():
    from npc_runtime import install
    engine.setup()
    install()
    assert engine.provenance()['rules_version'] == 67

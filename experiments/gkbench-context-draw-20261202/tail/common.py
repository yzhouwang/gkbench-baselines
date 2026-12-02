import base64
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import sys
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PAST = ROOT / "gkbench-draw-value-20261202"
if os.environ.get("GK_TAIL_PANEL") == "extension":
    HERE = HERE / "extension"
sys.path[:0] = [str(PAST / "examples"), str(ROOT / "gkbench-information-penalty-20261202/bench")]
from repeated_draws import Referee, source, set_rng
import play as previous

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read(path):
    return json.loads(path.read_bytes())

def write(path, value):
    previous.runner.write(path, value)

def obs(b):
    return dict(b.obs(), i=b.steps)

def original(c):
    r=Referee(source.config(c['id']),c['seed'])
    if c.get("prefix_file"):
        moves=read(HERE / c["prefix_file"])["moves"]
    else:
        moves=read(PAST / "labels/games" / c["family"] / "0.json")["moves_a"]
    for m in moves[:c["decision"]]:
        r.step(tuple(m))
    assert source.digest(source.enc(r.obs()))==c['public_hash']
    return r

def pack(b):
    raw=bytes(b.session._export())
    return dict(state=base64.b64encode(zlib.compress(raw)).decode(), digest=hashlib.sha256(raw).hexdigest(),
                obs=source.digest(source.enc(obs(b))), played=b.played, turn=b._turn, steps=b.steps)

def restore(c, snap):
    ref=original(c)
    b=ref.battle;s=b.session
    raw=zlib.decompress(base64.b64decode(snap['state']))
    assert hashlib.sha256(raw).hexdigest()==snap['digest']
    state=type(s._export()).from_buffer_copy(raw)
    s._lib.gk_import(s._core,C.byref(state),C.byref(s._round.md),C.byref(s._round.rd))
    s._dirty()
    b._turn=snap['turn'];b.steps=ref.decisions=snap['steps'];b.played=snap['played'].copy()
    ref._log_len=len(ref._log())
    assert pack(b)==snap
    return ref

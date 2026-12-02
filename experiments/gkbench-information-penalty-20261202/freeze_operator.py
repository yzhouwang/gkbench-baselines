"""Seal the research operator and the external engine sources used in this local build."""
import hashlib
import json
import os
from pathlib import Path

HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
files=[
    "protocol.md","penalty_policy.py","intervention.py","calibrate.py","calibration.json","calibration-adjusted.json",
    "native/penalty_native.py","native/build.py","native/draw.h","native/api.h","native/libgkmscore-info.dylib",
    "value/fit.py","value/model.json","value/card_value.py",
    "bench/operator_env.sh","bench/matched-design.md","bench/play_matched.py",
    "../gkbench-p3-research-20261201/exact/memo_playout.h","../gkbench-p3-research-20261201/exact/certificate.h",
    "../gkbench-replan-ablation-20261202/referee_trial.py","../gkbench-six-20261201/fairjudge/fairjudge.py",
    "../gkbench-six-20261201/fairjudge/order_audit.py",
]
engine=Path("/private/tmp/gkbench-p3-rules67/GakumasCLI/native")
for n in ("api.cpp","core_base.h","core_deck.h","core_search.h","native_search.py","native_session.py"):
    files.append(os.path.relpath(engine/n,HERE))
manifest={str(n):sha(HERE/n) for n in files}
path=HERE/"operator-freeze.json"
if path.exists():
    if json.loads(path.read_bytes())!=manifest: raise ValueError("Frozen inputs differ")
else:path.write_text(json.dumps(manifest,indent=2)+"\n")
print(sha(path),len(manifest))

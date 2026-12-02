"""Standalone G3a public encoder and greedy logits. No submission code is imported."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import onnxruntime as ort

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
VENDOR=ROOT/"gkbench-review-20261119/site/upstream-pr/submissions/uihorizon-v2.2b-gratwanderung/vendor"
MODEL=VENDOR/"models/base.onnx"
EXPECTED="56215209446820d5898c8fe9e009960d22403102620711104cf276738f5d2351"
sys.path.insert(0,str(ROOT/"gkbench-p3-full-20261201"))

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class G3aPublic:
    def __init__(self):
        from gkbench import engine
        from npc_runtime import install
        engine.setup()
        install()
        assert engine.provenance()["rules_version"]==67 and sha(MODEL)==EXPECTED
        from uinet import infer
        self.hashes={}
        for f in ["infer.py","spec.py","encode.py","encode2.py","feat.py","feat2.py","uiobs.py","engine.py"]:
            official=Path(infer.__file__).parent/f
            assert official.read_text() == (VENDOR/"uinet"/f).read_text()
            self.hashes[f]=sha(official)
        self.hashes["schema/vocab.v2.json"]=sha(Path(infer.__file__).parents[1]/"schema/vocab.v2.json")
        self.native=infer.Policy(MODEL,threads=1)
        p=self.native
        self.meta=p.sess.get_modelmeta().custom_metadata_map
        assert self.meta.get("horizon")!="1" and p.obs=="v2" and "t_rel" in p.inputs
        self.opts=ort.RunOptions()
        self.opts.only_execute_path_to_fetches=True

    def probabilities(self,obs):
        assert "order" not in obs and obs["v"]=="uiobs.v2"
        if len(obs["legal"])==1: return [1.]
        p=self.native
        encoded=p.enc.encode(obs)
        logits,=p.sess.run(["logit"],{k:encoded[k] for k in p.inputs},self.opts)
        vals=logits[0,:len(obs["legal"])]
        weights=np.exp(vals-vals.max())
        assert np.isfinite(weights).all()
        return (weights/weights.sum()).tolist()

    def reset(self):
        self.native.enc.table.reset()

@lru_cache(maxsize=1)
def agent(): return G3aPublic()

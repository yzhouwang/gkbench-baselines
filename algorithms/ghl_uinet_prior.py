"""Score legal moves in their original GKBench screen order with the public UINet 2.1 policy."""
import hashlib
import os
from pathlib import Path

import numpy as np
import onnxruntime as ort

CHECKSUM = "5895807a112ca6eec82bbe2dd252a27b140add528e1f33db841eef7c92057824"


def resolve_model(model_path=None):
    """Find the Ver2.1-Kummertranen ``gkms_uinet.onnx``.

    Order: explicit argument, ``GKMS_UINET_MODEL``, the installed ``gkms_uinet``
    package checkout, then ``third_party/gkmsuinet/repo/model`` beside this repository.
    """
    candidates = []
    if model_path:
        candidates.append(Path(model_path))
    if os.environ.get("GKMS_UINET_MODEL"):
        candidates.append(Path(os.environ["GKMS_UINET_MODEL"]))
    try:
        import gkms_uinet
        candidates.append(Path(gkms_uinet.__file__).resolve().parents[1] / "model/gkms_uinet.onnx")
    except ImportError:
        pass
    candidates.append(Path(__file__).resolve().parents[2] / "third_party/gkmsuinet/repo/model/gkms_uinet.onnx")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        "UINet model not found. Set GKMS_UINET_MODEL to the Ver2.1-Kummertranen gkms_uinet.onnx file "
        f"(SHA-256 {CHECKSUM})."
    )


class PublicPolicy:
    def __init__(self, threads=2, model_path=None):
        from gkbench import engine
        from gkms_uinet import Policy

        model = resolve_model(model_path)
        with model.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != CHECKSUM:
                raise ValueError("Unexpected UINet model")
        engine.setup()
        self.policy = Policy(model, engine.GKMS_ROOT / "GakumasCLI/ro/master/tables", threads=threads)
        self.run_options = ort.RunOptions()
        self.run_options.only_execute_path_to_fetches = True

    def probabilities(self, obs):
        count = len(obs["legal"])
        if count == 1:
            return [1.0]
        if not count:
            raise ValueError("Empty legal action list")
        inputs = self.policy.encode(obs, self.policy.f)
        feed = {k: inputs[k] for k in self.policy.inputs}
        logits, = self.policy.sess.run(["logit"], feed, self.run_options)
        scores = logits[0, :count]
        weights = np.exp(scores - scores.max())
        probabilities = weights / weights.sum()
        if len(probabilities) != count or not np.isfinite(probabilities).all():
            raise ValueError("Invalid public policy scores")
        return probabilities.tolist()

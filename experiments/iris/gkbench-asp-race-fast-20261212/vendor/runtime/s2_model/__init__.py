"""CPU proposer for S2, using the frozen UINet 2.2 public-observation encoder."""
from hashlib import sha256
from importlib.resources import files
import json
import os
from pathlib import Path


DIRECTORY = Path(__file__).resolve().parent
MANIFEST = json.loads((DIRECTORY / "manifest.json").read_text(encoding="utf-8"))


def _check_file(path, expected):
    digest = sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise ValueError(f"SHA-256 mismatch for {path}; expected {expected}")


def verified_assets(model_path=None, master_dir=None):
    """Validate the model, upstream encoder sources/data, and nine rules-67 tables."""
    model = MANIFEST["model"]
    path = Path(model_path or os.environ.get("GKMS_S2_MODEL") or DIRECTORY / model["file"])
    if model_path is None:
        expected = model["sha256"]
    else:
        # Each routed pair has its own frozen ONNX export. No process-global hash updates.
        routes = json.loads((DIRECTORY.parents[2] / "routes.json").read_text())
        expected = next(n["onnx_sha256"] for n in routes["nets"].values() if n["onnx"] == path.name)
    _check_file(path, expected)
    if master_dir is None and os.environ.get("GKMS_ROOT"):
        master_dir = Path(os.environ["GKMS_ROOT"]).expanduser() / MANIFEST["tables"]["directory"]
    if master_dir is None:
        from gkbench import engine

        master_dir = engine.MASTER_DIR
    tables = Path(master_dir)
    for filename, expected in MANIFEST["tables"]["files"].items():
        _check_file(tables / filename, expected)
    try:
        package = files("gkms_uinet")
    except ModuleNotFoundError as e:
        raise ImportError("Install runtime/s2_model/requirements.txt to load the S2 proposer.") from e
    for filename, expected in MANIFEST["inference"]["files"].items():
        _check_file(package.joinpath(*filename.split("/")), expected)
    return path, tables


class PublicPolicy:
    def __init__(self, threads=1, model_path=None, master_dir=None):
        model, tables = verified_assets(model_path, master_dir)
        import onnxruntime as ort
        from gkms_uinet import Policy

        self.policy = Policy(model, tables, threads=threads)
        self.run_options = ort.RunOptions()
        self.run_options.only_execute_path_to_fetches = True

    def probabilities(self, obs):
        import numpy as np

        count = len(obs["legal"])
        if count == 1:
            return [1.0]
        inputs = self.policy.encode(obs, self.policy.f)
        logits, = self.policy.sess.run(
            ["logit"], {name: inputs[name] for name in self.policy.inputs}, self.run_options
        )
        scores = logits[0, :count]
        weights = np.exp(scores - scores.max())
        probabilities = weights / weights.sum()
        if len(probabilities) != count or not np.isfinite(probabilities).all():
            raise ValueError("Invalid action probabilities from UINet 2.2")
        return probabilities.tolist()

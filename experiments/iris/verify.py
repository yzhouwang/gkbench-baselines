"""Verify the frozen Iris source and figures without a GPU, network or GKBench login."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
HIF = ROOT / "gkbench-starmine-x-iris-20261216"
SETS = ROOT / "gkbench-starmine-x-iris-sets-20261216"
FIG = HIF / "infographic/source"


def read(file):
    return json.loads(file.read_bytes())


def main():
    if not __debug__:
        raise SystemExit("Python assertions must be enabled.")
    manifest = read(HIF / "sources.json")
    assert len(manifest) == 54 and manifest == read(SETS / "sources.json")
    for path, digest in manifest.items():
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == digest, path

    # Recreate the figures' numeric inputs in isolation so failures leave the
    # checked-in examples untouched. Each script locates its archive via __file__.
    for script, payload in [("data.py", "benchmark.json"),
                            ("method/trace.py", "method/example.json"),
                            ("atlas/verify.py", "atlas/example.json")]:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.json"
            subprocess.run([sys.executable, "-B", str(FIG / script), str(out)],
                           check=True, cwd=tmp)
            expected, actual = read(FIG / payload), read(out)
            if script.startswith("atlas/"):
                # LAPACK implementations can differ by a few last-place bits.
                assert abs(expected.pop("cv") - actual.pop("cv")) < 1e-9
            assert actual == expected, script
    print("Verified 54 source hashes, 3 figure inputs and 1,372 paired game scores.")


if __name__ == "__main__":
    main()

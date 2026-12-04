"""Verify the included S2 model and its separately installed inference inputs."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from runtime.s2_model import MANIFEST, PublicPolicy, verified_assets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gkms-root", type=Path, help="rules-67 GKMSProject checkout (default: GKBench configuration)")
    parser.add_argument("--model", type=Path, help="alternate location of the same UINet 2.2 ONNX")
    parser.add_argument("--observation", type=Path, help="also run CPU inference on a public UIObs v2 JSON file")
    args = parser.parse_args()
    tables = args.gkms_root / MANIFEST["tables"]["directory"] if args.gkms_root else None
    if args.observation:
        policy = PublicPolicy(model_path=args.model, master_dir=tables)
        obs = json.loads(args.observation.read_text(encoding="utf-8"))
        print(json.dumps({"legal": obs["legal"], "probabilities": policy.probabilities(obs)}, ensure_ascii=False))
    else:
        verified_assets(model_path=args.model, master_dir=tables)
    print(f"Verified UINet 2.2 ({MANIFEST['model']['sha256']}), the pinned encoder and nine rule tables.")


if __name__ == "__main__":
    main()

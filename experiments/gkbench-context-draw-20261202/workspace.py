"""Locate the original experiment and verify its frozen code and external evidence."""
import hashlib
import json
import os
from pathlib import Path


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    snapshot = Path(__file__).resolve().parent
    workspace = Path(os.environ.get("GKBENCH_WORKSPACE", snapshot.parents[2])).expanduser()
    archive = (workspace / snapshot.name).resolve()
    if not archive.is_dir() or archive == snapshot:
        raise SystemExit("Set GKBENCH_WORKSPACE to the directory containing the original experiment.")

    for pattern in ("*.py", "*.sh", "context-model.json.gz"):
        for source in snapshot.rglob(pattern):
            if source == Path(__file__).resolve():
                continue
            relative = source.relative_to(snapshot)
            other = archive / relative
            if not other.is_file() or sha256(other) != sha256(source):
                raise SystemExit(f"Missing or changed experiment source: {other}")

    expected = json.loads((snapshot / "raw-evidence.json").read_text())
    for name, record in expected.items():
        digest = hashlib.sha256()
        entries = sorted(p for p in (archive / name).rglob("*") if p.is_file() and not p.name.startswith("."))
        for path in entries:
            line = f"{sha256(path)}  {path.relative_to(archive).as_posix()}\n"
            digest.update(line.encode())
        if len(entries) != record["files"] or digest.hexdigest() != record["sha256"]:
            raise SystemExit(f"Incomplete or changed evidence: {archive / name}")
    print(archive)


if __name__ == "__main__":
    main()

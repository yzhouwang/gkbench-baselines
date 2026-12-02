"""Verify the eight archived predecessor studies locally without invoking their evaluators."""
import hashlib
import json
import tarfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent


def checksum(reader):
    return hashlib.file_digest(reader, "sha256").hexdigest()


def record(index, name, sha):
    index.update(f"{sha}  {name}\n".encode())


def verify_study(folder, expected):
    archive = folder / "evidence.tar.gz"
    index = hashlib.sha256()
    names = set()
    size = 0
    for path in sorted(folder.rglob("*")):
        if not path.is_file() or path == archive or "__pycache__" in path.parts:
            continue
        name = path.relative_to(folder).as_posix()
        with path.open("rb") as f:
            record(index, name, checksum(f))
        size += path.stat().st_size
        names.add(name)
    assert len(names) == expected["source_files"] and size == expected["source_bytes"], folder
    assert index.hexdigest() == expected["source_index_sha256"], folder
    if not expected["archived_files"]:
        assert not archive.exists(), archive
        return 0

    with archive.open("rb") as f:
        assert checksum(f) == expected["archive_sha256"], archive
    index = hashlib.sha256()
    count = 0
    with tarfile.open(archive, "r|gz") as t:
        for member in t:
            name = PurePosixPath(member.name)
            assert member.isfile() and not name.is_absolute() and ".." not in name.parts, member.name
            assert name.as_posix() not in names, member.name
            names.add(name.as_posix())
            reader = t.extractfile(member)
            assert reader is not None, name
            with reader:
                record(index, name.as_posix(), checksum(reader))
            count += 1
    assert index.hexdigest() == expected["member_index_sha256"], archive
    assert count == expected["archived_files"], archive
    return count


if __name__ == "__main__":
    studies = json.loads((ROOT / "checkpoint.json").read_bytes())
    count = sum(verify_study(ROOT / name, expected) for name, expected in studies.items())
    print(f"{len(studies)} studies verified, {count:,} packed records verified")

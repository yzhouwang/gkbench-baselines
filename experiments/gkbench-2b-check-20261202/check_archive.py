"""Check the completed score table against the original local receipts. No inference or replay."""
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GAMES = ROOT / "fullgames"
MODELS = ("ckpt-v3-2b", "ckpt-v6a-2b", "ckpt-cont3-v1-2b")


def read_json(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    selection = read_json(GAMES / "selection.json")["alltypes"]
    hashes = {key: sha(path) for key, path in {
        "build_sha": ROOT / "public_2b.py",
        "runner_sha": GAMES / "play.py",
        "selection_sha": GAMES / "selection.json",
    }.items()}
    finished = {}
    statuses = Counter()
    for case in selection:
        ident = (case["q"], case["slot"], case["seed"])
        for model in MODELS:
            path = GAMES / ("alltypes-" + model) / f"{case['q']}-{case['slot']}.json"
            r = read_json(path)
            assert (r["q"], r["slot"], r["seed"]) == ident, path
            assert all(r[key] == value for key, value in hashes.items()), path
            if r["finished"]:
                assert r["health"]["model"] == model and r["health"]["device"] == "cpu", path
                assert all(move["legal"] == 1 or move.get("fallback") is False for move in r["moves"]), path
                finished[(*ident, model)] = r["score"]
                statuses["finished"] += 1
            else:
                assert "score" not in r and r["error"], path
                statuses["partial" if r["moves"] else "zero_moves"] += 1
    with (ROOT / "completed-scores.csv").open(newline="") as f:
        table = list(csv.DictReader(f))
    assert len(table) * len(MODELS) == len(finished)
    for row in table:
        ident = (row["question"], int(row["slot"]), int(row["seed"]))
        for model in MODELS:
            assert finished.pop((*ident, model)) == int(row[model])
        for ref in ("uinet", "fanbudget"):
            path = ROOT / "reference" / ref / f"{ident[0]}-{ident[1]}.json"
            r = read_json(path)
            assert (r["id"], r["seed"], r["score"]) == (ident[0], ident[2], int(row[ref])), path
    assert not finished
    assert statuses == {"finished": 6, "partial": 3, "zero_moves": 21}, statuses
    print(f"{len(table)} matched deals, 6 completed 2B scores, 4 reference scores, 24 unfinished slots")


if __name__ == "__main__":
    main()

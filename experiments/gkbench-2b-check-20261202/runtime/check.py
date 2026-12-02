"""Check checkpoint integrity and repeat the four historical GKBench decisions on the workstation."""
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys

HERE = Path(__file__).resolve().parent
MACHINE = Path.home() / "strands-decider-mac"
OLD = HERE.parents[1] / "gkbench-submission-20261115"
PREV = OLD / "multi-evaluation"
sys.path.insert(0, str(OLD / "algorithms"))
from ghl_models import SystemOneClient


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    model = "ckpt-v3-2b"
    checkpoint = MACHINE / "ckpt" / model
    inventory = next(row for row in json.loads((PREV / "model-checkpoint-inventory.json").read_text()) if row["checkpoint"] == model)
    hashes = {key: digest(checkpoint / key) for key in inventory["files"]}
    assert all(value == inventory["files"][key]["sha256"] for key, value in hashes.items())
    prior = json.loads((PREV / "remote/lan-model-probe.json").read_text())
    prompts_file = PREV / "remote/lan-probe-prompts.json"
    assert digest(prompts_file) == prior["prompt_sha256"]
    client = SystemOneClient("http://127.0.0.1:18273", model, inventory["base_model"], timeout=120)
    health = client.check_identity()
    assert health["device"] == "cpu"
    rows = []
    for row, historical in zip(json.loads(prompts_file.read_text()), prior["results"], strict=True):
        assert (row["source"], row["step"]) == (historical["source"], historical["step"])
        choice, result = client.ask(row["prompt"])
        rows.append(dict(source=row["source"], step=row["step"], choice=choice, historical=historical["choice"],
                         action=row["prompt"]["actionByKey"][choice], **result))
    summary = dict(health=health, host='SuperX-Workstation', hashes_of_matching_local_copy=hashes, slot_head=digest(checkpoint/"slot_head.pt"),
                   runtime=subprocess.check_output(["git", "-C", str(MACHINE/"src"), "rev-parse", "HEAD"], text=True).strip(),
                   base_revision=inventory["base_revision"], prompts_sha256=digest(prompts_file), rows=rows,
                   median_ms=statistics.median(r["latency_ms"] for r in rows),
                   matched=sum(r["choice"] == r["historical"] for r in rows))
    (HERE/"receipt.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2)+"\n")
    print(summary["matched"], summary["median_ms"], [r["latency_ms"] for r in rows])


if __name__ == "__main__":
    main()

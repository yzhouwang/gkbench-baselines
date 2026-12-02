"""Independently replay captured roll-ins and terminal interventions with the stock engine."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import time

import referee_trial as trial
from prefixes import HERE, read, write
from run import manifest, sha


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_case(doc, question, slot, threshold):
    from gkbench.referee import Referee
    from setup_cases import candidates

    key = f"{question['id']}-{slot}"
    require(doc["key"] == key and doc["id"] == question["id"], "Case identity differs")
    require(doc["seed"] == question["seeds"][slot] and doc["slot"] == slot, "Seed or slot differs")
    require(doc["threshold"] == threshold, "Wrong selection window")
    for field in ("family", "specialty", "collection", "sha256", "host"):
        require(doc[field] == question[field], f"Disagrees with panel on {field}")
    require(sha(trial.SDK_QUESTIONS / (question["id"] + ".json")) == doc["sha256"], "Question file differs")
    ref = Referee(trial.question(doc["id"]), doc["seed"])
    nonforced = 0
    for action in doc["prefix"]:
        require(not ref.finished, "Prefix continued after terminal")
        obs = ref.obs()
        if len(ref.legal()) > 1:
            if nonforced >= threshold:
                require(candidates(obs) is None, "An eligible earlier screen was passed")
            nonforced += 1
        ref.step(tuple(action))
    require(nonforced == doc["nonforced_before"], "Prefix nonforced count differs")
    if doc["status"] == "no_setup":
        require(ref.finished, "Missing setup was declared before reaching terminal")
    else:
        require(doc["status"] == "setup" and not ref.finished, "Invalid setup checkpoint")
        obs = ref.obs()
        eligible = candidates(obs)
        require(nonforced >= threshold and eligible is not None, "Ineligible setup")
        require(tuple(doc["setup_action"]) == eligible[3] and tuple(doc["cash"]) == eligible[4],
                "Selected preparation/cash pair differs")
        require(doc["setup_card"] == obs["hand"][eligible[3][1]], "Selected card differs")
        hashed = hashlib.sha256(json.dumps(obs, sort_keys=True).encode()).hexdigest()
        require(doc["obs_hash"] == hashed, "Captured observation was not reached on natural replay")
    return {"status": doc["status"], "prefix_moves": ref.decisions, "bank": doc["bank"]}


def check_decision(case, decision, case_hash, manifest_hash):
    from conditional import intent
    require(decision["manifest_sha"] == manifest_hash and decision["case_sha"] == case_hash,
            "Decision provenance differs")
    require(case["key"] == decision["key"] and decision["bank"] == case["bank"], "Wrong branch or bank")
    if case["status"] == "no_setup":
        require(decision["status"] == "no_setup" and not decision["actions"], "Ineligible case has intervention")
        return {"status": "no_setup", "distinct_actions": 0, "forced": 0}
    ref = trial.at_branch(case, decision)
    distinct = set()
    if not ref.finished:
        require(decision["status"] == "decision" and ref.decisions == decision["branch_index"],
                "Branch index or status differs")
        require(len(ref.legal()) > 1 and set(decision["actions"]) == set(trial.ARMS), "Invalid arm set")
        for arm, action in decision["actions"].items():
            key = tuple(action)
            require(key in ref.legal(), "Illegal action")
            require(trial.digest(intent(ref.obs(), key)) == trial.digest(decision["semantic_actions"][arm]),
                    "Semantic action differs")
            distinct.add(key)
    return {"status": decision["status"], "distinct_actions": len(distinct), "forced": len(decision["forced"])}


def check_terminal(case, decision, doc, decision_hash, manifest_hash, deck_index):
    require(doc["decision_sha"] == decision_hash and doc["manifest_sha"] == manifest_hash,
            "Terminal file has stale inputs")
    require(doc["deck_index"] == deck_index and doc["bank"] == decision["bank"], "Wrong scoring deck or bank")
    details = trial.verify(case, decision, doc)
    require(not details["structural_zero"], "An agreement was needlessly materialized")
    require(len(doc["traces"]) == len({tuple(a) for a in decision["actions"].values()}) == details["paths"],
            "Arm mapping contains missing or duplicate paths")
    details.update(host=doc["host"], producer_kernel_sha=doc["kernel"], deck_hash=doc["deck_hash"])
    return details


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--watch-seconds", type=int, default=0)
    parser.add_argument("--poll-seconds", type=int, default=8)
    args = parser.parse_args()
    stock = trial.setup()
    stock_expected = Path(os.environ["GKMS_ROOT"]) / "GakumasCLI/native/build" / "libgkmscore.dylib"
    require(stock == stock_expected.resolve() and stock.is_file(), "Verification must use the stock macOS referee")
    panel = read(HERE / "panel.json")
    manifest_hash = manifest()
    cases, decisions = {}, {}
    successes = {"cases": {}, "decisions": {}, "terminals": {}}
    failures = {}
    start = time.monotonic()

    def once(stage, name, path, fn):
        if not path.exists():
            return False
        hashed = sha(path)
        if name in successes[stage]:
            require(successes[stage][name]["sha256"] == hashed, "Verified file changed during audit")
            return True
        try:
            result = fn(read(path))
            successes[stage][name] = dict(sha256=hashed, **result)
            return True
        except Exception as exc:
            failures[f"{stage}/{name}"] = f"{type(exc).__name__}: {exc}"
            return False

    while True:
        failures.clear()
        required = {}
        for q in panel["questions"]:
            for slot, _ in enumerate(q["seeds"]):
                key = f"{q['id']}-{slot}"
                path = HERE / "cases" / f"{key}.json"
                if not once("cases", key, path, lambda d: check_case(d, q, slot, panel["window_start_nonforced"][slot])):
                    continue
                if key not in cases:
                    cases[key] = read(path)
                case = cases[key]
                path = HERE / "decisions" / f"{key}.json"
                chash = successes["cases"][key]["sha256"]
                if not once("decisions", key, path, lambda d: check_decision(case, d, chash, manifest_hash)):
                    continue
                if key not in decisions:
                    decisions[key] = read(path)
                decision = decisions[key]
                if successes["decisions"][key]["distinct_actions"] < 2:
                    continue
                dhash = successes["decisions"][key]["sha256"]
                for j in range(-1, panel["conditional_deals"]):
                    name = f"{key}/{j}"
                    required[name] = j
                    path = HERE / "terminals" / key / f"{j}.json"
                    once("terminals", name, path, lambda doc: check_terminal(case, decision, doc, dhash, manifest_hash, j))
        cases_n = sum(len(q["seeds"]) for q in panel["questions"])
        terminals = successes["terminals"]
        found = {str(p.relative_to(HERE / "terminals").with_suffix("")) for p in (HERE/"terminals").glob("*/*.json")}
        unexpected = sorted(found - required.keys())
        # A terminal may arrive between two passes as its decision is being transferred.
        if len(decisions) == cases_n and unexpected:
            failures["unexpected_terminals"] = unexpected
        decks = defaultdict(set)
        for name, row in terminals.items():
            key, j = name.split("/")
            if row["deck_hash"] in decks[key]:
                failures[f"duplicate_deck/{name}"] = row["deck_hash"]
            decks[key].add(row["deck_hash"])
        kernel_counts = Counter(row["producer_kernel_sha"] for row in terminals.values())
        complete = len(decisions) == cases_n and len(terminals) == len(required) and not failures
        result = dict(rules=67, stock_kernel=str(stock), stock_kernel_sha256=sha(stock),
                      verifier_sha256=sha(Path(__file__)), manifest_sha256=manifest_hash, complete=complete,
                      expected_cases=cases_n, cases=len(cases), decisions=len(decisions),
                      disputed_decisions=sum(r["distinct_actions"]>1 for r in successes["decisions"].values()),
                      expected_terminals_given_verified_decisions=len(required), terminals=len(terminals),
                      natural=sum(required[n]==-1 for n in terminals), conditional=sum(required[n]>=0 for n in terminals),
                      replayed_paths=sum(r["paths"] for r in terminals.values()), replayed_tail_moves=sum(r["moves"] for r in terminals.values()),
                      replayed_prefix_moves=sum(r["prefix_moves"] for r in successes["cases"].values()),
                      producer_kernels=dict(kernel_counts), failures=dict(failures), records=successes)
        write(HERE / "stock-audit.json", result)
        print(f"stock cases={len(cases)}/{cases_n} decisions={len(decisions)} cells={len(terminals)}/{len(required)} "
              f"paths={result['replayed_paths']} errors={len(failures)} complete={complete}", flush=True)
        if complete or failures or time.monotonic() - start >= args.watch_seconds:
            break
        time.sleep(min(args.poll_seconds, max(0, args.watch_seconds - (time.monotonic()-start))))
    if failures:
        raise SystemExit(json.dumps(failures, ensure_ascii=False))


if __name__ == "__main__":
    main()

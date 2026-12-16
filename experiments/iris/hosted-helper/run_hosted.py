"""Run a P3 hosted evaluation from a fixed scope and verify its published scores.

plan reads the public catalog. create allocates an evaluation. play resumes just
its missing slots. verify checks its public run against the authenticated index.
Portable receipts contain no credentials or game seeds.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import multiprocessing
import random
import statistics
import time
from collections import Counter
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from multiprocessing.util import Finalize
from pathlib import Path

import httpx
from gkbench import algos, engine
from gkbench.client import _client, _play

ROOT = Path(__file__).resolve().parent
DEFAULT_SERVER = "https://hiro.matto.top/gkbench"
USER = "yzhouwang"
DEFAULT_SPEC = str(ROOT / "policy.py") + ":P3:threads=4"


def save_json(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    temp.replace(path)


def select(problems, kinds, plans, ids):
    selected = sorted(p["id"] for p in problems
                      if (not ids or p["id"] in ids)
                      and (not kinds or p["scene"].get("kind") in kinds)
                      and (not plans or p["scene"].get("plan") in plans))
    if not selected or ids and set(ids) != set(selected):
        raise ValueError("Empty selection or requested IDs outside the selected scope")
    # The API's only filter matches substrings in either ID or display name.
    matches = {p["id"] for p in problems if any(pid in p["id"] or pid in p["name"] for pid in selected)}
    if matches != set(selected) or len(set(selected)) != len(selected):
        raise ValueError("Server's substring selection differs from the exact selection")
    return selected


def manifest(args):
    with httpx.Client(base_url=args.server, timeout=60) as client:
        problems = client.get(f"/api/sets/{args.set}/problems").raise_for_status().json()
    ids = select(problems, args.kind, args.plan, [p["id"] for p in problems if p["core"]])
    return {"set": args.set, "ids": ids, "seeds": args.seeds, "places": len(ids) * args.seeds,
            "counts": dict(Counter((p.get("scene") or {}).get("plan", "unknown") for p in problems if p["id"] in ids))}


def slot_keys(record):
    return {(p, s) for p in record["ids"] for s in range(record["seeds"])}


def validate_status(st, record):
    if (st["run"], st["set"], st["label"], st["total"], st["seeds_per_problem"]) != (
            record["run"], record["set"], record["label"], record["places"], record["seeds"]):
        raise RuntimeError("Server progress belongs to a different scope or run")
    done = {(r["id"], r["slot"]): r["score"] for r in st["done"]}
    if len(done) != len(st["done"]) or not done.keys() <= slot_keys(record):
        raise RuntimeError("Invalid or duplicate server slot")
    return done


def progress(client, record):
    return validate_status(client.get(f"/api/evals/{record['eval']}").raise_for_status().json(), record)


def assert_user(client):
    me = client.get("/api/me").raise_for_status().json()
    if me.get("user") != USER:
        raise RuntimeError(f"This submission is for {USER}, please check the configured GKBench account")
    return me["engine"]


def identity(spec):
    policy = algos.make(spec)
    try:
        if policy.privileged or policy.sees_seed or (policy.about or {}).get("sees") != "screen":
            raise ValueError("Hosted P3 must use screen-only information")
        desc = policy.describe()
        engine.setup()
        return {"name": desc["name"], "params": desc["params"], "about": policy.about}
    finally:
        if hasattr(policy, "close"):
            policy.close()


def create(client, args, scope, path):
    official = assert_user(client)
    if (scope["set"] != "hif" or scope["seeds"] != 8 or scope["places"] != 960 or
            scope["ids"] != json.loads((ROOT / "hif-ids.json").read_text()) or
            args.label != "ghl-fan-budget-pro" or args.budget != 10 or
            official["rules_version"] != 67):
        raise RuntimeError("HIF catalog, label, seed count, deadline or rules changed")
    desc = identity(args.algo)
    if (desc["name"] != args.label or desc["about"]["family"] != args.label or
            desc["params"].get("transitions") != 10_000 or desc["params"].get("uinet") != "2.2"):
        raise RuntimeError("Published S2 policy identity or parameters differ from the request")
    data = {"set": args.set, "label": args.label, "step_seconds": args.budget,
            "algo": "external:" + desc["name"], "params": desc["params"], "about": desc["about"],
            "only": scope["ids"], "seeds": scope["seeds"], "full": False}
    reply = client.post("/api/evals", json=data).raise_for_status().json()
    record = {**scope, "label": args.label, "budget": args.budget, "server": args.server,
              "policy": desc, "engine": official, "eval": reply["eval"], "run": reply["run"]}
    save_json(path, record)
    got = {(s["id"], s["slot"]) for s in reply["slots"]}
    if got != slot_keys(record) or len(got) != len(reply["slots"]) or reply["seeds_per_problem"] != record["seeds"]:
        raise RuntimeError("Official allocation differs from the requested selection")
    print(json.dumps({key: record[key] for key in ("set", "label", "places", "eval", "run")}), flush=True)


def init_worker(spec, server):
    global HTTP, POLICY
    engine.setup()
    POLICY = algos.make(spec)
    HTTP = _client(server)
    Finalize(None, HTTP.close, exitpriority=5)
    if hasattr(POLICY, "close"):
        Finalize(None, POLICY.close, exitpriority=10)


def submit_episode(task):
    ev, q, i, budget = task
    r = HTTP.post(f"/api/evals/{ev}/episodes", json={"id": q, "slot": i})
    r.raise_for_status()
    f = _play(HTTP, r.json(), POLICY, budget, random.Random(f"{q}/{i}/algo"))
    return {"id": q, "slot": i, **{k: f[k] for k in ("score", "finished", "over_steps", "decisions", "secs")}}


def transient(exc):
    if isinstance(exc, httpx.TransportError):
        return True
    codes = {408, 410, 429, 500, 502, 503, 504}
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in codes
    message = str(exc)
    return isinstance(exc, RuntimeError) and (
        any(f"失败 {code}" in message for code in codes | {404}) or "引擎子进程退出：EOF" in message)


def print_summary(record, done):
    print(json.dumps({"set": record["set"], "completed": len(done), "total": record["places"],
                      "mean": statistics.mean(done.values()) if done else None,
                      "url": f"{record['server']}/runs/{record['run']}"}, ensure_ascii=False), flush=True)


def play(client, record, args):
    if assert_user(client) != record["engine"]:
        raise RuntimeError("The hosted engine changed after this evaluation was created")
    if identity(args.algo) != record["policy"]:
        raise RuntimeError("Algorithm metadata differs from the recorded evaluation")
    done = progress(client, record)
    print_summary(record, done)
    tasks = sorted(slot_keys(record) - done.keys(), key=lambda k: (k[1], k[0]))
    if args.shards > 1:
        ids = {p: n for n, p in enumerate(record["ids"])}
        tasks = [k for k in tasks if (k[1] * len(ids) + ids[k[0]]) % args.shards == args.shard]
    if args.max_episodes is not None:
        tasks = tasks[:args.max_episodes]
    if not tasks:
        return
    log_path = args.state.with_suffix(f".receipts-{args.shard}-of-{args.shards}.jsonl")
    attempts = Counter()
    with log_path.open("a", buffering=1) as log, ProcessPoolExecutor(
            max_workers=args.workers, mp_context=multiprocessing.get_context("spawn"),
            initializer=init_worker, initargs=(args.algo, record["server"])) as pool:
        while tasks:
            failures = []
            fatal = []
            iterator = iter(tasks)
            pending = {}

            def dispatch():
                key = next(iterator, None)
                if key is not None:
                    attempts[key] += 1
                    future = pool.submit(submit_episode, (record["eval"], *key, record["budget"]))
                    pending[future] = key

            for _ in range(args.workers):
                dispatch()
            while pending:
                ready, _ = wait(pending, return_when=FIRST_COMPLETED)
                for future in ready:
                    key = pending.pop(future)
                    try:
                        row = future.result()
                        log.write(json.dumps(row) + "\n")
                        done[key] = row["score"]
                        if len(done) < 5 or len(done) % 8 == 0:
                            print_summary(record, done)
                    except Exception as exc:
                        retry = transient(exc) and attempts[key] < args.retries
                        print(f"{key} attempt {attempts[key]}: {exc}", flush=True)
                        (failures if retry else fatal).append(key)
                    if not fatal and not failures:
                        dispatch()
            done = progress(client, record)  # A failed response may have been accepted.
            if set(fatal) - done.keys():
                raise RuntimeError(f"Hosted episode failed, retained server progress: {fatal}")
            tasks = [k for k in [*failures, *iterator] if k not in done]
            if failures and tasks:
                time.sleep(min(30, 2 ** max(attempts[k] for k in failures)))
    print_summary(record, done)


def verify(client, record, path):
    done = progress(client, record)
    if len(done) != record["places"]:
        print_summary(record, done)
        raise RuntimeError("Official scope still has unplayed slots")
    run = client.get("/api/runs/" + record["run"]).raise_for_status().json()
    if (run["label"], run["set"], run["by"], run["mode"], run["privileged"], run.get("sees"),
        run["rules"]) != (record["label"], record["set"], USER, "hosted", False, "screen", record["engine"]["rules_version"]):
        raise RuntimeError("Published run metadata does not match the evaluation")
    eps = run["episodes"]
    if len(eps) != len(done) or {(e["id"], e["seed_index"]): e["score"] for e in eps} != done:
        raise RuntimeError("Published slot scores disagree with the official receipt")
    result = {"run": record["run"], "set": record["set"], "rules": run["rules"], "episodes": len(eps),
              "finished": sum(bool(e["finished"]) for e in eps), "mean_score": statistics.mean(done.values()),
              "over_steps": sum(e.get("over_steps", 0) for e in eps), "url": record["server"] + "/runs/" + record["run"]}
    save_json(path.with_suffix(".verified.json"), result)
    print(json.dumps(result), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["plan", "create", "play", "status", "verify"])
    p.add_argument("--set", default="hajime")
    p.add_argument("--kind", action="append", choices=("final", "mid", "lesson"))
    p.add_argument("--plan", action="append", choices=("PLAN1", "PLAN2", "PLAN3"))
    p.add_argument("--problem", action="append", help="Exact problem ID (repeatable)")
    p.add_argument("--seeds", type=int, default=32, choices=range(1, 33), metavar="1..32")
    p.add_argument("--label", default="ghl-p3-gnrpa-w16-t10000")
    p.add_argument("--server", default=DEFAULT_SERVER, choices=[DEFAULT_SERVER, "https://gakumas.wiki"])
    p.add_argument("--budget", type=float, default=10.0)
    p.add_argument("--state", type=Path, help="Receipt JSON, required except when planning")
    p.add_argument("--algo", default=DEFAULT_SPEC)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--max-episodes", type=int)
    p.add_argument("--retries", type=int, default=4)
    p.add_argument("--shard", type=int, default=0)
    p.add_argument("--shards", type=int, default=1)
    args = p.parse_args()
    if args.mode != "plan" and not args.state:
        p.error("--state is required")
    if not 0 <= args.shard < args.shards or args.workers < 1 or args.retries < 1 or args.budget <= 0:
        p.error("Invalid worker, retry, shard or budget option")
    if args.max_episodes is not None and args.max_episodes < 1:
        p.error("--max-episodes must be positive")
    if args.mode == "plan":
        print(json.dumps(manifest(args), indent=2))
        return
    args.state = args.state.resolve()
    args.state.parent.mkdir(parents=True, exist_ok=True)
    if args.mode == "create":
        with args.state.with_suffix(".create.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if args.state.exists():
                p.error("Receipt already exists. Use play, status or verify")
            scope = manifest(args)
            with _client(args.server) as client:
                create(client, args, scope, args.state)
        return
    record = json.loads(args.state.read_text())
    if record["server"] not in (DEFAULT_SERVER, "https://gakumas.wiki"):
        raise ValueError("Unknown GKBench service in receipt")
    with _client(record["server"]) as client:
        if args.mode == "status":
            print_summary(record, progress(client, record))
        elif args.mode == "verify":
            verify(client, record, args.state)
        else:
            with args.state.with_suffix(f".{args.shard}-of-{args.shards}.lock").open("a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                play(client, record, args)


if __name__ == "__main__":
    main()

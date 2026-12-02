"""Evaluator-only natural checkpoints and paired executable FanBudget continuations."""
from collections import Counter
from functools import lru_cache
import hashlib
import json
import random
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
SDK_QUESTIONS = WORK / "gkbench-p3-full-20261201/questions"
for source in ("gkbench-six-20261201/fairjudge", "gkbench-baselines-release/algorithms",
               "gkbench-p3-full-20261201"):
    sys.path.insert(0, str(WORK / source))
import fairjudge as fj
import order_audit

DECK_DOMAIN = "replan-ablation-r67/independent-post-choice-v1"
SCRUB_DOMAIN = "replan-ablation-r67/public-dispatch-v1"
ARMS = ("A", "B", "C")


def digest(value):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


@lru_cache(maxsize=1)
def setup():
    from gkbench import engine
    from npc_runtime import install

    engine.setup()
    if engine.provenance()["rules_version"] != 67:
        raise ValueError("Expected the fixed rules-67 engine")
    install()
    return Path(engine.native()[0].lib._name).resolve()


@lru_cache(maxsize=4)
def networks(threads):
    from controllers import create_policy
    from ghl_fan_budget import FanBudget

    setup()
    return create_policy(threads), FanBudget(threads=threads)


@lru_cache(maxsize=64)
def question(qid):
    if not qid.startswith("AS-") or Path(qid).name != qid:
        raise ValueError("Invalid GKBench question ID")
    return json.loads((SDK_QUESTIONS / (qid + ".json")).read_bytes())


def restore(case):
    from gkbench.referee import Referee

    setup()
    ref = Referee(question(case["id"]), int(case["seed"]))
    for action in case["prefix"]:
        ref.step(tuple(action))
    if ref.finished or tuple(case["setup_action"]) not in ref.legal():
        raise ValueError("Prefix did not reconstruct a legal setup")
    return ref


def scrub(ref, obs):
    """Only a round-tripped SDK-masked world crosses from evaluator to policy."""
    from gkbench.worlds import export_world, import_world

    rnd = random.Random(SCRUB_DOMAIN + digest(obs))
    return import_world(export_world(ref.sample_world(rnd)))


def visible_hand(obs):
    from conditional import card_key
    return Counter(card_key(card) for card in obs["hand"])


def full_history(case, forced):
    return list(case["prefix"]) + [case["setup_action"]] + list(forced)


def order_flags(case, forced, far, key):
    """Audit historical pile constraints after candidates are sealed; the policy never receives them."""
    path = full_history(case, forced)
    # audit_game observes a checkpoint immediately before its final action.
    # The final placeholder is legal and is never used to select or score an action.
    doc = {"id": case["id"], "seed": case["seed"],
           "moves": [{"action": a} for a in path + [far.legal()[0]]]}
    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8") as out:
        json.dump(doc, out)
        out.flush()
        flags = order_audit.audit_game(out.name, {len(path)}, DECK_DOMAIN + ":pins:" + key)[len(path)]

    # The historical audit detects ends/reordering only. Mark all live non-reshuffle insertions
    # as a conservative additional diagnostic, including interior insertions that it does not flag.
    from gkbench.referee import Referee
    ref = Referee(question(case["id"]), int(case["seed"]))
    inserted = set()
    for action in path:
        before, zones, _ = order_audit.zones(ref)
        ref.step(tuple(action))
        after, _, _ = order_audit.zones(ref)
        pre, post = set(before), set(after)
        reshuffle = not (pre & post) and bool(post.intersection(zones["grave"] + zones["hand"]))
        inserted.intersection_update(post)
        if reshuffle:
            inserted.clear()
        else:
            inserted.update(post - pre)
    if digest(ref.obs()) != digest(far.obs()):
        raise ValueError("Ordering audit ended at a different checkpoint")
    flags["live_nonreshuffle_insertions"] = len(inserted)
    return flags


def decide_case(case, *, worlds=4, threads=2, seconds=10, order=None):
    import controllers
    from conditional import intent

    ref = restore(case)
    net, _ = networks(threads)
    root = ref.obs()
    before = visible_hand(root)
    root_signature = digest(root)
    provided_hash = case.get("root_screen")
    if provided_hash is not None and provided_hash != root_signature:
        raise ValueError("Selected root observation disagrees with the panel")
    setup_action = tuple(case["setup_action"])
    root_end = time.monotonic() + seconds
    cursor, prep = controllers.build_hint(root, scrub(ref, root), setup_action,
                                          deadline=root_end, policy=net)
    forced, hint_log = [], []
    ref.step(setup_action)
    after_hand = before
    reveal_since_setup = False
    out = dict(key=case["key"], id=case["id"], family=case.get("family"),
               root_screen=root_signature, setup_action=list(setup_action), bank=int(case["bank"]),
               forced=forced, hint_history=hint_log, prep=prep, rules=67, requested_worlds=worlds)
    while not ref.finished:
        obs = ref.obs()
        hand = visible_hand(obs)
        reveal_since_setup |= bool(hand - after_hand)
        after_hand = hand
        hint, hint_metrics = controllers.consume_hint(cursor, obs)
        hint_log.append(dict(screen=digest(obs), hint=hint, forced=len(ref.legal())==1, metrics=hint_metrics))
        legal = ref.legal()
        if len(legal) != 1:
            if order is None:
                order = ("B", "C") if int(digest(case["key"])[:8],16)%2==0 else ("C","B")
            run = controllers.choose(obs, scrub(ref, obs), hint, threads=threads, order=order,
                                     worlds=worlds, seconds=seconds, policy=net)
            actions = {arm:list(run["actions"][arm]) for arm in ARMS}
            if any(tuple(action) not in legal for action in actions.values()):
                raise ValueError("Illegal arm at natural checkpoint")
            common = dict(status="decision", screen=digest(obs), branch_index=ref.decisions,
                          hint=hint, actions=actions, metrics=run["metrics"], order=list(order),
                          hint_metrics=hint_metrics, reveal=bool(reveal_since_setup),
                          new_visible_vs_root=bool(hand-before), turn_delta=obs["exam"]["turn"]-root["exam"]["turn"],
                          semantic_actions={arm:intent(obs,tuple(action)) for arm,action in actions.items()})
            out.update(common)
            out["order_audit"] = order_flags(case,forced,ref,case["key"])
            return out
        if len(forced) >= 1024:
            raise RuntimeError("Forced-action chain did not terminate")
        forced.append(list(legal[0]))
        ref.step(legal[0])
    out.update(status="terminal_before_choice", screen=None, branch_index=ref.decisions, actions={}, metrics={},
               reveal=bool(reveal_since_setup), score=int(ref.score), hint=None, order_audit=None)
    return out


def at_branch(case, decision):
    if case["key"] != decision["key"] or case["id"] != decision["id"] or int(case["bank"]) != decision["bank"]:
        raise ValueError("Mismatched intervention row")
    ref = restore(case)
    if digest(ref.obs()) != decision["root_screen"]:
        raise ValueError("Different screen at forced setup")
    ref.step(tuple(case["setup_action"]))
    for action in decision["forced"]:
        if ref.legal() != [tuple(action)]:
            raise ValueError("Nonforced action included in shared prefix")
        ref.step(tuple(action))
    if decision["status"]=="terminal_before_choice":
        if not ref.finished or ref.score!=decision["score"]:
            raise ValueError("Terminal prefix differs")
    elif ref.finished or digest(ref.obs()) != decision["screen"]:
        raise ValueError("Branch screen not reproduced")
    return ref


def evaluation_deck(ref, case, decision, index):
    if index == -1:
        return fj.as_true_game(ref, ref.battle.session.clone())
    if index < 0:
        raise ValueError("Expected -1 (natural) or a nonnegative conditional deck")
    pins = [(c["number"],c["end"]) for c in decision["order_audit"]["cards"] if c["pinned"]]
    if fj._PINS is None:
        fj._PINS = {}
    fj._PINS[case["key"]] = pins
    return fj.sampled_deck(ref, case["key"], index, DECK_DOMAIN)


def public_tail(ref, forced_action, bank, threads, seconds):
    """Each branch inherits the same initial credit, then accrues its own FanBudget credits."""
    _, fan = networks(threads)
    fan.bank=int(bank)
    t0, c0=time.monotonic(),time.process_time()
    ref.step(forced_action)
    moves=[list(forced_action)]
    soft=hard=number_searches=0
    while not ref.finished:
        if len(moves)>=1024:
            raise ValueError("Nonterminating terminal continuation")
        obs=ref.obs()
        legal=ref.legal()
        if len(legal)==1:
            # Release FanBudget returns a forced action before any bank update or model call.
            action=legal[0]
        else:
            end=time.monotonic()+seconds
            supplied=scrub(ref,obs)
            def worlds(count):
                if count!=1:raise ValueError("FanBudget expects one scrubbed world")
                return [supplied.clone()]
            fallback=[next((a for a in legal if a[0]=='play'),legal[0])]
            def incumbent(act):
                if time.monotonic()<end:fallback[0]=tuple(act)
            public=ref.public_meta()
            ctx=SimpleNamespace(obs=obs,public_meta=public,meta=public,loadout=ref.loadout_public,
                                worlds=worlds,deadline=end,budget=max(0.,end-time.monotonic()),
                                rng=random.Random(digest(obs)),logical_limit=0,record_incumbent=incumbent)
            ans=fan.decide(ctx)
            meta=ans.meta or {}
            expired=time.monotonic()>end
            hard+=int(expired)
            soft+=int(bool(meta.get("cutoff")))
            number_searches+=int(meta.get("native_searches",0))
            action=fallback[0] if expired else tuple(ans.action)
        if action not in legal:raise ValueError("Illegal public continuation action")
        ref.step(action)
        moves.append(list(action))
    return dict(action=list(forced_action),score=int(ref.score),moves=moves,cutoffs=soft,overruns=hard,
                final_bank=fan.bank,native_searches=number_searches,wall=time.monotonic()-t0,cpu=time.process_time()-c0)


def evaluate(case, decision, deck_index, *, threads=2, seconds=10):
    ref=at_branch(case,decision)
    common=dict(key=case["key"], deck_index=deck_index, screen=decision["screen"],
                bank=decision["bank"], kernel=fj.sha(setup()))
    if ref.finished or len({tuple(a) for a in decision["actions"].values()})==1:
        return dict(**common,structural_zero=True,scores=None,traces=[])
    start=evaluation_deck(ref,case,decision,deck_index)
    if digest(start.obs())!=decision["screen"]:
        raise ValueError("Scoring deck has a different public observation")
    acts={k:tuple(a) for k,a in decision["actions"].items()}
    runs={}
    order=sorted(set(acts.values()),key=lambda a:digest([case["key"],deck_index,a]))
    for a in order:
        arm_ref=fj.as_true_game(start,start.battle.session.clone())
        runs[a]=public_tail(arm_ref,a,decision["bank"],threads,seconds)
    return dict(**common,structural_zero=False,deck_hash=fj.deck_hash(start),
                scores={k:runs[a]["score"] for k,a in acts.items()},traces=list(runs.values()))


def verify(case,decision,terminal):
    """Starting from the question and natural seed, reconstruct the evaluator deck and replay recorded moves."""
    ref=at_branch(case,decision)
    if terminal["key"]!=case["key"] or terminal["screen"]!=decision["screen"]:
        raise ValueError("Terminal receipt belongs to a different checkpoint")
    if terminal["structural_zero"]:
        assert ref.finished or len({tuple(x) for x in decision["actions"].values()})==1
        assert terminal["scores"] is None and not terminal["traces"]
        return {"structural_zero":True,"paths":0,"moves":0}
    start=evaluation_deck(ref,case,decision,terminal["deck_index"])
    if fj.deck_hash(start)!=terminal["deck_hash"]:raise ValueError("Scoring deck fingerprint differs")
    scores={};n=0
    for row in terminal["traces"]:
        r=fj.as_true_game(start,start.battle.session.clone())
        assert row["moves"][0]==row["action"]
        for a in row["moves"]:r.step(tuple(a));n+=1
        assert r.finished and r.score==row["score"]
        scores[tuple(row["action"])]=r.score
    assert {k:scores[tuple(a)] for k,a in decision["actions"].items()}==terminal["scores"]
    return {"structural_zero":False,"paths":len(scores),"moves":n}

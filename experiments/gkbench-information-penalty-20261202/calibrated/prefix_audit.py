"""Independently replay actual calibrated Fan repairs with a previously charged prefix."""
import hashlib
import json
from pathlib import Path
import random
import sys
from types import SimpleNamespace

from calibrated_price import BETA, module_at

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "fan"), str(ROOT / "gkbench-p3-full-20261201")]
from calibrate import scenarios, read
from card_value import scale
from gkbench import engine
from gkbench.referee import Referee
from npc_runtime import install


def digest(items):
    return hashlib.sha256(json.dumps(items, separators=(",", ":")).encode()).hexdigest()


def main():
    engine.setup()
    install()
    assert engine.provenance()["rules_version"] == 67
    module = module_at(BETA)
    original_after = module.PriceSearch.after
    # Audit only re-solved suffixes following a nonzero prefix. Setting debug
    # preserves origin/ancestry in the released implementation.
    module.PriceSearch._audit = lambda self, line: None
    policy = module.FanPriceOn(threads=2)
    policy.audit = []
    rows, selected = [], []
    repair_count = 0

    def checked_after(search, lines, action, *, clone):
        nonlocal repair_count
        children = original_after(search, lines, action, clone=clone)
        for parent, child in zip(lines, children, strict=True):
            if not isinstance(parent, module.PricedLine) or child.session.finished or parent.path[:1] == (action,):
                continue
            repair_count += 1
            if not parent.prefix_events or abs(parent.prefix_price) < 1e-8:
                continue
            assert child.ancestry[:-1] == parent.ancestry and child.ancestry[-1] == action
            core = child.origin.clone()
            unit = scale(obs)
            prepared = search.priced
            assert prepared.scale == BETA * unit
            arr = prepared.weights
            prepared.lib.gk_info_begin(core._core, arr, len(arr), unit)
            try:
                def step(actions):
                    for move in actions:
                        assert move in core.legal_actions()
                        core.step(move, observe=False)
                step(parent.ancestry)
                before, prior_events = module.inspect_ledger(prepared.lib, core)
                assert prior_events == parent.prefix_events and abs(before) > 1e-8
                assert abs(BETA*before-parent.prefix_price) < 1e-6
                step([action])
                after, prefix_events = module.inspect_ledger(prepared.lib, core)
                assert prefix_events == child.prefix_events and abs(BETA*after-child.prefix_price) < 1e-6
                step(child.path)
                total, events = module.inspect_ledger(prepared.lib, core)
                assert core.finished and int(core.state.score) == child.raw and child.events == events
                err = abs(child.score-(child.raw-BETA*total))
                assert err < 1e-6 and abs(child.full_price-BETA*total) < 1e-6
                rows.append(dict(question=q["id"], family=q["family"], source_move=i, world=child.world,
                    prefix=parent.ancestry, discarded_move=parent.path[0], repair_action=action,
                    suffix_hash=digest(child.path), suffix_length=len(child.path), raw=child.raw, adjusted=child.score,
                    unit_before_repair=before, unit_after_repair_action=after, unit_total=total,
                    events_before_repair=prior_events, all_events=events, abs_error=err))
            finally:
                prepared.lib.gk_info_clear()
        return children

    module.PriceSearch.after = checked_after
    reference = read(HERE.parent / "fan/parity.json")["rows"]
    for (q, receipt, i), archived in zip(scenarios()[:10], reference, strict=True):
        assert (q["id"], i) == (archived["key"], archived["index"])
        # Choose cases on archival control-flow coverage alone.
        counts = archived["arms"]["on"]["stats"]["info_price"]
        if not (counts.get("priced_prefix_steps",0) and counts.get("repaired_suffixes",0)):
            continue
        cfg = read(ROOT / "gkbench-p3-full-20261201/questions" / (q["id"]+".json"))
        ref = Referee(cfg, receipt["seed"])
        for move in receipt["moves"][:i]:
            ref.step(tuple(move["action"]))
        obs = ref.obs()
        world = ref.sample_world(random.Random(f"direct-fan-audit/{q['id']}/{i}"))
        policy.bank = archived["initial_bank"]
        ctx = SimpleNamespace(obs=obs, worlds=lambda n:[world.clone()] if n==1 else [],
                              deadline=None, budget=0., record_incumbent=lambda action:None)
        count = len(rows)
        policy.decide(ctx)
        selected.append(dict(question=q["id"], family=q["family"], source_seed=receipt["seed"], source_move=i,
                             positive_repaired_routes=len(rows)-count))
    assert rows
    output = dict(slope=BETA, rules=67, controls="Archived development screens with both priced prefix steps and repairs; no test returns read.",
        positive_definition="Nonzero price before the repair action. Originally proposed next action displaced and a new native suffix computed, independently replayed at unit slope from the untouched pre-root origin.",
        screens=selected, all_repairs_seen=repair_count, positive_repaired_routes=len(rows),
        positive_families=len({r["family"] for r in rows}), max_absolute_error=max(r["abs_error"] for r in rows), rows=rows)
    (HERE/"prefix-audit.json").write_text(json.dumps(output,ensure_ascii=False,indent=2)+"\n")
    print({k:v for k,v in output.items() if k not in ("rows","controls","positive_definition")})


if __name__ == "__main__":
    main()

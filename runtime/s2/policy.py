"""S2: paired root racing and reuse of common public continuation moves."""
import math
from pathlib import Path
import statistics
import time

from gkbench.algos.base import Algorithm, Decision

from .core import canonical_world, decision_seed
from .plan import merge, predict, root_vectors
from .race import race_look
from .screen import public_screen

SEED_DOMAINS = (0, 0x369DEA0F31A53F85, 0xC92F64C42AE35DE3)
BLOCK_SIZE = 8


class S2(Algorithm):
    name = "ghl-s2-uinet22"
    title = "S2 成对竞选与续行复用 / S2 Paired Racing and Plan Reuse"
    needs_gkms = True
    timed_search = None
    about = {
        "family": name, "family_name": title, "sees": "screen",
        "summary": "UINet 2.2 提名最多三个动作，用共同牌序逐批比较，并复用模拟世界一致支持的后续动作。 / "
                   "UINet 2.2 proposes up to three moves. Paired simulated deals rank them and supply reusable continuations.",
        "detail": [
            "每批八个模拟世界，配对共享前四张牌，剩余牌堆互为逆序。每个世界用 10,000 次状态转移的 GNRPA 搜索续行。",
            "公开画面与牌堆张数符合预测，且至少十六个世界支持计划时，执行计划中的下一步。",
            "Each block of eight worlds pairs a shared four-card prefix with reversed tails. GNRPA uses 10,000 transitions per continuation.",
            "The next planned move requires a matching public screen and pile size, a legal move and support from at least sixteen worlds.",
        ],
        "links": [{"title": "源码 / Source", "url": "https://github.com/yzhouwang/gkbench-baselines"}],
    }

    def __init__(self, threads=1, model_path=None):
        from gkbench import engine
        from runtime.s2_model import PublicPolicy

        self.threads = int(threads)
        if self.threads < 1:
            raise ValueError("threads must be positive")
        # The engine can change cwd when it loads master data.
        model_path = Path(model_path).expanduser().resolve() if model_path else None
        super().__init__(threads=self.threads, uinet="2.2", transitions=10_000,
                         worlds_per_block=BLOCK_SIZE, race_blocks=3, plan_min_worlds=16)
        engine.setup()
        engine.master()
        native, _ = engine.native()
        if native.exam_rules_version != 67:
            raise ValueError(f"S2 requires exam rules 67, got {native.exam_rules_version}")
        engine.prior()
        self.net = PublicPolicy(threads=self.threads, model_path=model_path)
        self.begin(None)

    def begin(self, ctx):
        self.bank = 0
        self.plan = None
        self.plan_why = ""

    def _continuation(self, base, legal):
        if self.plan is None:
            return self.plan_why or "first", None
        screen, pile, steps = self.plan
        if not steps:
            return "ended", None
        if pile != len(base.deck.deck):
            return "pile", None
        if screen != public_screen(base):
            return "screen", None
        if steps[0]["move"] not in legal:
            return "illegal", None
        if steps[0]["n"] < 16:
            return "min", None
        return "", steps

    def decide(self, ctx):
        legal = list(map(tuple, ctx.obs["legal"]))
        if not legal:
            raise ValueError("No legal actions")
        if len(legal) == 1:
            return Decision(legal[0], dict(forced=True, native_searches=0, world_actions=0))
        weights = self.net.probabilities(ctx.obs)
        if len(weights) != len(legal):
            raise ValueError("UINet and GKBench disagree on the number of legal actions")
        p = dict(zip(legal, map(float, weights)))
        menu = sorted(legal, key=lambda action: (-p[action], action))[:3]
        neff = math.exp(-sum(v * math.log(v) for v in p.values() if v > 0))
        logits = {action: math.log(max(v, 1e-30)) for action, v in p.items()}
        choice = menu[0]
        record = getattr(ctx, "record_incumbent", None)
        if record:
            record(choice)
        deadline = getattr(ctx, "deadline", None)
        if deadline is None and getattr(ctx, "budget", 0):
            deadline = time.monotonic() + ctx.budget
        if deadline is not None:
            deadline -= 0.12

        world = ctx.worlds(1)[0]
        seed = decision_seed(ctx.obs)
        base = canonical_world(world.clone(), seed)
        why, planned = self._continuation(base, legal)
        self.plan, self.plan_why = None, ""
        meta = dict(initial_credit=self.bank, neff=neff, native_searches=0, world_actions=0,
                    cutoff=0, early_stop=0, sampling_mode="reverse", estimator_mode="arithmetic",
                    cache_hits=0, cache_cpu=0.0, plan=-1 if planned is None else 1,
                    plan_n=planned[0]["n"] if planned else 0,
                    plan_kind=planned[0]["kind"] if planned else "", plan_why=why)
        if planned:
            choice = planned[0]["move"]
            self.plan = predict(base, choice, planned[1:])
            meta.update(allocation="reused", width=0, sampled_worlds=0, final_credit=self.bank,
                        blocks=0, selected_roots=0, completed_roots=0, root_values=[],
                        pick_rank=menu.index(choice) if choice in menu else -1)
            return Decision(choice, meta)

        totals, call_plans = {}, []
        ordered_legal = sorted(legal)

        def evaluate(roots, block):
            def incumbent(vectors):
                nonlocal choice
                if len(vectors) != len(roots):
                    return
                values = {a: totals.get(a, ()) + v for a, v in vectors.items()}
                if len({len(v) for v in values.values()}) != 1:
                    return
                choice = min(values, key=lambda a: (-sum(values[a]), a))
                if record:
                    record(choice)

            values, stats, plans = root_vectors(world, ordered_legal, roots, self.threads,
                                                deadline, seed ^ SEED_DOMAINS[block], incumbent,
                                                timed_search=self.timed_search)
            call_plans.append(plans)
            meta["native_searches"] += stats["native_searches"]
            meta["cutoff"] |= int(bool(stats.get("cutoff")))
            meta["world_actions"] += len(roots) * BLOCK_SIZE
            for action, scores in values.items():
                totals[action] = totals.get(action, ()) + scores

        if neff < 1.25:
            roots = menu[:2]
            z = 0.0
            for block in range(2):
                evaluate(roots, block)
                if meta["cutoff"] or any(a not in totals for a in roots):
                    break
                if block == 0:
                    a, b = (totals[r] for r in roots)
                    diff = [sum(a[i:i + 2]) - sum(b[i:i + 2]) for i in range(0, len(a), 2)]
                    mean, sd = statistics.fmean(diff), statistics.stdev(diff)
                    z = mean / (sd / math.sqrt(len(diff))) if sd else (math.copysign(math.inf, mean) if mean else 0.0)
                    if abs(z) >= 2.0:
                        meta["early_stop"] = 1
                        break
            # A constant nonzero paired advantage has an infinite z-score. Keep
            # its sign for diagnostics while producing valid hosted-request JSON.
            margin = z if math.isfinite(z) else ("+inf" if z > 0 else "-inf")
            meta.update(allocation="screen", width=len(roots), sampled_worlds=len(totals.get(roots[0], ())),
                        pilot_margins=[margin])
        else:
            alive = menu
            trace = []
            for block in range(3):
                evaluate(alive, block)
                done = (block + 1) * BLOCK_SIZE
                if meta["cutoff"] or any(len(totals.get(a, ())) != done for a in alive):
                    break
                choice, alive, _, _ = race_look(alive, totals, logits)
                trace.append(len(alive))
                if record:
                    record(choice)
                if len(alive) == 1:
                    break
            meta.update(early_stop=int(bool(trace) and len(trace) < 3),
                        allocation="expanded" if len(menu) >= 3 else "ordinary", width=len(menu),
                        sampled_worlds=len(totals.get(choice, ())), race_alive=trace)

        self.bank = max(self.bank + 64 - meta["world_actions"], 0)
        own = [plans[choice] for plans in call_plans if choice in plans]
        steps = merge(own) if not meta["cutoff"] else []
        self.plan = predict(base, choice, steps) if steps else None
        self.plan_why = "" if steps else "cutoff" if meta["cutoff"] else "blocks" if own and all(own) else "split"
        meta.update(final_credit=self.bank, blocks=len(call_plans), selected_roots=meta["width"],
                    completed_roots=len(totals), root_values=[(a, sum(v)) for a, v in totals.items()],
                    pick_rank=menu.index(choice) if choice in menu else -1)
        return Decision(choice, meta)

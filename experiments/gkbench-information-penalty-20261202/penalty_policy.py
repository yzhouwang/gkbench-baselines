"""Rank two public actions by native, optionally information-penalized GNRPA."""
import math
import random
import sys
import time
from pathlib import Path
from concurrent.futures import wait

HERE = Path(__file__).resolve().parent
for directory in (HERE / "native", HERE / "value", HERE.parent / "gkbench-baselines-release/algorithms"):
    sys.path.insert(0, str(directory))

from gkbench.algos.base import Algorithm, Decision
from ghl_p3 import canonical_world, decision_seed, _pool
from ghl_uinet_prior import PublicPolicy

WORLDS = 16
TRANSITIONS = 10_000


class PenaltyOff(Algorithm):
    name = "gnrpa-recycle-control"
    title = "普通路线搜索对照 / Unpenalized GNRPA Control"
    needs_gkms = True
    enabled = False
    transitions = TRANSITIONS

    def __init__(self, threads=2):
        from gkbench import engine
        from uinet.teacher import Teacher
        self.threads = threads
        engine.setup()
        self.net = PublicPolicy(threads=threads)
        self.pool = _pool(threads)
        self.teacher = Teacher(worlds=WORLDS, transitions=self.transitions, mode="ui")
        super().__init__(threads=threads, worlds=WORLDS, transitions=self.transitions, penalty=self.enabled)

    def decide(self, ctx):
        from GakumasCLI.native.native_session import NativeUnsupported
        from penalty_native import Prepared
        from card_value import scale, weights
        legal = [tuple(a) for a in ctx.obs["legal"]]
        if len(legal) == 1:
            return Decision(legal[0], {"forced": True})
        if not legal or any(a[0] not in ("end", "drink", "play") for a in legal):
            raise ValueError(f"Unsupported exam action menu: {legal}")
        start = time.monotonic()
        deadline = getattr(ctx, "deadline", None)
        if deadline is None:
            deadline = start + (getattr(ctx, "budget", 0.) or 10.)
        ranked = sorted(zip(legal, self.net.probabilities(ctx.obs)), key=lambda pair: (-pair[1], pair[0]))
        menu = [action for action, _ in ranked[:2]]
        best = menu[0]
        record = getattr(ctx, "record_incumbent", None)
        if record:
            record(best)
        seed = decision_seed(ctx.obs)
        canonical = canonical_world(ctx.worlds(1)[0], seed)
        if sorted(canonical.legal_actions()) != sorted(legal):
            raise ValueError("Masked world and public legal actions differ")
        search = Prepared(canonical, weights(), self.enabled, self.transitions, scale=scale(ctx.obs))
        rng = random.Random(seed)
        raw = [0., 0.]
        corrected = [0., 0.]
        timing = []
        events = [0, 0]
        counters = {"expansions": 0, "rollouts": 0, "scored_calls": 0}
        completed = 0
        refusal = None
        for k in range(WORLDS):
            # A full two-candidate comparison sets the next incumbent. The reserve is
            # based solely on this turn's completed blocks and wall time, never their score.
            reserve = .16 + (1.15 * max(timing[-3:]) if timing else 0.)
            if time.monotonic() + reserve >= deadline:
                break
            before = time.monotonic()
            world = self.teacher._world(canonical, rng.getrandbits(32) or 1, rng.getrandbits(32))
            jobs = []
            try:
                for action in menu:
                    jobs.append(self.pool.submit(search.score, world.clone(), action, 182 + k))
                rows = [job.result() for job in jobs]
            except NativeUnsupported as exc:
                refusal = str(exc)
                break
            finally:
                # Do not let work from an abandoned pair overlap the next turn.
                wait(jobs)
            for row in rows:
                for key in ("expansions", "rollouts"):
                    counters[key] += row.get(key, 0)
                counters["scored_calls"] += 1
            if any(row["status"] for row in rows):
                refusal = [row.get("reason",row["status"]) for row in rows]
                break
            if time.monotonic() >= deadline:
                break
            for i,row in enumerate(rows):
                if not math.isfinite(row["value"]) or not math.isfinite(row["raw"]):
                    raise ValueError("Invalid native objective")
                raw[i] += row["raw"]
                corrected[i] += row["value"]
                events[i] += row["events"]
            completed += 1
            best = menu[int(corrected[1] > corrected[0])]
            if record:
                record(best)
            timing.append(time.monotonic() - before)
        return Decision(best, dict(enabled=self.enabled, root_menu=menu, requested_worlds=WORLDS,
                                   completed_worlds=completed, cutoff=int(completed<WORLDS and refusal is None),
                                   refusal=refusal, raw_sums=raw, objective_sums=corrected,
                                   winning_path_events=events, transitions_per_search=self.transitions,
                                   **counters))


class PenaltyOn(PenaltyOff):
    name = "gnrpa-recycle-penalty"
    title = "重洗抽牌信息罚分搜索 / Recycle-Draw Information-Penalized GNRPA"
    enabled = True


class PenaltyOffMatched(PenaltyOff):
    name = "gnrpa-recycle-budget-control"
    title = "开发集计时校准对照 / Development-Calibrated Compute Control"
    transitions = 15_100

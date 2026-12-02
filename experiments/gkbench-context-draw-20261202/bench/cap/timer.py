"""Apply the same OS CPU budgets to either registered GKBench policy."""
import hashlib
import json
import os
from pathlib import Path
import random
import signal
import sys
import time
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import run

base = run.base
runner = base.runner
original_isolated = runner.IsolatedPolicy
PER_GAME = 25.0
PER_DECISION = 1.5
TIMER_RESERVE = 0.030


class CPUClock:
    """Search modules only use this facade to compare deadlines with monotonic()."""
    monotonic = staticmethod(time.process_time)

    def __getattr__(self, name):
        return getattr(time, name)


def install_cpu_clock(policy):
    import ghl_neural_top_two
    import ghl_fan_budget
    modules = [ghl_neural_top_two, ghl_fan_budget]
    if policy.name in ("fan-paired-draw-value", "fan-public-context-draw"):
        import draw_policy
        modules.extend([draw_policy.backend, draw_policy.backend.release])
    for module in modules:
        module.time = CPUClock()


def scorer(channel, arm, threads):
    from gkbench.worlds import import_world
    try:
        runner.environment()
        policy = run.Metered(arm, threads).policy
        install_cpu_clock(policy)
        signal.signal(signal.SIGPROF, signal.SIG_DFL)
        channel.send(("ready", None))
        while True:
            message = channel.recv()
            if message is None:
                break
            data, allowance, bank = message
            obs, meta, loadout, blob, seed, limit, _, first = data

            def worlds(count):
                if count != 1 or blob is None:
                    raise ValueError("Only one public resampling base is available")
                return [import_world(blob)]

            start = time.process_time()
            channel.send(("cpu_start", start))
            signal.setitimer(signal.ITIMER_PROF, allowance - TIMER_RESERVE)
            try:
                ctx = SimpleNamespace(obs=obs, meta=meta, public_meta=meta, loadout=loadout,
                                      rng=random.Random(seed), worlds=worlds, logical_limit=limit,
                                      deadline=start + allowance, budget=allowance,
                                      record_incumbent=lambda a: channel.send(("incumbent", a)))
                if first:
                    policy.begin(ctx)
                policy.bank = bank
                result = policy.decide(ctx)
            finally:
                signal.setitimer(signal.ITIMER_PROF, 0)
            elapsed = time.process_time() - start
            info = dict(result.meta or {})
            info.update(policy_cpu_seconds=elapsed, legal_count=len(obs["legal"]), returned_bank=policy.bank)
            channel.send(("done", (result.action, info)))
    except (EOFError, BrokenPipeError):
        pass
    except BaseException:
        import traceback
        channel.send(("error", traceback.format_exc()))
    finally:
        channel.close()


class CappedPolicy(original_isolated):
    def __init__(self, arm, threads):
        super().__init__(arm, threads)
        self.remaining = PER_GAME
        self.bank = 0
        self.children_at_launch = None

    def start(self):
        if self.process is None:
            self.children_at_launch = base.children_seconds()
        super().start()

    def decide(self, ref, obs, row, turn, seconds, limit):
        from gkbench.worlds import export_world
        start_wall = time.monotonic()
        allowance = min(self.remaining, PER_DECISION)
        fallback = runner.public_fallback(obs)
        info = {"legal_count": len(obs["legal"]), "cpu_allowance": allowance}
        if allowance <= TIMER_RESERVE + 0.005 or len(obs["legal"]) == 1:
            info.update(policy_cpu_seconds=0., exhausted_game=allowance <= TIMER_RESERVE + 0.005)
            return fallback, info, time.monotonic() - start_wall
        self.start()
        wall_limit = time.monotonic() + seconds
        seed = f"p4:scrub:{row['id']}:{row['seed']}:{turn}"
        blob = export_world(ref.sample_world(random.Random(seed)))
        public_seed = hashlib.sha256(json.dumps(obs, sort_keys=True).encode()).hexdigest()
        payload = (obs, ref.public_meta(), ref.loadout_public, blob, public_seed, limit, wall_limit, self.first)
        self.channel.send((payload, allowance, self.bank))
        self.first = False
        cpu_start = None
        while True:
            wait = max(0., wall_limit - time.monotonic())
            if wait <= 0 or not self.channel.poll(wait):
                reason = "wall_guard"
                break
            try:
                kind, value = self.channel.recv()
            except (EOFError, ConnectionResetError):
                self.process.join(1)
                if self.process.exitcode != -signal.SIGPROF:
                    raise RuntimeError(f"Unexpected policy exit {self.process.exitcode}")
                reason = "cpu_guard"
                break
            if kind == "cpu_start":
                cpu_start = value
            elif kind == "incumbent":
                fallback = tuple(value)
            elif kind == "error":
                raise RuntimeError(value)
            elif kind == "done":
                action, metrics = value
                self.bank = metrics.pop("returned_bank")
                self.remaining -= metrics["policy_cpu_seconds"]
                return tuple(action), dict(info, **{k:v for k,v in metrics.items() if k != "legal_count"}), time.monotonic()-start_wall
            else:
                raise RuntimeError(f"Unexpected scorer message {kind}")
        self.close()
        # A scorer is the gaming process's only child. waitpid accounting includes a
        # killed native call and allows us to subtract everything before this decision.
        elapsed = base.children_seconds() - self.children_at_launch - (cpu_start or 0.)
        self.remaining -= max(0., elapsed)
        info.update(policy_cpu_seconds=max(0., elapsed), returned_incumbent=True)
        info[reason] = True
        return fallback, info, time.monotonic()-start_wall

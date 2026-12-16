"""The study's arms: a name, the player class and its switches. One arm a process."""
ARMS = {
    # the released S2 class itself (FanBudget Pro's search without a clock): the parity reference
    "release": dict(cls="release", cfg={}),
    # the study's re-written loop with every switch at its released value: must equal "release" move for move
    "base": dict(cls="pmx", cfg={}),
    # A: log units
    "log": dict(cls="pmx", cfg=dict(chooser="log")),
    "loglog": dict(cls="pmx", cfg=dict(chooser="log", inner="log")),
    "inlog": dict(cls="pmx", cfg=dict(inner="log")),
    # G: budget shape
    "t5k": dict(cls="pmx", cfg=dict(transitions=5_000)),
    "t7k": dict(cls="pmx", cfg=dict(transitions=7_500)),
    "t2k": dict(cls="pmx", cfg=dict(transitions=2_500)),
    "t20k": dict(cls="pmx", cfg=dict(transitions=20_000)),
    "t5k-b6": dict(cls="pmx", cfg=dict(transitions=5_000, race_blocks=6, screen_blocks=4)),
    "b6": dict(cls="pmx", cfg=dict(race_blocks=6, screen_blocks=4)),
    "noreuse": dict(cls="pmx", cfg=dict(reuse=False)),
    # W: worlds by expected loss (the race goes on past a look while the bound on the pick's expected loss is
    # large; rivals stay within 1.5 posterior deviations, all three may stay). 600 searches a decision is about
    # 4.4 s on the hosted machine at its mean cost a search and under 10 s at the slowest cost seen (PLAN 7).
    "wl4": dict(cls="pmx", cfg=dict(race_blocks=6, keep_sd=1.5, keep_max=3, stop_loss=0.004, max_searches=600,
                                    time_guard=1.5)),
    "wl2": dict(cls="pmx", cfg=dict(race_blocks=12, keep_sd=1.5, keep_max=3, stop_loss=0.002, max_searches=600,
                                    time_guard=1.5)),
    "wl1": dict(cls="pmx", cfg=dict(race_blocks=24, keep_sd=1.5, keep_max=3, stop_loss=0.001, max_searches=600,
                                    time_guard=1.5)),
    # the fixed-budget control: every nominee gets three blocks (24 worlds), nothing is dropped, no loss rule
    "f24": dict(cls="pmx", cfg=dict(race_blocks=3, keep_sd=1e9, keep_max=3)),
    # probe F: f24 with another solver seed base (the same worlds solved again), judged at single screens
    "f24s": dict(cls="pmx", cfg=dict(race_blocks=3, keep_sd=1e9, keep_max=3, solver_seed=9182)),
    # six blocks for every nominee: used by the judge at single screens, not played
    "f48": dict(cls="pmx", cfg=dict(race_blocks=6, keep_sd=1e9, keep_max=3)),
    # T: timing handicaps in the race's prior mean
    "tdrink": dict(cls="pmx", cfg=dict(drink_shift=0.04)),
    "tend": dict(cls="pmx", cfg=dict(end_shift=0.03)),
}

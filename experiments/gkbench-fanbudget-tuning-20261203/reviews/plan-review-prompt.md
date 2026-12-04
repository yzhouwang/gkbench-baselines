You are reviewing, read-only, the plan and code of a hyperparameter-tuning study before its first tuning game. The
files in this directory are a redacted copy: placeholders in angle brackets stand for private names and paths; treat
them as opaque and do not ask about them.

Context. GKBench ranks screen-only players of a card game's exams against an upper bound found with the deck order
known; the site ranks by a geometric mean of score ratios. FanBudget (frozen/gkbench-six-20261201/fusion/
fusion_policy.py, class _FanAllocatedBase and FanBudget) is our player: a neural net proposes moves, and native GNRPA
search scores the top two on sampled decks, in pairs sharing the next four draws with the tail reversed
(frozen/.../scenarios/scenario_policy.py, make_worlds), with an entropy rule that spends less on easy decisions and
more on hard ones (a "bank" of world-actions). Its constants were set by hand. The study (PLAN.md) tunes them with
paired local games on 5,120 recorded practice deals, then confirms the one chosen setting on new deals. fbtune/ is
the study's code: policy.py (decision rules, DEFAULTS meant to equal the frozen player), search.py (worlds and
native search with transitions, prior scale, prefix as parameters), cache.py (a decision cache shared by settings),
play.py (runner), settings.py (the 28 screened settings), stats.py (the paired hierarchical bootstrap; it reproduces
an earlier study's published number exactly). Step 0 (running now) checks that the copy at DEFAULTS reproduces the
recorded frozen games move for move.

Please answer, citing file:line:
1. Parity: can fbtune/policy.py + fbtune/search.py at DEFAULTS ever decide differently from the frozen FanBudget
   (compare decide(), fan_root_vectors, make_worlds, Search.complete/native_line, _round_search)? Any state carried
   between decisions or games that differs (bank, caches, worker objects)?
2. The decision cache: is the key complete (could two calls with the same key give different vectors)? Could a hit
   change a decision, a later decision, the bank, or recorded CPU/work in a way that biases a comparison between
   settings? Is the verify/insert check adequate?
3. Design: the racing rule, the factorial, the final-setting rule with two CPU classes, the confirmation sets
   (C1 new seeds on the tuning questions, C2 new seeds on other questions), its arms, the shipping rule and power.
   Is any selection effect left uncontrolled? Is the per-collection secondary arm (PLAN.md §5.8, an exception to
   "three arms on confirmation") acceptable, or should prediction 4 be judged another way?
4. The settings: are any mis-specified (bank accounting, odd world counts, the sequential stop rule, the estimator
   variant, groups of four, the prior scaling of a table that is a bias added to policy weights)? Anything important
   missing or pruned wrongly?
5. CPU/wall classes and the timing protocol (PLAN.md §8): is the worst-step criterion sound?
6. The prediction verdict rules (§10).

Format: "### P0 — must fix before the screen", "### P1 — should fix", "### P2 — minor", each finding with the file
and line and a concrete fix. Be specific and brief; do not restate the plan.

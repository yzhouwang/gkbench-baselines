# Tuning FanBudget's constants: plan (2026-12-03, fixed before any tuning game)

FanBudget is our screen-only GKBench player. UINet 2.1 proposes moves; native GNRPA search scores the top two on
sampled decks, in pairs that share the next four draws and reverse the tail. An entropy rule spends less on easy
decisions and more on hard ones. Its constants were set by hand on one evening and never tuned.

On 2026-12-03 the user asked for a session that tunes them, with paired local games, and confirms the best setting
once on deals tuning never touched. Local compute on the Mac and the workstation is approved; nothing else is.
Nothing goes to gakumas.wiki. A hosted run of the tuned setting needs the user's own confirmation.

This file was committed before any tuning game. §10's predictions are registered unchanged. A later change to the
design is added as a dated amendment below the original text, never edited into it.

## 1. What is fixed

- **The frozen player.** `gkbench-six-20261201/fusion/fusion_policy.py::FanBudget`, as pinned by
  `fusion/freeze-fan_budget.json`, with UINet 2.1 (`gkms_uinet.onnx`, sha256 5895807a…). Read, never changed.
- **The parametrised copy:** `fbtune/policy.py` (decision rules) and `fbtune/search.py` (worlds and native search).
  It imports the frozen modules. It re-writes only the lines that hold a constant, each next to the line it
  replaces. With `policy.DEFAULTS` it must play exactly as the frozen player (Step 0, §2).
- **Rules and engine:** GKBench rules 67, the rules-67 SDK and engine of the GKBench studies, and the memo kernel
  (Mac `<native kernel>`, workstation `<native kernel>`), as in uinet22's E2.
- **Games:**
  - one thread a game, no deadline, bank reset at a game's start, as E2;
  - the runner hands the player the same scrubbed world E2 did (`fbtune/common.py::fan_ctx`, copied from uinet22);
  - the referee scores the game.
- **No training, and no change to UINet.** UINet 2.2 (`uinet22-models/v22/uinet22.onnx`, sha256 935c7bae…) is used
  only as the proposer in one confirmation arm (§6).

## 2. Step 0: the parametrised copy plays as the frozen one

- **Control on the tuning set:** `fbtune/play.py --settings control` (all DEFAULTS) on E2's first 256 units of each
  collection (rr < 256: 1,280 deals, a superset of the 256 stratified deals asked for).
  - **Bar:** every game's score **and** every move equal E2's recorded `fan21` and `moves_fan21`.
  - Any mismatch stops the study until it is explained.
- **Machine parity:** both machines play the control on rr < 7 (35 deals) in separate runs with no cache. Bar: the
  two agree in every score and move, and both equal `fan21`.
- **Threads:** the timing runs (§8) play at 2 threads. Bar: their moves equal the 1-thread games' on the same deals.
  If they do not, CPU and wall are still reported, and this is written down.
- **The decision cache** (`fbtune/cache.py`):
  - **What it does:** it stores the per-world score vectors of each search call. The key is every input: the
    screen, the scrubbed world's blob, candidates, world count, seed, the search parameters and the search code's
    sha256. Settings that reach the same screen with the same call reuse it. Results do not change.
  - **Checks:**
    - every insert that meets an existing key must equal it, or the run stops;
    - `--cache-verify 0.02` recomputes 2 % of hits;
    - merging the two machines' files (`fbtune/merge_cache.py`) refuses any key whose payloads differ;
    - Step 0 itself runs with the cache filling, so the cached path is in the parity test.

## 3. The settings of the screen

One knob at a time from the frozen defaults (`fbtune/settings.py`, 28 settings and the control). The groups are
also the units of the factorial (§5).

| group | setting | changes | why |
|---|---|---|---|
| low (screen path) | low-gate-1.5, low-gate-2.0 | neff gate 1.25 → 1.5 / 2.0 | more decisions screened, more bank |
| | low-margin-0.01, low-margin-0.05 | early-stop margin 0.02 → 0.01 / 0.05 | stop more / less often |
| | low-seq-z2 | two blocks and a margin → a sequential paired test | **Test:** blocks of 4 worlds; after each block, z of the pair differences, relative as the margin. **Stop:** \|z\| ≥ 2 with ≥ 4 pairs, at most 16 worlds. Unlike the frozen rule, it may stop when the second candidate leads |
| rich (expanded path) | rich-gate-2.0 | gate 2.5 → 2.0 | the bank, not the gate, binds today (0.7 % of decisions are expanded) |
| | rich-16 | 3 candidates × 16 worlds (was 24/32) | a 3-wide menu affordable after one early stop |
| worlds | ord-12 | ordinary 12 worlds, income 32 | same CPU; 8 world-actions a decision banked for the rich path |
| | ord-20 | ordinary 20, income 40 | more worlds at ~1.25× |
| | ord-8, ord-32 | every world count × 0.5 / × 2 (income too) | fewer / more worlds at fixed transitions |
| | income-40 | income 32 → 40 | rich path more often at ~1.1× |
| search | trans-2500, -5000, -12000, -20000, -40000 | transitions a native search | 12,000 is about the 1.2× limit |
| | joint-x2 | worlds × 2, transitions 5,000 | same CPU, more worlds |
| | joint-half | worlds × 0.5, transitions 20,000 | same CPU, deeper search |
| prefix | prefix-0, -2, -8 | shared draws 4 → 0 / 2 / 8 | 0 is a pure reversed pair |
| | group-4 | groups of four | shared prefix; tails: rest, reversed, rotated by half, rotated and reversed |
| prior | prior-off, prior-0.5, prior-2 | the native prior table: none, or every weight × 0.5 / × 2 | **Off:** the core's built-in bias (the core's own built-in default) |
| estimator | est-logpair | ordinary and screen choices by Σ log(pair mean) instead of Σ scores | the site ranks by a geometric mean |

**Pruned, with reasons:**
- **Rich-path shrinkage weight.** The EB rule's prior term is (1 − λ)·γ·Δlogit, with λ ≈ 0.97 and γ ≈ 0.05: at
  most about 0.002 a logit of gap. Even × 3 it cannot move a choice measurably, and the path runs on 0.7 % of
  decisions.
- **Rich menu width 4.** At the frozen world counts it needs 96 world-actions, so it would make the rich path even
  rarer. Alone it is unmeasurable.
- **A prefix that adapts to turns left or pile size.** There is no principled rule yet. If the fixed lengths show a
  gradient, a rule can be tried after this study.
- **Stabilization (3)** was not on the starting list and stays fixed.

## 4. Tuning set and statistics

- **Tuning set:** E2's 5,120 deals (`units/e2.json`, rr < 1024; 81 evaluation families of uinet22's split).
- **Control:** E2's recorded `fan21` (frozen FanBudget, UINet 2.1). It is not replayed, except rr < 256 in Step 0.
- **Per deal:** x = log max(1, score of the setting) − log max(1, fan21).
- **Point** (as E2, `fbtune/stats.py`, which reproduces E2's +1.49 % [+0.45, +2.51] exactly): the mean of x per
  family, then over the families of each collection, then over the five collections. Reported as exp(·) − 1.
- **Interval:** hierarchical paired bootstrap (families within collection, then deals within family), 20,000
  replicates, seed 20261203, 95 % percentile. The racing rule (§5) uses the bootstrap SE on the log scale, with
  4,000 replicates.
- **Precision:** fan22 against fan21 on these deals has SE 1.03 % at rr < 256, 0.72 % at rr < 512, and 0.52 % on
  all 5,120. A setting that changes fewer games is more precise.

## 5. Screen, racing and factorial (rules written before any tuning game)

1. **S1:** every setting of §3 on rr < 256 (1,280 deals, 256 a collection).
2. **After S1:**
   - A setting is clearly behind if point + 1.645·SE < 0 on the log scale (its one-sided 95 % upper bound is
     below 0). It stops.
   - Of the rest, the 10 with the highest point continue. Ties go to lower CPU.
3. **S2:** those settings on rr 256–511, so they have 2,560 deals.
4. **After S2:**
   - Clearly behind (the same rule) stops.
   - Of the rest, at most 5 with point > 0, highest first, continue.
5. **S3:** those settings on rr 512–1023, so they have all 5,120.
6. **Factorial:**
   - **Knobs:** take the best S3 level of each group (§3's groups) that has an S3 level with point > 0. The
     factorial uses the top 3 such groups by point; if fewer groups qualify, it uses those.
   - **One conflict rule:** a joint-x2 or joint-half level sets the world counts too, so it cannot be combined with
     a "worlds" level. In that case the next group is taken.
   - **Cells:** the factorial has 2^k cells (k ≤ 3). The control and the single-knob cells already exist. The new
     cells (at most 4) play all 5,120 deals.
   - **If no S3 setting has point > 0:** the final setting is the control. No confirmation games are played; the
     report says so.
7. **The final setting:** among every setting with all 5,120 deals (S3 and the factorial cells):
   - the **class A winner** is the highest point in class A (§8: CPU a step ≤ 1.2 × the control's, worst step
     < 8 s);
   - the **class B winner** is the highest point at any CPU with worst step < 8 s;
   - the final setting is the class A winner, unless the class B winner's point is at least 1.0 percentage point
     higher. Then it is the class B winner.

   Both winners are named in the report either way.
8. **Per-collection setting (secondary):**
   - **Choice:** for each collection, the factorial cell with the highest point on that collection's tuning
     deals.
   - **Where played:** where it differs from the final setting, it plays that collection's C1 deals as a secondary
     arm. This is the one exception to "three arms" in §6, fixed here before any tuning game.
   - **Status:** it can never become the final setting. It exists only to test prediction 4.
   - **If there is no factorial:** no per-collection setting is played.

## 6. Confirmation (played once; no tuning game ever plays these deals)

- **C1** (`units/confirm.json`, sha256 bacd56b3…):
  - **Deals:** 5,120 new deals of the tuning questions, keys `fbtune:confirm:<question>:<deal>`. The layout is
    E2's: 1,024 a collection, round-robin over the 81 evaluation families and their 121 questions.
  - **What is new:** the seeds only. The questions and families are the tuning set's.
- **C2** (`units/confirm-hifcore.json`, sha256 21f2b2bc…):
  - **Deals:** 960 new deals of the 120 HIF core questions (89 families), 8 a question, keys
    `fbtune:hifcore:<question>:<k>`.
  - **What is new:** these questions and families are not in the tuning set. They were played by the hosted HIF core
    runs (the site's hidden deals) and by uinet22's local round (other practice seeds). Here the seeds are new.
- **Checked by `fbtune/make_confirm_units.py`:** no key or (question, seed) repeats any of E2's 7,680 units or
  uinet22's 960 HIF core units. No HIF core family is in E2.
- **Not available:** fresh families. Every HIF family is now in uinet22's split, and the other collections were
  used by earlier panels (uinet22 CLAIMS.md).
- **Arms:**
  - the control (the parametrised copy at DEFAULTS, proven identical in Step 0);
  - the final setting with UINet 2.1;
  - the final setting with UINet 2.2;
  - the per-collection secondary arm, where §5 says.
- **Frozen check:** 64 C1 deals of the control arm are also played by the frozen `FanBudget` class itself. Bar:
  identical scores and moves.
- **Endpoints:**
  - **Primary:** final@2.1 against the control on C1, weighted as E2, with the §4 interval. Reported overall and
    by collection.
  - **HIF core (C2), reported separately:** family-equal and deal-equal (the site's weighting), each with a 95 %
    bootstrap interval.
  - final@2.2 against the control, and final@2.2 against final@2.1, on C1 and C2 the same way.
- **"Worth shipping":** the final setting is worth shipping only if its C1 point against the control is at least
  +1 % and the interval's lower end is above 0. C2 is reported beside it and does not enter the rule. Any ship is
  the user's call.
- **Selection effects:**
  - The best of many settings on the tuning set is inflated by chance. With K = 16 and SE 0.5 %, pure noise gives
    about +0.9 %.
  - So the tuning estimate is never reported as the gain; only the confirmation counts.
  - The report puts the final setting's tuning and confirmation estimates side by side.
- **Power** (per-deal SD about 0.29 for settings that change most games; SE about 0.53 % on C1): a true gain of
  +1.0 % ships with probability about 0.47, +1.5 % about 0.81, +2.0 % about 0.96.

## 7. Machines and operation

- **Mac:**
  - At most 10 worker threads, nice 10, under `caffeinate -i`. Waits use log lines or PIDs, never `pgrep`.
  - The rules-67 SDK, engine and pydeps under `<tmp>` are checked before each launch (a reboot clears them).
- **Workstation** (Tailscale <workstation>; LAN <LAN address> with the host-key alias):
  - At most 24 threads in total with any other session's jobs. `uptime` and the process list are checked before
    every launch.
  - Workers are pinned to `0,2,4,6,8,10,12,14,16-31`.
  - Memory: recycled every 10–20 games, glibc mmap threshold, `malloc_trim` after each game. Memory is watched.
- **Sharing:**
  - The two machines share each run's jobs: the workstation runs forward, the Mac in reverse.
  - Claims go through `env/peer_sync.sh`, as in uinet22. A job is (setting, deal).
  - The two cache files are merged between stages (`merge_cache.py`, which refuses on any difference).
- **No GPU.** No other service on the workstation is touched.
- **Logs:** `RUNS.md` logs every launch, stop, incident and deviation.

## 8. CPU and wall time a step, and the two classes

- **Timing sample T:**
  - **What runs:** the control and every setting on E2's rr < 13 (65 deals, 13 a collection), at **2 threads**
    with no cache.
  - **Where:** the Mac only, 4 games at a time (8 threads), settings interleaved by deal so load hits all alike.
  - **Recorded:** per non-forced decision, process CPU (both threads) and wall.
  - **Reported:**
    - CPU a step: the mean over decisions;
    - its ratio to the control on the same deals;
    - wall a step: the mean, p99 and the maximum.
- **Every tuning game** also records each decision's 1-thread process CPU (plus the stored CPU of cached calls),
  world-actions and logical native searches.
- **Class A:** CPU a step ≤ 1.2 × the control's (T's ratio), and worst step < 8 s.
- **Class B:** any CPU, worst step < 8 s.
- **Worst step:**
  - the larger of T's measured maximum wall at 2 threads, and a projection: the largest 1-thread decision CPU
    computed on the Mac (cache hits excluded) in any of the setting's tuning games, times T's median ratio of
    2-thread wall to CPU on decisions over 1 s;
  - the site's limit is 10 s a step.
- **Reference machine:** the Mac, where the hosted runs were played.

## 9. CPU projection (CPU-hours, one thread)

The basis is E2's frozen FanBudget: 25.1 CPU-h for 5,120 games (17.6 s a game). Each setting is scaled by its
expected relative cost.

| step | CPU-h |
|---|---|
| Step 0: control on rr < 256 (fills the cache) and parity | 7 |
| T: timing sample (65 deals × 29 settings, relative cost ≈ 31 in all) | 10 |
| S1: 28 settings × 1,280 deals (relative cost ≈ 31; the cache saves part of the allocation knobs) | 170–195 |
| S2: up to 10 settings × 1,280 deals | 60–90 |
| S3: up to 5 settings × 2,560 deals | 65–90 |
| factorial: up to 4 new cells × 5,120 deals | 60–120 |
| confirmation: 6,080 deals × 3 arms (final at 1.0–2.0 × CPU), the secondary arm, the frozen check | 100–180 |
| **total** | **about 470–690** |

- **The 800-hour rule:** projected again after every stage. If the remaining stages would take the study past
  800 CPU-h, it stops and asks the user.
- **Wall time:** 34 threads across both machines. Expect 14–20 hours if the workstation stays free.

## 10. Predictions (registered unchanged)

These are the coordinating session's, at low confidence:

1. The final setting's confirmed gain on UINet 2.1 is below +2 %.
2. 40,000 transitions is within ±1.5 % of the control; 2,500 loses less than 3 %.
3. Switching the prior off loses at least 5 %.
4. No per-collection setting beats the single global setting by more than 1 % on confirmation.

**Outside estimate** passed on by the user: +1 to +3 % from tuning alone, and +3 to +5 % with a better budget rule.

**How each is judged:**

| prediction | data | holds if | fails if | otherwise |
|---|---|---|---|---|
| 1 | final@2.1 on C1 | the point is below +2 % (stated as well: whether the interval excludes +2 %) | the point is at least +2 % | — |
| 2a | trans-40000 on the tuning set, at its last stage | the point is within ±1.5 % | the point is outside | — |
| 2b | trans-2500, the same way | the point is above −3 % | the point is at or below −3 % | — |
| 3 | prior-off, the same way | the point is at or below −5 % | the point is above −5 % | — |
| 4 | per collection on C1, per-collection arm against final@2.1 | every point ≤ +1 % | any point > +1 % | if no per-collection arm differs from the final, it holds trivially; this is said |

- For each verdict, the report also says whether the interval alone settles it.
- 2a, 2b and 3 are tuning-set estimates (unconfirmed). Their sample size is wherever the racing rule stopped them.

## 11. Reviews and done

- **Reviews:** this plan, and the results, get a read-only review each, with the answers written down.
  - Astra (`codex exec -m gpt-6.2-astra -c model_reasoning_effort=high -s read-only … < /dev/null`) if its quota is
    back.
  - Otherwise the reviewer the user picks.
- **Done means `REPORT.md` holds:**
  - the screen table;
  - the factorial;
  - the single confirmation result with its interval for UINet 2.1 and 2.2;
  - a verdict on each prediction;
  - the final setting as a config file with the frozen source hashes;
  - both reviews answered.
- **Commits:** as the work goes, to this local repo, which has no remote. Nothing is pushed or published.

---

## Amendment 1 (2026-12-03, 23:10 HKT; before any tuning game): answers to the plan review

Astra (gpt-6.2-astra, high) reviewed this plan on the redacted bundle (`reviews/plan-review-astra.md`). Each finding's
answer is in `reviews/plan-review-answers.md`. What changes in the design is below. Where this amendment and the text
above disagree, this amendment holds. No tuning game had been played when it was written: Step 0 (control only)
and two one-deal smoke tests are the only games so far.

### A1. A cache mismatch stops the study; every verdict loads complete rows (review P0-1)

- A cache mismatch raises `CacheMismatch`. The runner then stops the whole run (`FATAL`, exit 3), not just the game.
- Any other failed game makes the run exit 1, and the row is missing.
- Every race, table and verdict loads its rows through `fbtune/rows.py`:
  - the expected (setting, deal) set must be complete, or it refuses;
  - duplicates must agree in score and moves, or it refuses;
  - every row's deal metadata must equal the units file's;
  - a bad line anywhere but at a file's end refuses.

### A2. The factorial's composition rule and next-group rule (review P0-2)

- **The count.** The screen has **27 settings and the control**; §3 and §9 said 28.
- **Composition** (`settings.compose`):
  - a factorial cell is the union of its levels' changes, one level from each group;
  - a parameter set by two levels must get the same value from both, or the cell is invalid;
  - there is no precedence order, so no cell depends on the order of its levels;
  - the union must pass `check_params`.
- **`check_params` adds one rule.** A sequential screen rule whose first look comes at its cap is invalid, because
  it could never stop early (group-4 with low-seq-z2).
- **Every possible cell is checked now** (`reviews/factorial-validity.json`, `fbtune/factorial.py validate`):
  - of the 300 pairs across groups, **17 are invalid**, listed in that file;
  - every one of the 248 invalid triples contains an invalid pair;
  - the old conflict rule (joint vs worlds) is one of these cases.
- **Choice of levels** (`factorial.py choose`, replacing §5.6's first two bullets):
  - groups with an S3 level of point > 0 are ranked by their best level's unrounded log point;
  - walking that ranking, a group's levels are tried best first;
  - a level joins only if every cell it forms with the levels already chosen is valid;
  - a group with no such level is skipped and the next group is taken;
  - at most 3 levels.
- **Cells:** every subset of two or more chosen levels (at most 4 new cells, as before).

### A3. What the cache key rests on, a bug found, and the sequence test (review P0-3)

- **Runtime pins.**
  - **What is pinned** (`fbtune/runtime.py`, `env/runtime-pins.json`): the core's sources and data, the SDK and
    the UINet runtime package.
    - These are byte-identical on both machines, apart from three Mac-only files no part of FanBudget's path reads,
      named in `runtime.py`.
    - Each host's native kernel is pinned too.
  - **Enforcement:**
    - a cached run refuses to start if its host differs from the pins;
    - a cache file is stamped with the runtime it was filled under, and refuses to open under another;
    - merging refuses differing stamps;
    - a cached run must play one thread a game.
- **The prior table: a bug, found before any tuning game.**
  - **The cause:** the UINet runtime's search memoises prior tables in each process, keyed by segment, battle seed
    and drinks held. Every caller gets the same object.
  - **The effect:** the first `search.py` scaled that object in place. A worker that played prior-0.5 or prior-2
    would have changed every later search it ran, the control's included.
  - **The fix:** scaling now builds a private copy (`search.scaled_table`).
  - **The check:** `fbtune/prior_probe.py`, on 10 real decisions:
    - scale 0.5 and 2 give exact multiples of every card, end and drink weight;
    - scale 0 has no table;
    - the shared table is unchanged after scaled builds.
  - **Cost:** changing `search.py` changes the cache namespace. Step 0's cache files are kept but no longer used.
- **The card-feature cache.** The prior table reads a process-wide card-feature cache that a cached call skips
  filling.
  - **Why it can matter:** it changes nothing if every live card's feature equals its plain master row's feature for
    the same key.
  - **The audit:** `fbtune/feature_audit.py` checks that on every distinct live card met during phase D below.
  - **Bar:** no mismatch. A mismatch stops the study until it is understood.
- **The cache-sequence test** (`env/cachetest.sh`):
  - **Panel:** E2 rr < 4 (20 deals) × 8 settings: prior-2, prior-off, group-4, trans-2500, low-gate-2.0, rich-16,
    est-logpair, and the control.
  - **Phases:**
    - **A** (workstation): a fresh cache, so misses and hits mix in one history;
    - **D** (Mac): no cache, the feature audit on;
    - **B** (Mac): a copy of A's cache with `--cache-verify 1.0`, so every stored call is computed again in another
      history on the other machine and compared byte for byte;
    - **C** (Mac): the same cache, every call a hit.
  - **Bars:**
    - all 160 games agree across A, B, C and D in score, moves and every logical counter (allocation counts,
      world-actions, logical searches, credit left; per decision: kind, world-actions, neff);
    - every control game equals `fan21`;
    - no mismatch in B;
    - no audit mismatch.
  - **Consequences:**
    - S1 may start once A and D agree;
    - a failure in B or C stops S1, and its cache is discarded.

### A4. Threads and deadlines (review P1)

- **Parity holds for no-deadline games.** Every game of this study, tuning and confirmation, has no deadline.
  - Deadline behaviour is not tested here: under a deadline the last completed incumbent can change.
  - A hosted run is the user's call and would need its own check.
- **Thread counts.** The timing games (2 threads) are compared with the 1-thread games of the same setting and deal
  (`timing.py --one-thread`).
  - If moves differ, that is reported.
  - The deployable thread count must then be confirmed before any ship.

### A5. CPU classes from measured, uncached steps (review P1; replaces §8's projection)

- **CPU a step and its ratio** come from T alone: the Mac, 2 threads, no cache.
- **Worst step:** the maximum measured 2-thread wall over T and a tail panel. Reported with the number of steps over
  8 s and over 10 s. There is no projection; the old one is not used for any class.
- **The tail panel:**
  - **When:** fixed after S3 and the factorial.
  - **Deals:** the union over finalists of each one's 6 deals with the largest single-decision CPU in its tuning
    games (cached CPU included, for ranking only).
  - **Who plays it:** every finalist and the control, on the Mac at 2 threads with no cache, 4 games at a time.
  - **Finalists:** the S3 settings and the factorial cells.
- **Classes:**
  - **Class A:** T's CPU ratio ≤ 1.2 and worst step < 8 s.
  - **Class B:** worst step < 8 s.
  - **The control** belongs to both classes if its own worst step is under 8 s.

### A6. Racing keeps class A alive (review P1; amends §5.2, §5.4 and §5.7)

- **After S1:** of the 10 slots, up to 4 are reserved for settings with T's CPU ratio ≤ 1.2.
- **After S2:** of the 5 slots, up to 2 are reserved, among settings with point > 0.
- **Filling:** reserved slots take the highest points among those candidates first; the rest go to the highest
  remaining points.
- **Order:** the unrounded log point; ties go to the lower T CPU ratio, then the name.
- **The 1.645-SE cut** is a search heuristic, not a test.
- **Final setting (§5.7):**
  - the control is eligible in each class with gain exactly 0;
  - a class with no setting above 0 is won by the control;
  - an empty class B has no winner, and the class A winner stands;
  - the 1.0-point switch to the class B winner compares unrounded gains.
- **Known limit:** an interaction whose single levels never survive the race (say, a wider rich menu with cheaper
  worlds) is not tested.

### A7. Confirmation intervals (review P1; adds to §6)

- **C1:** beside the registered interval, a fixed-question interval, `stats.seed_interval`: deals are resampled within
  each question, and questions and families stay fixed. It is the interval for new seeds of these questions.
- **C2:** the deal-equal point also gets an interval that keeps the design, `stats.deal_equal_by_question`:
  questions are resampled, then deals within them.
- **Model contrasts:**
  - the three arms answer the stated contrasts: final@2.1 vs control, final@2.2 vs control, final@2.2 vs final@2.1;
  - a tuning gain *under* UINet 2.2, or an interaction of model and tuning, would need `control@2.2`, which is not
    played;
  - the report claims neither.

### A8. The sequential screen rule (review P1; low-seq-z2)

- **Aligned with the choice.** Its per-group difference is now in the estimator's own utility: raw group sums for
  "sum", log of the group mean for "logpair". The sign of z is then the sign of the choice's score difference.
- **The threshold.** |z| ≥ 2 is a heuristic threshold over repeated looks, not a 5 % test.
- **Counting.** An early stop is counted only if it saves a block. There is no look at the cap.

### A9. Prediction verdicts (review P1; replaces §10's judging table)

- **Data for 2a, 2b and 3:** the fixed S1 panel (rr < 256, 1,280 deals, the same for every setting), 95 % interval
  (20,000 replicates). Later stages are reported beside it.
- **Prediction 4:** simultaneous 99 % intervals (Bonferroni over the five collections), on C1, of each collection's
  per-collection arm against final@2.1.

| prediction | holds if | fails if | otherwise |
|---|---|---|---|
| 1 (final@2.1 on C1 < +2 %) | the interval's upper end < +2 % | the lower end ≥ +2 % | inconclusive (the point is reported) |
| 2a (trans-40000 within ±1.5 %) | the interval lies inside (−1.5 %, +1.5 %) | the interval lies wholly outside it | inconclusive |
| 2b (trans-2500 loses < 3 %) | the lower end > −3 % | the upper end ≤ −3 % | inconclusive |
| 3 (prior-off loses ≥ 5 %) | the upper end ≤ −5 % | the lower end > −5 % | inconclusive |
| 4 (no per-collection gain > 1 %) | every simultaneous upper bound ≤ +1 % | any lower bound > +1 % | inconclusive |

- **The per-collection setting (§5.8).**
  - **Candidates:** every setting with all 5,120 deals, including the global final and the control.
  - **When fixed:** before C1, in a committed file.
  - **If it is the global final:** that collection has no secondary arm, and its contrast is exactly 0.
  - **Shipping:** it never ships.
- **Not tested:** if there is no factorial or no confirmation, prediction 4 has no empirical test, and the report says
  so.
- **The point-only verdicts** of the original table are reported beside these.

### A10. Minor points (review P2)

- **est-logpair** is relabelled: log of the group mean (a pair-smoothed geometric criterion), not per-world log
  utility. With group-4 it becomes the log of the 4-world mean.
  - The early-stop margin and the reconciliation inside a search still use raw sums.
  - The manifest records every setting's estimator.
- **prior-off** removes the learned prior. The core's built-in bias takes its place. Scaling multiplies an additive
  policy bias (A3's probe shows the entries).
- **Unused credit.** Every game now records the credit left at its end (`bank_end`). The report gives realised
  world-actions and unused credit beside CPU, for ord-12 and income-40 especially.
- **Repeated world orders under group-4:** they can coincide only when two or fewer cards remain after the prefix.
  Even then the worlds differ in their deck's random state. The quartet is treated as one sampling group.
- **The rich-path shrinkage weight** (§3, pruned) is expected to matter little; that was not measured. "Cannot move a
  choice measurably" is withdrawn.
- **Confirmation units:** `fbtune/check_confirm_units.py` checks that:
  - every (question, seed) of C1 and C2 is unique, and none repeats E2 or uinet22's HIF core round;
  - C1's question roster equals the 121 questions of the evaluation families;
  - the files' sha256 values are as registered.

  It passes.

### A11. CPU projection, again (replaces §9's table)

| step | CPU-h |
|---|---|
| Step 0 (done) | about 22 |
| cache-sequence test and probes | about 3 |
| T | 10 |
| S1 (27 settings; up to about 20 more, since Step 0's cache is not reused) | 190–215 |
| S2 | 60–90 |
| S3 | 65–90 |
| factorial | 60–120 |
| tail panel | about 10 |
| confirmation | 100–180 |
| **total** | **about 520–740** |

- **The 800-hour rule** is unchanged: the projection is redone after every stage.

### A12. Addendum (2026-12-03, 23:17; still before any tuning game of a screened setting)

- **The cache-sequence test passed** (RUNS.md, 23:07–23:14). Two findings were followed up before S1:
  - **neff printing.** `dneff` differs by 0.0001 in 10 of 3,847 decisions between the two machines, from the ONNX
    runtimes' rounding. The cache key does not contain it, and no move, kind or count differs. The cross-machine
    parity bar is therefore score, moves and every logical counter except the printed neff.
  - **Live card features.** The feature audit found live cards whose features differ from their plain rows'. The
    table audit (`fbtune/table_audit.py`) then compared 4,290 real prior-table builds with history-free rebuilds:
    none differs in any entry. A3's feature bar is replaced by this table-level bar.
- **S1 runs setting-major** (`play.py --order setting`, `env/s1.sh`). The control is included as the first
  "setting":
  - its games fill the cache for the settings that share its calls;
  - they repeat Step 0 under the amended code. Bar: all 1,280 equal `fan21`; a mismatch stops the study.

  The race still compares every setting with E2's recorded `fan21`, as §4 says.

### A13. A third machine (2026-12-03, 23:36; S1 had run 19 minutes on the workstation, no verdict computed)

The user asked to use the home laptop as well. It joins under the same rules as the workstation, plus these:
- **Host:** Linux (Mint 22.2), 32 threads, 30 GB; home LAN only (`env/lap.sh`).
  - It runs the workstation's runtime in the same layout under its home (`env/sync_lap.sh --runtime`).
  - `runtime.py check` passes (portable id 85b51fa82b31fcc5); its native kernel is the workstation's file.
- **Parity:** the control on rr < 7 equals `fan21`. It also equals the workstation's S1 control games in every
  logical field, `dneff` included.
- **Workers and memory:** at most 18 workers on cpus 0-31, recycled every 10 games. Available memory is watched;
  under 5 GB it is reported.
- **Sharing:** `env/peer_sync3.sh` replaces `env/peer_sync.sh` from S1 on.
  - Each machine's peer file is the union of the other two machines' claims.
  - The laptop's rows are copied to the Mac before its "done" claims are announced. So a unit counts as played
    only once its row is on the Mac, even if the laptop drops off the LAN.
  - A machine's "started" claims expire after 45 minutes, so the other machines then play its units.
  - Each machine starts at a different point of the setting-major list:
    - the workstation goes forward from the control;
    - the laptop goes forward from trans-12000 (`--rotate`), the first setting whose calls the control does not
      share, then wraps;
    - the Mac goes in reverse.
- **Caches:** the laptop keeps its own cache (`lap-v2.sqlite`). Its runtime stamp equals the workstation's, and the
  three caches are merged between stages by `merge_cache.py`, which refuses on any difference.
- **What this does not change:** the CPU classes. They come from T and the tail panel on the Mac (A5), so the
  laptop's CPU and wall figures are recorded but never used for a class.

### A14. Colab CPU runtimes as block workers (2026-12-03, 23:45–23:55; S1 running, no verdict computed)

The user allowed Colab CPU runtimes to speed the run up, then as many as the account allows.
- **Runtimes:**
  - High-RAM CPU runtimes (8 vCPU, 50 GB, Ubuntu 24.04, `/usr/bin/python3.12`).
  - The account allowed three at once (fbt1–fbt3); a fourth was refused.
  - Each holds the workstation's runtime in the workstation's layout under `/root/ghl`, uploaded in 40 MB parts with
    a sha256 check (`env/colab.sh pack|up`).
- **Checks before any block:**
  - `runtime.py check` passes on each runtime (85b51fa82b31fcc5).
  - A parity sample of the control equals `fan21`: 35 deals on fbt1, and 10 deals (rr < 2) on every later runtime.
  - fbt1's 35 also equal the laptop's in every logical field, `dneff` included.
- **Blocks, not claims:** a runtime plays fixed blocks (settings × an rr range), started by `env/colab.sh block`:
  - 8 workers, its own cache.
  - Each block's jobs are reserved by "started" claims dated hours ahead (`fbtune/colab_claims.py`).
    `env/peer_sync4.sh` adds them to every machine's peer file, so the other machines skip the block.
  - The runtime itself gets a snapshot of every done claim when the block starts.
  - `env/colab.sh fetch` copies the rows to the Mac (`out/<stage>/colab/`) and turns them into done claims. The
    watcher runs it every 20 minutes, which also keeps the runtime from being reclaimed.
  - A block that lags or dies is released (`env/colab.sh release`), and its unplayed jobs go back to the others.
- **Order:** blocks are chosen from settings that share no calls with the control and that no other machine will
  reach for hours.
- **Duplicates:** a unit another machine was already playing may be played twice. Rows agree; `rows.py` refuses
  any disagreement.
- **Caches:** Colab caches are not merged (their blocks share no calls with anything else in the stage).
- **Speed** (CPU a game on the same 35 control deals, against the Mac at one thread): workstation 1.15, laptop 2.15,
  Colab 2.87. A runtime's 8 workers do about 2.8 Mac threads' work.
- **What this does not change:** CPU classes still come only from T and the tail panel on the Mac.

### A15. Done by 09:00, and every later stage a module (2026-12-04, 00:20–00:45; S1 running, no S1 result looked at)

The user capped the run at 09:00 the next morning, allowing some sections to be dropped, and asked that the rest stay resumable, the probing stages as modules. The full remaining plan would have ended about 12:00–16:00. These
changes fit it into 09:00, the results review and REPORT.md included. They are fixed before any S1 table exists.

**What is cut, and how a later run can pick it up**

| | the capped run (now) | dropped; later as a module |
|---|---|---|
| after S1 | "clearly behind" unchanged; **4** continue, up to **2** reserved for class A candidates, filled as A6 fills them (`race.py after-s1-capped`) | the full rule (10 and 4; `race.py after-s1`) is computed from the same table and written beside it. The capped 4 are always among the full 10: checked on 5,000 random tables |
| factorial | **one** new cell: A2's rule on S1's table, at most two levels (`factorial.py choose --max-levels 2`); none if fewer than two groups have a level with point > 0 | the third level and its cells, chosen from S3 as §5.6 and A2 say |
| S2 | the 4 on rr 256–511, and the cell on rr < 512: every finalist has 2,560 deals | `s2-rest`: the other 6 of the full 10 on rr 256–511 |
| after S2 | dropped: the finalists are the 4 and the cell | `race.py after-s2` (5 and 2) |
| S3 | dropped | `s3`: rr 512–1023 |
| final | final.py's rule (A6) on the finalists' 2,560 deals (`final.py --rr-max 512`). If no finalist has point > 0, the final is the control and nothing is confirmed | final.py on 5,120 deals |

**Confirmation** (deals and arms unchanged):
- C1 (5,120) and C2 (960); arms control, final, final@22; the frozen check; secondary arms per final.py.
- **Order:** one deal's arms are adjacent; C1 and C2 advance at the same pace; secondary arms come last
  (`stages.py make-confirm`).
- **Hard stop at 08:00.** If any games are unplayed then, `confirm.py --complete-prefix` cuts C1 and C2 at the
  largest rr below which every main-arm job has its row. It does the same separately for the frozen check and
  for each secondary arm. The report states the bounds.
- **A later run cannot reuse C1 and C2.** Once played, they are no longer untouched. A continuation whose final
  differs from this one is confirmed on new seeds of the same questions; if its final is the same, this
  confirmation stands.

**Stages as modules (how resuming works)**
- Every stage after S1 is a committed job list, `stages/<stage>.jobs.json`, written by `fbtune/stages.py`. Each
  list records its jobs, the sha256 of its units files and its own sha256.
- **Playing a list:**
  - any machine plays it with `env/stage.sh STAGE MACHINE WORKERS` (`play.py --jobs`), resumes from its rows, and
    shares it through claims (`env/peer_sync4.sh`);
  - a Colab runtime plays a slice: `env/colab.sh slice NAME STAGE A:B`;
  - `stages.py status STAGE ROWS` reports progress at any time.
- **A continuation** is a new list made from the same decision files, with `--exclude` naming the lists already
  played, so no game is played twice.
- Factorial cells are played by their composed names (`settings.params("a+b")`, canonical sorted names). This
  replaces the registry commit §5.6 foresaw.

**Timing for the finalists**
- The tail panel (A5) keeps its method. It runs on the Mac at the start of S2 for the 4, the cell and the control
  (`env/tail_mac.sh`); the Mac joins S2 after it.
- T never played the cell. So:
  - the panel uses the union of the cell's two levels' slowest deals;
  - the cell plays T's 65 deals at 2 threads in the panel session, and its CPU ratio is taken against T's
    control rows (CPU, not wall).

**Two fixes found while writing this, before any confirmation game**
- **The frozen check.** It plays §6's 64 deals as C1 rr < 13 (65 deals, 13 a collection). `confirm.py` had used
  64 as an rr bound, which is 320 deals.
- **Secondary arms.** `confirm.py` loaded a secondary arm as if it covered all of C1, which would have refused.
  It now loads only that arm's collection (`rows.load(..., collection=)`).

**The rest**
- **Predictions** are judged unchanged. 2a, 2b and 3 are judged at each setting's last stage (S1 for a setting that
  stops there).
- **The Astra results review** stays. It starts by 08:00 on whatever is complete.
- **CPU projection, in workstation-equivalent CPU-h:** about 230 by S1's end, S2 about 45, the panel about 3, the
  confirmation 110–160. Total about 390–440.

**Timeline**

| step | when (12-04) |
|---|---|
| S1 ends | about 02:45 |
| S2 | about 03:00–04:15 |
| final | about 04:30 |
| confirmation | about 04:30–07:30 |
| analysis, review, report | by 09:00 |

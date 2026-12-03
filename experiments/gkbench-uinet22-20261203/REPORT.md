# UINet 2.2: report (2026-12-03)

**2.2 passes all five bars fixed before training, so the plan's reading is "ship"** as FanBudget's proposer. The
swap is the user's call: nothing was replaced or published, and the ONNX is a local file.

| | 2.2 against 2.1 | bar | |
|---|---|---|---|
| E2: FanBudget(2.2) vs FanBudget(2.1), 5,120 paired deals | **+1.49 %** [+0.45, +2.51] | S1: point ≥ +1.0 %, lower bound > 0 | pass |
| E2 on HIF / the worst collection | +1.00 % / hajime −0.17 % | S2: HIF ≥ −1.0 %, none below −3.0 % | pass |
| FanBudget's CPU on the E2 games | × 1.002 | S3: ≤ × 1.05 | pass |
| E4: median latency, 2 threads | × 1.038 (11.5 vs 11.1 ms) | S4: ≤ × 1.10 | pass |
| E3: 2.2 alone (greedy) vs 2.1 alone | +6.09 % [+3.48, +9.07] | S5: lower bound > −3.0 % | pass |

- **Statistic:** the collection-equal, family-equal geometric mean of floored score ratios on the evaluation families.
  Interval: hierarchical paired bootstrap, 95 %.
- **Size:** the gain is small. It is the size the checked claims expected (0 to +2 % a game). E2 was sized to detect
  +2 % (84 % power), and the interval reaches down to +0.45 %.
- **By collection:**
  - personal is above zero on its own: +2.08 % [+0.54, +3.76].
  - nia only just: +2.17 %, lower bound +0.06 %.
  - HIF +1.00 % [−1.97, +4.02], idolroad +2.38 % [−0.28, +5.00] and hajime −0.17 % (four families) are not separated
    from zero.
  - These five looks are not corrected for multiplicity.
- **One round:** by the plan, nothing was retrained, recalibrated or re-chosen after E2 was read.

## 1. What was built

2.2 is UINet 2.1's three members (G3a, G3b, G2), each fine-tuned on fair R labels from FanBudget's own play. It
keeps 2.1's size and is exported the same way: a float16 three-member ensemble, with one temperature applied to its
output. The plan (`PLAN.md`) was reviewed by Astra (gpt-6.2-astra, high) and fixed before the label runs started (03:36).
The exception is E2's size: the power rule set it at 03:50, from a pilot on training families, before any label was
read. The design, seeds, bars and readings were not changed afterwards. `PLAN.md` §3's table still shows the earlier
512 E2 deals a collection; §6 sets 1,024. `RUNS.md` logs every operation.

**Labels** (`pipeline/gen_r.py`; PLAN.md §2–3):
- **States:** FanBudget(2.1) played fresh deals of training families.
- **Share labelled:** half its non-forced decisions, chosen by hash.
- **Label:** each legal move played in 16 worlds from the SDK's own sampler. Each world is finished greedily by
  2.1's member G3a. No label sees the true deck.

| split | units | decisions | hajime | personal | nia | idolroad | hif |
|---|---|---|---|---|---|---|---|
| train | 2,923 of 2,930 (7 refused) | 39,236 | 7,475 | 10,313 | 7,912 | 8,316 | 5,220 |
| val | 293 | 3,710 | 631 | 1,047 | 602 | 871 | 559 |
| eval-R | 310 | 3,993 | 703 | 1,056 | 823 | 741 | 670 |

- **Cost:** 234.4 CPU thread-hours for the rows kept, 18.0 s a labelled decision. The plan estimated 132 at 10.9 s;
  the stop rule was 500.
- **Machines:** the workstation (24 threads) and the Mac (8 to 11 workers) each took units from the same list, from
  opposite ends.
- **Same results on both:**
  - Labels: units replayed on the other machine gave the same results (two smoke units in full, three more by score,
    decision count and label hash).
  - E2: the 18 deals both machines played agree in every score and move. Their allocation records differ only in the
    floating-point sum of neff, by at most 6e-6.

**Training** (PLAN.md §4–5):
- **Target:** the gate (`--gate Z`). A member's target is 2.1's ensemble, except where the labels' best move leads
  the ensemble's choice by at least Z paired SEs over the 16 worlds; there the target is that move alone.
- **Gate share:** the gate replaced the target on 25.4 % of training decisions at Z = 1 and 12.8 % at Z = 2.
- **Settings:** six runs (Z ∈ {1, 2} × three members): lr 1e-4, wd 0.01, batch 256, 4 epochs (every epoch kept),
  value target q, seed 20261203 + i.
- **Choice on validation recall2:** a move with the best mean R value is among the top two. Statistic: the mean over
  each collection's decisions, then the mean of the five collections.
  - Two decisions with no positive best mean were left out (3,708 of 3,710 scored), as in E1. `train/choose.py`
    does this; the plan does not say so. Two decisions are too few to change the choice.

| candidate | epoch 1 | epoch 2 | epoch 3 | epoch 4 |
|---|---|---|---|---|
| 2.1 | 0.7663 | | | |
| Z = 1 | **0.7860** | 0.7847 | 0.7832 | 0.7819 |
| Z = 2 | 0.7824 | 0.7795 | 0.7824 | 0.7832 |

- **Chosen: Z = 1, epoch 1.** It is above 2.1 on every collection's validation recall2.
- **Temperature:** the fine-tuned ensemble is flatter than 2.1 (mean entropy 1.024 against 0.876). T = 0.686 brings
  it back to 2.1's entropy, so FanBudget's budget bands see about what they saw with 2.1.
- **Bands:** the share of screens below neff 1.25, between 1.25 and 2.5, and above 2.5 is 0.085 / 0.429 / 0.487
  for 2.1 and 0.097 / 0.411 / 0.492 for 2.2.
- **Export:** passed. On 500 validation screens: worst |Δp| 2.6e-4 (the bar is 2e-3), argmax 500/500, top two
  0.996, neff band 1.0.
- **File:** `uinet22-models/v22/uinet22.onnx`, sha256 935c7bae5593f9af…. It stays a local file. Nothing replaces
  the release file or any tool's copy.

## 2. Result: E2 and E3 (eval families, read once)

- **Design:** 1,024 fresh deals in each collection, each played four times on the same deal and seed: FanBudget
  with 2.1, FanBudget with 2.2, and each network alone (greedy).
- **Arm order:** counterbalanced by unit hash (2,604 deals with 2.2 first, 2,516 with 2.1 first).
- **Machines:** the workstation played 3,219 deals and the Mac 1,919. A deal's four games always ran on one machine.
- **Per deal:** x = log max(1, score 2.2) − log max(1, score 2.1). Deals are averaged within a family, families
  within a collection, then the five collections. The interval is the hierarchical paired bootstrap (20,000
  replicates, seed 20261203).

| collection | families | E2: FanBudget [95 %] | E3: greedy [95 %] |
|---|---|---|---|
| hajime | 4 | −0.17 % [−2.41, +1.61] | +4.83 % [+0.33, +10.10] |
| personal | 7 | +2.08 % [+0.54, +3.76] | +3.21 % [+0.77, +6.25] |
| nia | 10 | +2.17 % [+0.06, +4.45] | +4.93 % [+0.58, +9.80] |
| idolroad | 11 | +2.38 % [−0.28, +5.00] | +13.01 % [+2.83, +26.83] |
| hif | 49 | +1.00 % [−1.97, +4.02] | +4.74 % [+0.85, +8.63] |
| **all (collection-equal)** | 81 | **+1.49 % [+0.45, +2.51]** | **+6.09 % [+3.48, +9.07]** |

**Sensitivity:**
- **Deals resampled within fixed families:** E2 [+0.69, +2.29], E3 [+4.99, +7.21].
- **Leave one family out:** E2 stays between +1.39 % and +1.61 %, E3 between +5.13 % and +6.49 %.
- **Floor:** no score hit the log floor.

**How the swap acts inside FanBudget:**
- **Divergence:** the two FanBudget games differ in 74 % of deals; the median first difference is at the sixth move (index 5).
- **Allocations:** they barely move: mean neff 2.64 → 2.70, screens 9.7 % → 10.1 %. The temperature was set to
  hold 2.2's entropy at 2.1's on validation screens, but no E2 ran without it, so its effect is not measured.

| FanBudget allocations (all E2 games) | with 2.1 | with 2.2 |
|---|---|---|
| decisions searched | 140,881 | 140,744 |
| screen / ordinary / expanded | 9.7 % / 89.5 % / 0.7 % | 10.1 % / 89.2 % / 0.8 % |
| screens that stopped early | 89.0 % | 91.1 % |
| world-actions a decision | 30.95 | 30.89 |
| mean neff | 2.64 | 2.70 |
| CPU (all games) | 90,255 s | 90,401 s |

**Reading:**
- **E3 (2.2 alone) gains three to four times what E2 does:** +6.09 % against +1.49 %, with no interval on the
  ratio.
  - E3 leans on idolroad (+13.0 %). Without idolroad, E3 is +4.43 % and E2 +1.26 %.
  - FanBudget itself beats greedy play by +22.4 % with 2.1 and by +17.1 % with 2.2.
- **Where the gain comes from:** this fits FanBudget's search already choosing well among the moves it is shown, so a
  better proposer helps it mainly through which moves enter the menu. E1 is a proxy for that:
  - the R-best move is in 2.2's top two +1.2 points more often, and in its top three +1.3 points more often;
  - but E1 scores the move that is best under G3a's rollouts, which A1 finds is FanBudget's own best in about 57 % of
    cases.
- **Not tested:** this mechanism was not isolated (for example, 2.2's menu with 2.1's logits and neff).

## 3. Bars and verdict

The verdict is `eval/verdict.py`'s reading 1: all five bars pass, so ship (a recommendation; the swap is the user's).
Its record is `results/verdict.json`, with the stats in `results/e2-stats.json` and the latency in
`results/e4-latency.json`. The table at the top gives each bar.

What "ship" covers, and what it does not:
- **The estimand:** these 81 evaluation families under rules 67. Outside HIF they were used by earlier benchmark
  panels, though never by 2.2's training or FanBudget's design.
- **Not tested:** whether the gain holds on the hosted HIF core or on new families. A hosted run is public from the
  moment it is created, so it needs the user's confirmation.
- **Scope of the swap:** 2.2 is FanBudget's proposer and nothing else. The release file and every tool's copy of
  2.1 are unchanged.


## 4. Diagnostics (no bar)

**E1: recall of the R-best move on eval-R states** (3,993 decisions of FanBudget(2.1) on evaluation families).
- **Statistic:** the mean per family, then per collection over its families, then the mean of the five
  collections.
  - This is family-equal within a collection; the choice step's validation recall2 is decision-equal.
  - So E1's levels (0.805, 0.818) and the validation levels (0.766, 0.786) are not directly comparable.
- **Interval:** family-cluster bootstrap of the difference, 20,000 replicates.

| metric | 2.1 | 2.2 | 2.2 − 2.1 [95 %] |
|---|---|---|---|
| recall2 | 0.8052 | 0.8176 | +0.0124 [+0.0018, +0.0235] |
| recall3 | 0.9156 | 0.9283 | +0.0128 [+0.0049, +0.0215] |
| top1 | 0.5720 | 0.5937 | +0.0217 [+0.0064, +0.0372] |
| regret2 (lower is better) | 0.0140 | 0.0127 | −0.0013 [−0.0027, −0.0001] |
| recall2, 3+ legal moves (3,853) | 0.7988 | 0.8118 | +0.0130 [+0.0020, +0.0245] |

2.2 ranks the R-best move higher on held-out families, so its training transferred. E1 measures agreement with the
labels' own teacher (G3a's rollouts), not FanBudget's play; E2 measures the play.

**A1: does the R-best move agree with FanBudget's own continuation?**
- **Setup:** 96 validation decisions. Each legal move was played in 8 new worlds, and the frozen FanBudget finished
  each game with the bank it held at that point.
- **Agreement:** in 57 % of decisions an R-best move is also best under FanBudget's continuation (collection-equal;
  hajime 78 %, hif 67 %, personal 56 %, idolroad 48 %, nia 37 %).
- **Regret:** playing R's best costs 5.0 % against FanBudget's own best.
- **The F-best move in the top two:** 2.1 0.719, 2.2 0.737 on 96 decisions. That is about two decisions, and personal
  moves the other way (0.815 → 0.741).
- **Noise:** F-best is the argmax of 8-world means and R-best of 16-world means. Two noisy argmaxes disagree even when
  the true best move is the same.
  - So 57 % is a lower bound on the true agreement, and the 5.0 % regret is biased upward.
  - The collection figures rest on 9 to 27 decisions each.
- **Reading:** R labels teach "what is best if G3a plays the rest". On these estimates that move is also FanBudget's
  best in at least about 57 % of decisions.

**A2: do the gate's switches hold on new worlds?** 256 training decisions where the gate at Z = 1 replaced 2.1's
choice g by the labels' best r. Both moves were replayed in 16 new worlds with the same continuation.

| | hajime | personal | nia | idolroad | hif | collection-equal |
|---|---|---|---|---|---|---|
| r still ahead of g | 0.760 | 0.654 | 0.746 | 0.823 | 0.727 | **0.742** |
| ahead by ≥ 1 paired SE | 0.520 | 0.462 | 0.627 | 0.645 | 0.424 | 0.536 |
| mean log difference | 0.066 | 0.010 | 0.061 | 0.158 | 0.033 | 0.066 |
| median gate z | 2.04 | 1.85 | 2.21 | 2.80 | 1.92 | 2.10 (all) |

- **Reading:** about three switches in four still lead on 16 new worlds. The rest did not, though that test is
  itself noisy and misses small true leads. The gate's z overstates its confidence: a switch at a median z of 2.1
  clears one SE on fresh worlds only 54 % of the time.
- **By legal-move count** (share still ahead): 2 moves 0.67 (n = 3), 3 moves 0.86 (n = 28), 4 or more 0.73
  (n = 225).
- **Zero-SE switches:** 23 of 256 switches (9.0 %; 8.5 % collection-equal) had all 16 world differences equal. For
  those the trainer's floor (SE ≥ 1e-9) sets z near 1e9 × the mean.

**Learning curve** (§9): the same six runs on half the training units (1,486 units, 19,572 decisions).

| validation recall2 | z1-e1 (the chosen setting) | best of the 8 candidates | range of the 8 |
|---|---|---|---|
| half the units | 0.7796 | 0.7833 (z1-e2) | 0.7796–0.7833 |
| all units | 0.7860 | 0.7860 (z1-e1) | 0.7795–0.7860 |
| 2.1 | 0.7663 | | |

- **Gains:** like for like (z1-e1), half the labels gain +1.33 points over 2.1 and all of them +1.97. The best of the
  8 half-data candidates is +1.70.
- **Reading:** this is one seed, and the 0.3–0.6-point differences are about the size of validation noise on 3,708
  decisions. It does not show whether more labels of this kind would help.

## 5. Deviations from the plan

| Plan | Done | Why / effect |
|---|---|---|
| Training on the Mac's MPS (anaconda torch 2.6) | On the workstation's RTX 5090 (CUDA, torch 2.14.1 from an existing venv, used read-only), six runs at once, 47–54 s an epoch | The user: "go as fast as you can", and chose to stop the TTS for training. The arguments and seeds are the plan's; the numbers are not bit-identical to what MPS would give |
| GPU: none, the TTS keeps it | TTS stopped 12:17:04 (`control.py stop tts`), GPU free from 12:26:25 | The user's OK ("Stop the TTS for training"). The user restarts it |
| Labels: 132 thread-hours at 10.9 s a decision | 234.4 at 18.0 s | Long idolroad and hif units, and the workstation's memory growth (watchdog restarts, `--recycle 1`). Under the 500 stop rule |
| Audits at 12 workers each | 6 each, beside training and E2 | CPU kept for the training chain and E2 |
| E2 split between both machines | The workstation's 24 threads and all 14 Mac cores (10 performance + 4 efficiency) | The user: "also use efficiency cores". A deal's four games always run on one machine |
| Audit summary: mean gate z | Median z and the zero-SE share | A mean over floor-inflated z (≈1e12) is meaningless; the summary only, same rows |
| Train units: all | 7 of 2,930 refused by the engine (all idolroad, 3 families) | An effect the native kernel does not support; no label exists for them under these rules (table below) |
| E4 "on a quiet Mac", load logged before and after | Run at ~14:14, after both E2 runs had ended; nothing of this job was running | The chain's log came out empty (0 bytes), so the load-average lines are lost; the other outputs are complete |
| E2 claims shared every 90 s | Same; 18 of 5,120 deals were played on both machines | The workstation's row kept, as planned; both arms of a deal always ran on one machine; the 18 agree in every score and move |
| Learning curve: the chosen setting retrained on half the units | All six runs (both Z, every epoch) | They trained at once on the GPU; the report quotes z1-e1, the chosen setting, and shows the rest |
| Mac label run: 8 workers | 8, then 11 from 06:00; stopped 08:45 (the user left), its rows handed to the workstation, restarted 09:56 under the current code | No row changed (RUNS.md) |
| A1 on its own CPUs | Six of A1's CPUs also ran E2 workers until A1 ended (12:58) | Both arms of a deal run back to back in one process, so contention touches both; S3's margin is wide (1.002 against 1.05) |
| The E2 merge | `pipeline/merge_e2.py` written at 12:31, after E2 started | Before any score was read; it prints counts only |
| E2 deals played once, in E2 | One E2 unit was also played at 07:10 in a dry run, with a stand-in ONNX | Its row is outside E2's files, which were created fresh at 12:27 (the runs refuse a file without a manifest); its scores were not read |



## 6. Incidents (details in RUNS.md)

- **04:43, the Mac's label run hung.** A worker raised the kernel's refusal, an exception class the pool's main process
  could not unpickle, and the pool's result thread died. It stopped making progress, but no row was lost. Fixed: a
  unit that raises is logged and skipped (`OUT.failed`).
- **04:45–06:54, workstation memory.** Workers grew to ~4 GB each (the Mac's stay near 1.2 GB).
  - The watchdog's restarts replayed the long, memory-heavy units all at once and started a livelock: in-flight units
    were started 4–6 times.
  - Fixes: a memory throttle (SIGSTOP / SIGCONT, nothing killed), the watchdog floor at 3,000 MiB as a last resort,
    `--recycle 1`, and a fixed glibc mmap threshold. tcmalloc made it worse and was dropped.
  - No row was changed. Units replayed across machines and allocators gave the same scores, decision counts and label hashes.
- **Watchdog mishaps.**
  - 05:33: a second watchdog overwrote a progress log; rows were unaffected.
  - 05:46: a `ps | grep` kill took the ssh shell with the watchdog, and the run went unsupervised for two minutes.
  - 06:14: a stale watchdog was found and stopped before it could start a second run.
- **07:54:** the error watch missed a refused unit (`AS-283S67SS:10`); the 12:16 split lists it.
- **12:27, `env/e2_start.sh`.** It read build.py's stdout as the export record, which was empty. The export had
  passed; the remaining steps were run by hand with the same commands, and the script now reads build.py's own record.
- **12:30, E1's first start** wrote to a relative path after the engine changed directory. It failed before printing
  anything and was rerun with absolute paths.

**Dropped units** (the engine refuses a step; no label exists under these rules):

| unit | split | where it fails |
|---|---|---|
| `AS-CSV8PC9J:17`, `:3`, `:10` | train (idolroad) | a card enchant that fires on the switch to the full-power stance (unsupported) |
| `AS-FQ4W53WN:14` | train (idolroad) | the same effect |
| `AS-DKZPWSS9:5`, `:14` | train (idolroad) | the same effect |
| `AS-283S67SS:10` | train (idolroad) | another unsupported step |

## 7. Not covered

- **Fresh families outside HIF.** Outside HIF every evaluation family had been used by earlier benchmark panels
  (none of them trained a network or tuned FanBudget). They are unseen by 2.2's training and FanBudget's design,
  but not new to the benchmark.
- **No hosted evaluation.** Nothing was created or submitted on gakumas.wiki; the HIF core was not used.
- **Pinned pile positions:** worlds shuffle pinned cards like the rest (3.6 % of states in the fair judge's sample).
- **FanBudget as the teacher at scale.** A1 shows R-best and FanBudget-best agree in at least about 57 % of 96 decisions; labels from
  FanBudget's own continuation were not made.
- **A second round.** By the plan, nothing was retrained, recalibrated or re-chosen after E2 was read.
- **Lessons and non-exam phases:** GKBench questions are exams only.
- **2.1's own exposure to these families:** 2.1 was trained on loadouts of its own pools, and whether any match
  these families is not known (PLAN.md §10).
- **E4's precision:** one run of 500 screens with no interval. The margin is wide (1.038 against 1.10), but the load
  during the run was not recorded.
- **The same play on other hardware or kernels:** E2 ran with the rules-67 engine on the workstation and the Mac, and
  E4 on the Mac only.
- **The side routes the note raised were reported, not run:** a larger draw10000 confirmation, and refitting the
  engine's prior.

## 8. Files

- `PLAN.md` (the fixed plan and its review), `CLAIMS.md` (the note's claims checked), `RECORD.md` (the Antigravity
  session's record), `RUNS.md` (operations).
- `results/`: `choose.json`, `build.json`, `choose-half.json`, `e1.json`, `audit-summary.json`, `e2-merge.json`,
  `e2-stats.json`, `e2-allocations.json`, `e4-latency.json`, `verdict.json`.
- **Traceability of the read:**
  - `eval/stats.py`, `eval/verdict.py` and `train/choose.py` are as of commit ab513fc (03:27, before the label runs)
    and were unchanged at the 14:14 read (sha256 e6629fae… and fd4fd6a1…).
  - The read's input is the merged E2 file, sha256 228f0aa3….
  - `pipeline/e2_tables.py` makes `results/e2-allocations.json` and the per-deal CSV given to the reviewer
    (sha256 c37049c3…).
- Not in git: the labels (`out/labels-final/`, sha256 in `RUNS.md`), the checkpoints and the ONNX
  (`uinet22-models/`), the E2 rows (`out/e2-final/`).

## 9. Review of these results

- **Reviewer:** Astra could not run (Codex quota out until Dec 9, 13:10). Asked, the user chose a Fable 5.2 review at
  high effort. It read the same redacted bundle: the report, plan, log, results, code and the per-deal E2 file.
- **Verdict:** it stands; no P0.
- **What it reproduced:**
  - every E2/E3 point, interval, deals-only interval and leave-one-family-out value, to the last digit;
  - S3, the arm-order assignment and the verdict, plus nine edge cases of the precedence.
- **Protocol:** clean.
  - E4 ran before the stats were read; the stats and the verdict ran once.
  - Nothing was chosen, tuned or re-read after E2.
  - The only post-hoc change is the audit summary's median z, which is disclosed.
- **What changed in this version on its findings:**
  - P1: the read's traceability (commit, code and input hashes, the table script);
  - P1: E1 called a proxy, not "exactly" the menu effect;
  - P1: the E2/E3 ratio worded "three to four times", with idolroad's weight;
  - P1: A1's noise caveat;
  - P2: the train-unit count (2,930), the zero-SE count (23), the two validation decisions left out, the first
    difference's index, the like-for-like learning-curve gain, the wording on nia, the temperature, A2 and the
    learning curve, the "fixed before" timing, the duplicate check, the deviations and the not-covered items.
- **Not changed:** the rounding of a few half-way values (all within 0.005).

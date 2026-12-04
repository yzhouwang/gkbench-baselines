# Tuning FanBudget's constants: report (2026-12-04)

> Skeleton written at 00:55, before any S1 table was computed. Every table is printed from a decision file by
> `fbtune/report_tables.py` (copies in `results/report/`); the prose around them was written after the numbers
> existed. §4's tables and predictions 1 and 4 were filled from `results/confirm/confirm.json` after the 08:00 hard stop.

**Plan:** [PLAN.md](PLAN.md), with amendments 1 and A12–A15. **Log:** [RUNS.md](RUNS.md).
This was a capped run (A15): done by 09:00, and every later stage is a module a continuation can resume.
Nothing was posted to gakumas.wiki and nothing was run hosted; a hosted run of the tuned setting needs the user's own
confirmation. No training, no change to UINet.

## Result in one paragraph

FanBudget's hand-set constants were tuned with paired local games on E2's practice deals. One setting,
**low-seq-z2+ord-32**, was chosen on 2,560 deals and confirmed once on untouched deals. It plays the sequential
low-budget rule (z 2) and doubles the ordinary and rich world counts and the bank income. On C1 (new seeds of the tuning questions), cut at the 08:00
hard stop to the complete prefix of 837 deals in each of the five collections (4,185 of 5,120), it gains **+2.50 %
[+1.01, +4.09]** over the control (E2 weighting, hierarchical paired bootstrap; seed interval with the questions fixed
[+1.52, +3.49]). That meets the registered "worth shipping" bar: point ≥ +1 % and lower end > 0. On C2 (the HIF core,
774 of 960 deals: 54 questions with 7 deals, 66 with 6) it gains +3.34 % deal-equal [+0.98, +5.81] ([+0.31, +6.45] with the questions resampled); the
family-equal interval, [−0.09, +7.07], includes zero. The tuned constants with UINet 2.2 as proposer gain +3.78 %
[+2.04, +5.64] on C1 against the control with UINet 2.1, and +1.25 % [+0.20, +2.36] against the tuned constants
with UINet 2.1; there was no control arm with UINet 2.2, so the tuning gain under 2.2 is not measured. The setting costs about 1.74 × the control's CPU a
decision, with a worst step of 6.5 s (class B, not class A). On the tuning deals most of the gain is ord-32's (§3); the
confirmation tested the combined setting only. No constant moved alone showed a gain in the screen. Predictions: 1 (gain < +2 %) inconclusive, though the point would
fail it; 2a and 2b inconclusive; 3 fails; 4 inconclusive, because its secondary arm was not reached by the hard stop.
A hosted run of the setting needs the user's own confirmation.

## 1. What was run

| stage | deals | settings | games | machines | wall (HKT) |
|---|---|---|---|---|---|
| Step 0 | E2, all 1,280 rr < 256 | control | 1,280 (+ parity repeats) | Mac, workstation | 12-03 22:35–22:50 |
| T (timing) | E2 rr < 13 (65) | 28 | 1,820 | Mac, 2 threads a game, no cache | 23:18–00:44 |
| S1 | E2 rr < 256 (1,280) | control + 27 | 35,840 jobs (44,298 rows: 8,431 jobs played more than once, all agreeing) | workstation, laptop, Mac, 3 Colab runtimes | 23:17–03:57 |
| S2 | E2 rr 256–511; the cell on rr < 512 | low-seq-z2, ord-32, rich-gate-2.0, income-40; the cell low-seq-z2+ord-32 | 7,680 jobs (7,759 rows) | workstation, laptop, Mac, 3 Colab | 03:59–05:07 |
| tail panel | 16 E2 deals; the cell also on T's 65 | control and the 5 finalists | 96 + 65 | Mac, 2 threads | 04:00–04:24 |
| confirmation | C1 4,185 of 5,120, C2 774 of 960 (complete prefix) | control, final, final@22 (UINet 2.2), frozen (C1 rr < 13), income-40 on u-yzhouwang-723768 | 15,150 of 19,329 jobs (17,676 rows) | workstation, laptop, Mac, 3 Colab | 05:10–08:00 (hard stop) |

From 12-03 22:41 every game ran from a frozen code snapshot (`out/snap/<hash>`, recorded in each rows file's
manifest; the first 59 Mac rows of Step 0 predate it), one thread a game except T and the panel. Parity:
- the control equals E2's recorded `fan21` in score and every move on all 1,280 Step 0 deals, on each machine's
  parity sample, and on all 1,280 S1 control games (the bar for the control);
- separately, each of the 8,431 S1 jobs that two machines played (any setting) agrees between them in score and
  every move;
- threads: on T's deals every setting plays the same moves at 2 threads as at 1 (0 of 65 games differ, 81 for the
  finalists; `results/timing-v2/timing-v2.json`, `moves_vs_one_thread`).

**CPU used:** 399.8 (the confirmation 140.1: workstation 65.5, Mac 30.0, laptop 25.5, Colab 19.1; every row counted, duplicates included) workstation-equivalent CPU-h. Before the confirmation: 259.7 (Step 0 7.2, T and the
panel 11.7, S1 189.8, S2 50.9), against A15's projection of about 280; the confirmation was projected at 157. The
800 CPU-h stop was never near. (Other hosts' CPU is scaled by the per-game CPU measured on the same deals: Mac 1,
workstation 1.15, laptop 2.15, Colab 2.87.)

## 2. The screen (S1, E2 rr < 256, 1,280 deals a setting)

Gain is the E2-weighted mean log score ratio to the control (E2's recorded `fan21`), shown as a percentage, with a
hierarchical paired bootstrap 95 % interval (4,000 replicates, the racing table's count). "T CPU ×" and "worst step"
come from the timing sample T (2 threads a game, no cache) and the tail panel; class A is CPU ≤ 1.2 × and worst step
< 8 s, class B worst step < 8 s. The CPU ratio shown is §8's: mean CPU a decision over the control's on the same
deals. The decisions were made with a ratio of totals (a fault the results review found); re-run with the corrected
ratio, every class, continuer, winner and the final are unchanged (`results/timing-v2/`). "Moves differ" is the share of games whose moves differ from the control's. "Clearly behind" is point +
1.645 SE < 0 (a search heuristic, not a test). Worst steps are maxima; the tails behind them (T and the
panel, `results/timing-v2/timing-v2.json`): the final has a mean step of 0.92 s, p99 4.83 s, maximum 6.48 s and no
step over 8 s or 10 s in 2,363 decisions (the control 0.52 s, 2.38 s, 3.85 s; ord-32 1.03 s, 5.05 s, 6.82 s;
income-40 0.62 s, 3.84 s, 7.69 s, none over 8 s). Only trans-20000 (3 steps over 8 s, 2 over 10 s, of 1,748) and
trans-40000 (8 and 4, of 1,718) have steps over either bound.

| setting | group | gain % [95 % CI] | T CPU × | worst step s | class | moves differ | after S1 |
|---|---|---|---|---|---|---|---|
| low-seq-z2 | low | +0.14 [-0.27, +0.62] | 1.00 | 3.9 | A | 0.03 | **continues** |
| ord-32 | worlds | +0.06 [-2.20, +2.26] | 1.99 | 6.8 | B | 0.87 | **continues** |
| rich-gate-2.0 | rich | +0.03 [-0.15, +0.26] | 0.99 | 3.3 | A | 0.03 | **continues** |
| income-40 | worlds | +0.00 [-1.72, +1.70] | 1.19 | 7.7 | A | 0.68 | **continues** |
| low-margin-0.01 | low | -0.04 [-0.17, +0.01] | 1.00 | 3.7 | A | 0.00 | in the full 10 |
| low-margin-0.05 | low | -0.05 [-0.13, +0.01] | 1.00 | 3.4 | A | 0.02 | in the full 10 |
| rich-16 | rich | -0.10 [-0.69, +0.47] | 1.00 | 3.3 | A | 0.18 | in the full 10 |
| joint-x2 | search | -0.18 [-2.31, +1.88] | 1.32 | 4.5 | B | 0.91 | in the full 10 |
| low-gate-1.5 | low | -0.25 [-0.95, +0.42] | 1.00 | 3.8 | A | 0.13 | in the full 10 |
| prior-off | prior | -0.61 [-3.09, +1.78] | 1.20 | 4.8 | B | 0.92 | in the full 10 |
| trans-40000 | search | -0.87 [-3.04, +1.30] | 2.43 | 18.2 | – | 0.85 |  |
| trans-12000 | search | -0.88 [-2.87, +1.11] | 1.11 | 5.1 | A | 0.65 |  |
| est-logpair | estimator | -0.93 [-2.32, +0.42] | 1.00 | 3.5 | A | 0.23 |  |
| ord-20 | worlds | -0.98 [-2.79, +0.85] | 1.23 | 4.8 | B | 0.76 |  |
| prior-0.5 | prior | -1.38 [-4.05, +1.15] | 1.08 | 3.0 | A | 0.90 |  |
| group-4 | prefix | -1.42 [-3.89, +0.98] | 1.10 | 4.0 | A | 0.94 |  |
| low-gate-2.0 | low | -1.56 [-3.28, +0.12] | 1.00 | 4.0 | A | 0.48 | behind |
| prefix-2 | prefix | -1.99 [-4.15, +0.14] | 0.88 | 2.8 | A | 0.87 | behind |
| prefix-0 | prefix | -2.20 [-4.37, -0.15] | 0.86 | 4.3 | A | 0.89 | behind |
| trans-20000 | search | -2.38 [-4.53, -0.28] | 1.53 | 14.0 | – | 0.80 | behind |
| ord-12 | worlds | -2.60 [-4.78, -0.33] | 0.97 | 5.6 | A | 0.89 | behind |
| prefix-8 | prefix | -2.72 [-5.14, -0.42] | 1.05 | 3.5 | A | 0.81 | behind |
| trans-5000 | search | -2.98 [-5.34, -0.67] | 0.67 | 1.8 | A | 0.84 | behind |
| trans-2500 | search | -4.83 [-7.43, -2.33] | 0.51 | 2.0 | A | 0.89 | behind |
| prior-2 | prior | -4.87 [-7.63, -2.25] | 0.86 | 3.0 | A | 0.91 | behind |
| ord-8 | worlds | -4.89 [-7.25, -2.59] | 0.53 | 2.6 | A | 0.89 | behind |
| joint-half | search | -5.17 [-7.72, -2.75] | 0.79 | 3.9 | A | 0.90 | behind |

Clearly behind: joint-half, low-gate-2.0, ord-12, ord-8, prefix-0, prefix-2, prefix-8, prior-2, trans-20000, trans-2500, trans-5000. Class A candidates (T CPU ≤ 1.2) among the rest: low-seq-z2, rich-gate-2.0, income-40, low-margin-0.01, low-margin-0.05, rich-16, low-gate-1.5, trans-12000, est-logpair, prior-0.5, group-4.
Capped rule (A15): low-seq-z2, ord-32, rich-gate-2.0, income-40. Full rule (A6, for a continuation): low-seq-z2, ord-32, rich-gate-2.0, income-40, low-margin-0.01, low-margin-0.05, rich-16, joint-x2, low-gate-1.5, prior-off.
Factorial (A15, two levels): groups ranked low, worlds, rich; levels low-seq-z2, ord-32; new cell low-seq-z2+ord-32.

**Reading.** On 1,280 deals no setting demonstrated a gain over the hand-set constants: the best point is +0.14 %
(low-seq-z2), and all 16 settings not clearly behind have intervals that contain 0. The 11 clearly behind include every cut of the search
budget (trans-2500 −4.83 %, trans-5000 −2.98 %, ord-8 −4.89 %, ord-12 −2.60 %, joint-half −5.17 %), the stronger
prior (prior-2 −4.87 %) and every prefix change. More budget did not gain on this sample either (trans-20000
−2.38 %, trans-40000 −0.87 %), and its worst steps (14.0 s, 18.2 s) put it outside both classes. Several settings
barely act: low-seq-z2, rich-gate-2.0 and the two low-margin settings change the moves of at most 3 % of games.

**Allocation (A10).** Realised world-actions a game and the credit left unused at the game's end, on S1's rows
(`results/s1/allocation-s1.json`). ord-12 spends 0.96 × the control's world-actions and leaves 58.8 credit on average
(97 % of games end with some), against the control's 851 and 29.1 (82 %); income-40 spends 1.22 × and leaves 67.2
(97 %). Both leave budget unspent at the end.

| setting | world-actions a game (× control) | credit left at the end (mean; share of games) |
|---|---|---|
| ord-8 | 424 (0.50) | 14.1; 83 % |
| joint-half | 425 (0.50) | 13.8; 81 % |
| ord-12 | 820 (0.96) | 58.8; 97 % |
| low-gate-2.0 | 837 (0.98) | 43.2; 87 % |
| prior-2 | 845 (0.99) | 29.7; 84 % |
| low-gate-1.5 | 845 (0.99) | 34.9; 86 % |
| trans-2500 | 849 (1.00) | 28.2; 81 % |
| trans-5000 | 849 (1.00) | 29.4; 83 % |
| prefix-2 | 849 (1.00) | 28.0; 82 % |
| low-margin-0.01 | 850 (1.00) | 29.3; 82 % |
| low-seq-z2 | 851 (1.00) | 29.2; 83 % |
| prefix-0 | 851 (1.00) | 29.2; 83 % |
| group-4 | 851 (1.00) | 28.5; 82 % |
| control | 851 (1.00) | 29.1; 82 % |
| est-logpair | 851 (1.00) | 29.1; 82 % |
| prefix-8 | 852 (1.00) | 28.4; 81 % |
| low-margin-0.05 | 852 (1.00) | 27.7; 81 % |
| trans-12000 | 852 (1.00) | 28.1; 82 % |
| rich-gate-2.0 | 853 (1.00) | 26.7; 82 % |
| trans-40000 | 854 (1.00) | 28.5; 81 % |
| prior-0.5 | 854 (1.00) | 28.2; 82 % |
| trans-20000 | 854 (1.00) | 27.8; 82 % |
| prior-off | 856 (1.01) | 28.3; 82 % |
| rich-16 | 857 (1.01) | 22.1; 68 % |
| income-40 | 1034 (1.22) | 67.2; 97 % |
| ord-20 | 1064 (1.25) | 37.1; 84 % |
| joint-x2 | 1704 (2.00) | 57.5; 83 % |
| ord-32 | 1704 (2.00) | 56.8; 80 % |

## 3. S2 and the final (E2 rr < 512, 2,560 deals a finalist)

Intervals as in the decision file (`final.py`, 4,000 replicates); `results/final/split-half.json` gives the same
contrasts at the registered 20,000. CPU ratios corrected as in §2.

Tuning deals: E2 rr < 512.

| setting | gain % [95 % CI] | T CPU × | worst step s | class A | class B |
|---|---|---|---|---|---|
| low-seq-z2+ord-32 | +1.87 [+0.17, +3.53] | 1.74 | 6.5 | False | True |
| ord-32 | +1.62 [-0.04, +3.25] | 1.99 | 6.8 | False | True |
| income-40 | +0.63 [-0.62, +1.94] | 1.19 | 7.7 | True | True |
| rich-gate-2.0 | +0.01 [-0.14, +0.16] | 0.99 | 3.3 | True | True |
| control | +0.00 | 1.00 | 3.8 | True | True |
| low-seq-z2 | -0.03 [-0.29, +0.24] | 1.00 | 3.9 | True | True |

Class A winner: income-40; class B winner: low-seq-z2+ord-32; **final: low-seq-z2+ord-32** (switched to class B).

| collection | best on its tuning deals | gain % | secondary arm |
|---|---|---|---|
| hajime | low-seq-z2+ord-32 | +1.45 | no |
| hif | low-seq-z2+ord-32 | +2.54 | no |
| idolroad | low-seq-z2+ord-32 | +3.38 | no |
| nia | low-seq-z2+ord-32 | +2.22 | no |
| u-yzhouwang-723768 | income-40 | +0.97 | yes |

**The rule (A6, A15).** The class A winner is income-40 (+0.63 %, ×1.19, worst step 7.7 s: inside class A, but
close to both bounds). The class B winner is the cell low-seq-z2+ord-32 (+1.87 %, ×1.74, 6.5 s). The cell leads by
1.23 points, at least the 1.0 the rule asks, so **the final is the class B cell**. Its interval excludes zero on the
tuning deals; the confirmation below is the test.

**Selection.** The cell's lead comes from the S2 half (`results/final/split-half.json`, 20,000 replicates). On
rr < 256 it gains +0.06 % [−2.20, +2.26]; on rr 256–511, +3.73 % [+1.37, +6.18]. ord-32 alone shows the same split
(+0.06 %, +3.23 % [+0.81, +5.78]), and income-40 a smaller one (+0.00 %, +1.30 %). The halves are different deals of
the same questions (the next 256 of each collection in E2's order). This report does not settle whether they differ
by chance or by deal composition. Either way the final is the best of five settings on these deals, and its +1.87 %
carries that selection (winner's curse).

**Where the cell's gain comes from.** Paired on the same 2,560 deals, the cell against ord-32 alone gains +0.24 %
[−0.12, +0.71]: 2,345 of the 2,560 games score the same, so adding low-seq-z2 changes little. Against low-seq-z2
alone it gains +1.89 % [+0.25, +3.59]. On these deals, ord-32 accounts for most of the cell's gain; the confirmation tested the combined setting.

**Per collection** (tuning deals). The cell is best on four collections. On u-yzhouwang-723768, income-40 is best
(+0.97 %; the final −0.22 %), so it becomes the one secondary arm, played on that collection's C1 deals (prediction 4).

## 4. Confirmation (untouched deals)

Bounds (A15 complete prefix, rows only): C1 rr < 837 (4185 deals: hajime 837, hif 837, idolroad 837, nia 837, u-yzhouwang-723768 837); C2 rr < 774 (774 deals on 120 questions, 6–7 a question); frozen check rr < 13 (65 deals); secondary u-yzhouwang-723768 rr < 0.

| C1 contrast | gain % [95 % CI] (E2 weighting) | fixed-question seed interval | wins / ties / losses |
|---|---|---|---|
| low-seq-z2+ord-32 vs control | +2.50 [+1.01, +4.09] | [+1.52, +3.49] | 1891 / 725 / 1569 |
| low-seq-z2+ord-32@22 vs control | +3.78 [+2.04, +5.64] | [+2.72, +4.82] | 2064 / 557 / 1564 |
| low-seq-z2+ord-32@22 vs low-seq-z2+ord-32 | +1.25 [+0.20, +2.36] | [+0.45, +2.06] | 1488 / 1512 / 1185 |

By collection (C1, 95 % CI):

| collection | deals | low-seq-z2+ord-32 vs control | low-seq-z2+ord-32@22 vs control | low-seq-z2+ord-32@22 vs low-seq-z2+ord-32 |
|---|---|---|---|---|
| hajime | 837 | +2.59 [+0.22, +5.51] | +4.22 [+0.27, +8.92] | +1.59 [-0.56, +4.22] |
| hif | 837 | +1.02 [-2.77, +4.88] | +2.46 [-1.52, +6.63] | +1.42 [-1.45, +4.69] |
| idolroad | 837 | +5.33 [+1.31, +10.27] | +6.80 [+2.40, +12.36] | +1.40 [-0.95, +3.89] |
| nia | 837 | +1.83 [-1.14, +5.33] | +2.76 [-0.33, +6.43] | +0.91 [-1.14, +2.96] |
| u-yzhouwang-723768 | 837 | +1.78 [-0.67, +4.47] | +2.72 [+0.16, +5.63] | +0.92 [-0.94, +3.13] |

| C2 (HIF core) contrast | family-equal | deal-equal | deal-equal, questions resampled | w / t / l |
|---|---|---|---|---|
| low-seq-z2+ord-32 vs control | +3.35 [-0.09, +7.07] | +3.34 [+0.98, +5.81] | +3.34 [+0.31, +6.45] | 387 / 40 / 347 |
| low-seq-z2+ord-32@22 vs control | +4.78 [+1.01, +8.68] | +4.59 [+2.15, +7.10] | +4.59 [+1.33, +7.98] | 425 / 24 / 325 |
| low-seq-z2+ord-32@22 vs low-seq-z2+ord-32 | +1.39 [-1.88, +4.76] | +1.22 [-0.88, +3.32] | +1.22 [-1.59, +4.10] | 294 / 205 / 275 |

Frozen check: 0 of 65 games differ from the control's (bar: 0). Worth shipping (point ≥ +1 % and lower end > 0 on C1, unrounded): **True**.
Prediction 1: **inconclusive** (A9); point-only fails.
Prediction 4: **inconclusive (unplayed by the hard stop: u-yzhouwang-723768)**; point-only not available (no secondary arm played); u-yzhouwang-723768: income-40 vs the final – [–, –] (99 %, 0 deals); exactly 0 (the final is their choice): hajime, hif, idolroad, nia.

**Reading.** The cut is score-blind: the list's order and the clock fixed it, and the machines' shares of the list
were assigned by position (§9). C1 is complete to rr 837 in every collection. C2 is complete to rr 774, an incomplete
cycle: 54 questions have 7 of their 8 deals and 66 have 6. On C1 the final's gain, +2.50 %, is above its tuning estimate of +1.87 % on E2
rr < 512. By collection it runs from +1.02 % (hif, interval across zero) to
+5.33 % (idolroad), every point above zero, with hif, nia and the personal collection's intervals across zero; wins, ties and losses are 1,891 / 725 / 1,569. On C2 the deal-equal
intervals exclude zero for both proposers, and the final's family-equal interval includes it. UINet 2.2 with the same tuned
constants adds +1.25 % [+0.20, +2.36] on C1 over UINet 2.1 and +1.22 % [−0.88, +3.32] deal-equal on C2. The frozen check passes: 0
of 65 games differ.

## 5. Predictions

| prediction | registered | verdict (A9) |
|---|---|---|
| 1 | the final gains < +2 % on C1 | **inconclusive**: +2.50 % [+1.01, +4.09] on C1's 4,185 deals (point-only fails) |
| 2a | 40k transitions within ±1.5 % | **inconclusive**: −0.87 % [−3.07, +1.34] crosses −1.5 (the point alone would hold) |
| 2b | 2,500 transitions lose < 3 % | **inconclusive**: −4.83 % [−7.45, −2.30]; the upper end is above −3 (the point alone would fail) |
| 3 | prior off loses ≥ 5 % | **fails**: −0.61 % [−3.05, +1.82]; the lower end is above −5 |
| 4 | no per-collection setting beats the global one by > 1 % | **inconclusive (unplayed by the hard stop: u-yzhouwang-723768)**; point-only: not available (no secondary arm played) |

2a, 2b and 3 are judged on the fixed S1 panel (each setting's last stage, A15), 95 % intervals, 20,000 replicates
(`results/report/predictions-2-3.json`):

| prediction | setting | gain % [95 % CI], S1 panel, 20,000 replicates | verdict (A9) | point-only |
|---|---|---|---|---|
| 2a | trans-40000 | -0.87 [-3.07, +1.34] | inconclusive | holds |
| 2b | trans-2500 | -4.83 [-7.45, -2.30] | inconclusive | fails |
| 3 | prior-off | -0.61 [-3.05, +1.82] | fails | fails |

Outside estimate before the study: +1–3 % from tuning alone, +3–5 % with a better budget rule. The confirmed C1 gain, +2.50 %, sits inside the range given for tuning alone. The budget-rule change
contributed nothing measurable: low-seq-z2 alone −0.03 % on the tuning deals, and the cell against ord-32 alone +0.24 %
[−0.12, +0.71].

## 6. The final setting

[config/final-setting.json](config/final-setting.json): **low-seq-z2+ord-32**, chosen by `fbtune/final.py` on E2
rr < 512. Against the control's constants:
- the low-budget rule is `seq` (sequential, `seq_z` 2.0, `seq_min` 4, `seq_cap` 16) instead of `blocks`;
- the ordinary and rich world counts and the bank income are doubled: `ord_worlds` 32 (16), `income` 64 (32),
  `rich_lo` 48 (24), `rich_hi` 64 (32); `low_block` 8 (4) and `low_rest` 16 (8) are doubled too, and under the
  sequential rule `low_block` is its block size (2 blocks of 8 worlds), still capped at 16 worlds a candidate;
- everything else is unchanged (transitions 10,000, prefix 4, group 2, prior scale 1.0, estimator `sum`).

The file pins the provenance: the sha256 of `fbtune/` policy, search, settings, common, cache and play; the fusion
freeze file and the frozen sources it names; the runtime pins; UINet 2.1's sha256 and UINet 2.2's prefix; rules 67.
It costs about 1.74 × the control's CPU a decision (T), with a worst step of 6.5 s at 2 threads.

## 7. What a continuation would run (A15 modules)

Every stage is a committed job list (`stages/<stage>.jobs.json`, `fbtune/stages.py`), played on any machine with
`env/stage.sh STAGE MACHINE WORKERS`, on Colab with `env/colab.sh slice NAME STAGE A:B`, and resumed from its rows. A
new list made with `--exclude` never repeats a game. The dropped stages, in order:

1. **s2-rest:** the other six of the full rule's ten on rr 256–511 (low-margin-0.01, low-margin-0.05, rich-16,
   joint-x2, low-gate-1.5, prior-off): `stages.py make s2-rest --settings … --units e2 --rr 256:512`.
2. **after S2 (full rule):** `race.py after-s2` on S1 + S2 + s2-rest (5 slots, 2 reserved for class A).
3. **s3:** the after-S2 settings on rr 512–1023 (`stages.py make s3 … --rr 512:1024`).
4. **The factorial's third level** and its cells (§5.6, A2): `factorial.py choose` on the S3 table, without
   `--max-levels 2`; play the chosen cells on rr < 1024.
5. **The final on 5,120 deals:** `final.py` without `--rr-max`. New finalists need the tail panel (`env/tail_mac.sh`)
   first. `final.py` rewrites `config/final-setting.json`, so keep this run's copy (it is committed).
6. **Confirmation of a different final:** not on C1/C2, which are no longer untouched (A15), but on new seeds of the
   same questions (a units file still to be built). If the continuation's final is this one, this confirmation stands.
7. **The cut confirmation:** its rows are kept, and `env/stage.sh confirm MACHINE W` would finish the list. The
   registered result stays the 08:00 prefix; a finished list could only be reported beside it as an extension.

## 8. Reviews

- Plan review: Astra 6.2 high, [reviews/plan-review-astra.md](reviews/plan-review-astra.md); answers in amendment 1
  ([reviews/plan-review-answers.md](reviews/plan-review-answers.md)).
- Results review, Astra 6.2 high, two passes on redacted bundles: pass 1 (05:27, before the confirmation's end)
  [reviews/results-review-pass1-astra.md](reviews/results-review-pass1-astra.md), answered in
  [reviews/results-review-pass1-answers.md](reviews/results-review-pass1-answers.md); pass 2 (08:05, after the
  analysis) [reviews/results-review-pass2-astra.md](reviews/results-review-pass2-astra.md), answered in
  [reviews/results-review-pass2-answers.md](reviews/results-review-pass2-answers.md). Neither found a wrong result or
  verdict after its fixes; pass 2 confirmed shipping, predictions 1 and 4, every bound and every contrast size.

## 9. Deviations and incidents

Each is in RUNS.md at its time. None changed the score or moves of a game played to the end: a game's play does not
depend on how jobs were shared, and `rows.load` refuses a duplicate that disagrees. Some changed how much was played:
the duplicate work and the Colab zombies cost time, and under the fixed clock they moved the confirmation's cut.

- **Code edited under a running pool (12-03 22:39).** Step 0's recycled Mac workers imported a changed `play.py`
  and failed to start (no row written by the new code; the 59 rows written before it predate the snapshots). From then on every pool runs from a frozen snapshot
  (`env/snap.sh`); a pool resumed under new code needs `--amend-code`, which the manifest records.
- **A prior-table bug, found before any tuning game (23:00).** `search.py` scaled the runtime's memoised prior
  tables in place. Fixed; the cache namespace changed (Step 0's cache files unused, about 20 CPU-h of reuse lost).
- **A12 (12-03 23:17, before any screened game):** two acceptance bars changed after their data were seen: the
  cross-machine parity bar excludes the printed `dneff` (it differs in the fourth decimal in 10 of 3,847 decisions),
  and A3's feature bar became a table-level bar (4,290 prior-table builds, none differs).
- **T shared the Mac** with another session's 3 one-thread jobs (nice 15). T's CPU ratios are process CPU, so
  largely unaffected; its walls carry contention. The cell's 65 T games ran later, in the panel session (04:00–04:04,
  beside 4 foreign threads), and 15 of the 16 tail-panel deals come from one question, so the walls are not equally
  loaded across settings.
- **Workstation split (23:55–03:33):** cpus 28-31 lent to another session; S1 on the workstation ran on 20 workers.
- **A15 (00:20):** the user capped the run at 09:00; the plan's cuts were fixed before any S1 table existed.
- **Colab zombies (01:50–02:10):** two finished blocks stayed "running" (zombie shells the runtime's exec server
  does not reap); about 20 minutes of two runtimes lost. `colab.sh status` now reads the process state.
- **No machine read its peer file until 03:43.** `play.py` resolved `--peer-file` after the engine import moved the
  working folder, so each machine skipped only its own rows. About 6,600 S1 games had been played twice by then
  (8,431 jobs by S1's end), and S1 ran about 70 minutes late (03:57 against 02:45). Every duplicate pair agrees in score and every move, across all
  machine pairings. Fixed in d83c15d; pools restarted with `--amend-code`.
- **S2's launch step started no remote pool (03:59):** a `~` in the remote path expanded on the Mac (370c6ee); the
  pools were started by hand a minute later.
- **`final.py` stopped before writing `config/final-setting.json` (05:08):** `next.sh` did not export
  `FBTUNE_WORKSPACE`. Fixed (7623eac) and re-run on the same rows and bootstrap seed.
- **The Mac's 10-thread limit was briefly exceeded (05:25–05:40):** the confirmation dry runs (about 3 minutes in
  all) and the split-half computation ran on the Mac beside its 10 confirmation workers; later analyses ran on the
  laptop until the hard stop.
- **Laptop at 18 workers, not 20**, for memory headroom; predictions 2a–3 were computed on the laptop because the
  Mac was at its 10-thread limit (E2's recorded file copied there, sha equal).
- **The confirmation's machines played the same jobs (05:30–06:25).** The three machines' pools met at the same front of
  the list about 20 minutes after launch, and each started the jobs the others had started within the last 90-second
  sync, so most games near the front were played two or three times (1,524 jobs over the whole confirmation, 2,526 extra copies, most of them before the split; every copy agrees in score and moves). From 06:14 the list beyond job
  5,510 was split by unit among the machines in proportion to their measured rates, each machine's share sent to the
  other two as started claims (no code changed; RUNS 06:14). This cost coverage, not correctness: duplicates agree.
  The split is by list position, so the cut stays score-blind. A second fault: fbt3's round-2 Colab block never
  started, while its reservation kept every machine off jobs 7,600–7,999 until 07:08. The Mac's pool was restarted
  on the same play code to fill them, and the list beyond 11,500 was rebalanced again. At 07:14 a `colab.sh fetch`
  rebuilt the dead block's claims from its block file, and the restarted Mac pool skipped the last 241 jobs of the
  hole. A second round-3 block, fbt1-b9 ([13505:13875]), had not started either. Both dead blocks were released
  with `colab.sh release` and the Mac's pool was restarted a second time; [7600:8000] was complete at 07:33, and
  fbt1-b9's range fell back to its machine owners, with a shorter slice (fbt1-b10, [13505:13715]) verified running
  (RUNS 07:05–07:46; `fbtune/partition_confirm.py`, `replan_confirm.py`, `replan2_confirm.py`, `drop_reserves.py`;
  `results/confirm/partition-0615.json`, `replan-0649.json`, `replan-0712.json`). What each roster reached by 08:00
  was set by these runtime and scheduling events, not by any score.
- **The hard stop:** at 08:00:02 HKT every pool and Colab block was stopped, by 08:00:34. All six stops exited 0. On the three
machines the stop counted every live member of each pool's process group: 0 left. On Colab it counted processes
running `play.py` (0 on each runtime) without inspecting group members, and every block with confirmation rows had
logged DONE before the stop; the two blocks that never started have no rows. The peer sync ended, and every one of the 11 confirmation rows files
collected reconciles with its bytes and sha256 at the stop (`results/confirm/hard-stop.log`). 7 games finished between
08:00:00 and their machine's kill (Mac 4, workstation 2, laptop 1), all at C1 rr ≥ 842, outside the analysed prefix
(`results/confirm/after-0800.txt` lists them; the analysis has no time filter, so this list is what shows that no
late game entered it).
15,150 of 19,329 jobs have rows (17,676 rows). The analysed prefix: C1 rr < 837 (4,185 deals), C2 rr < 774 (774 deals,
6–7 a question), the frozen check rr < 13 (65 deals), the secondary arm none.

# Size pilot: results (2026-12-03, read once at 22:34; revised after the Fable 5.2 high review)

- **Design:** PILOT.md, fixed before any G, H or F score. Its §8 lists the amendments and §9 an erratum.
- **Run log:** RUNS.md, "Size pilot".
- **Statistics:** `out/pilot-final/stats.json` from `eval/pilot_stats.py`, run once. Copies of the records and the
  per-deal CSVs are in `results/pilot/`.
- No network was retrained, re-chosen or re-run after a score was read.
- **Review:** the Fable 5.2 high review is in `reviews/pilot-review-fable.md`, with my answers. It found no P0 and
  reproduced every number. Its P1 findings changed the wording below: the size effect is unresolved, not absent.
  The checks after the read are marked as such; none of them changes a reading. Figures from the review that I
  recomputed are marked ✓.

## Answer

The question was whether a ~20M transformer would help. Labels: 316k FanBudget-copy decisions.

- **P1, size (primary):** a 27.4M network (M) trained from scratch against a 5.35M one (S), as a greedy player:
  **+4.4 % [−0.1, +10.6]**.
  - Under the fixed bars this is **inconclusive**: the lower bound is not above 0 and the upper bound is not below
    +2 %.
  - It leans positive: +2.8 % [−0.8, +6.5] on the HIF core, and the same sign under every cut in §2.
  - Part of it is 8 games in which a scratch S network scored 0. Without those 7 deals: +2.7 % [−0.6, +6.4].
  - Within one size, changing only the seed moves play by 2–4 %. That is the same order as the M−S effect.
  - **Reading: the size effect is unresolved, about +3 % to +4 % and borderline.**
- **Networks trained from scratch are not competitive:**
  - Both sizes play −9 % to −14 % against 2.1 alone on E2's deals, and −27 % to −31 % on the HIF core.
  - M also runs at 1.28× of 2.1's latency.
- **Starting from 2.1 matters far more than size.** S21 is one 5.35M member of 2.1, fine-tuned 4 epochs on the same
  labels. On E2 it scores about 15–20 points above the scratch networks.
  - **P3, E2 (greedy):** +5.5 % [+2.6, +8.7] against 2.1 alone. Without idolroad it is +2.2 % [−0.3, +4.7].
    Against 2.2 alone it is −0.8 % [−3.0, +1.4], not separated.
  - **P3, HIF core:** −3.4 % [−7.0, +0.2] against 2.1 alone and −2.7 % [−6.4, +1.2] against 2.2 alone. The standalone
    gain is not shown on the site's question set.
  - **P5:** S21 has S's architecture, which runs at about 0.36–0.39× of 2.1's ensemble latency.
  - **P4:** FanBudget(S21) against FanBudget(2.1) is −0.9 % [−3.2, +1.2]: no proposer upgrade. No M proposer was run.
- **P2:** uninformative about size. The whole M−S validation gap lies below the seed spread.

**So:** there is no case for a 27M network trained from scratch on these labels. It is not competitive and it is
slower. This pilot cannot say whether a larger network would help if it started from 2.1-like training, or if it had
far more labels.

## 1. Checks (all pass)

- **Replay checks:** replaying 2.1 alone gives the scores in its ledger on every deal:
  - G and F against E2's ledger (2,560 and 1,280 deals);
  - H against HIFCORE.md's ledger (480 deals).
- **FanBudget(2.1)**, replayed on F's 1,280 deals, also matches E2's ledger.
- **Across machines:** the pick played alone inside F (both machines) scores the same as the pick in G (workstation)
  on all 1,280 shared deals.
- **Deals played twice:** 11 F deals were played on both machines. Their scores and move lists agree in every arm;
  the merge kept one copy.
- **Coverage:** no deal was refused or failed: G 2,560, H 480, F 1,280.
- **Export parity:** the six ONNX files match PyTorch on 500 validation screens. Worst |dp| ≤ 7.1e-4; the argmax
  agrees on 100 %.
- **The zero scores** (a check after the read, `pipeline/zero_check_d.py`, `out/pilot-zero/zero.json`):
  - The 8 games scoring 0 replay to 0 on the Mac. They are 7 deals in 2 families: hif AS-BSD63849 (3 deals) and
    hajime AS-EEMMKQ5W (4 deals).
  - They are real final scores, not faults: 13–19 decisions each, every one to its end.
  - In the two traced games the scratch S network spends its stamina early (to 0 by turn 4 in the hajime game) or
    ends turns without building any score. 2.1 starts scoring at turn 9 on the same hif deal and ends at 23,630.
  - No other arm scored 0 on G, and no arm did on H.

## 2. P1, size (primary): M against S on G (E2 deals rr < 512, 2,560 deals, 5 collections)

- **Per deal:** x = mean over two seeds of log max(1, M) − mean over two seeds of log max(1, S).
- **Statistics:** the hierarchical paired bootstrap (collections equal, families equal within), 20,000 replicates.
- **What the interval covers:** deals and families, for these four trained networks. It does not cover training
  noise; the seed rows show that.

| | point | 95 % interval |
|---|---|---|
| **M vs S (seed means): reading "inconclusive"** | **+4.42 %** | [−0.13, +10.61] |
| seed 1 only (M0-f100 vs S0-f100) | +5.34 % | [−0.17, +12.76] |
| seed 2 only | +3.51 % | [−1.55, +9.70] |
| S seed 2 vs S seed 1 (same size) | +2.41 % | [−1.35, +6.62] |
| M seed 2 vs M seed 1 | +0.63 % | [−2.43, +3.56] |

- **By collection (M vs S):**

  | hajime | hif | idolroad | nia | personal |
  |---|---|---|---|---|
  | +12.8 % [−2.8, +46.2] (4 families) | +6.4 % | +1.0 % | +0.8 % | +1.6 % |

- **Hajime:** its point is one family. AS-EEMMKQ5W gives +63.3 % over 128 deals; the other three give −1.7 to +1.2 %.
  That family holds 4 of the 7 deals with a zero score.

**Robustness** (after the read; the reviewer's computations, which I recomputed where marked ✓):

| view | M vs S |
|---|---|
| without the 7 deals with a zero score ✓ | +2.65 % [−0.60, +6.39] |
| log floor at 100 / 1,000 / 10,000 instead of 1 | +3.66 / +3.22 / +2.92 %, lower bounds −0.30 to −0.46 |
| leave one family out | +1.88 to +5.38 |
| without hajime ✓ | +2.43 % [−0.82, +5.91] |
| without hif / idolroad / nia / personal ✓ | +3.93 [−1.23, +11.49] / +5.29 [+0.15, +12.80] / +5.35 [+0.07, +12.93] / +5.14 [−0.48, +12.95] |
| deals only (no family level) | [+2.40, +6.58] |
| the four cross pairings M_i vs S_j | +2.86 to +6.00 |
| on H, deal-equal ✓ | +2.81 % [−0.82, +6.54] |
| on H, family-equal | +3.06 % [−2.84, +8.97] |
| seed noise on H, S seed 2 vs 1 ✓ / M ✓ | −4.31 % [−8.78, +0.40] / −1.56 % [−6.42, +3.59] |

- The reading stays "inconclusive" in every view.
- It never becomes "no size gain": the upper bound is ≥ +5.9 % everywhere.
- It would pass "M is worth it" only in two leave-one-collection-out cuts (without idolroad, without nia) and in one
  cross pairing.

## 3. P2, learning curve (validation agreement with FanBudget's move; 600 units, 16,407 decisions; no game score)

| data | S | M | M − S |
|---|---|---|---|
| 25 % | 0.6165 | 0.6223 | +0.0057 |
| 50 % | 0.6347 | 0.6393 | +0.0046 |
| 100 % (seed 1) | 0.6477 | 0.6488 | +0.0012 |
| 100 % (seed 2) | 0.6366 | 0.6405 | +0.0039 |
| 100 %, mean of seeds | 0.6421 | 0.6447 | **+0.0025** |

- **References:** 2.1's ensemble 0.6701, its member G3a 0.6486. S21 reaches **0.6992** at epoch 2 of 4, the pick.
- **Seed spread at 100 %:** 0.0111 for S, 0.0083 for M; the larger is used.
- **The fixed rule reads "more labels do not favour M".** The rule has no power here:
  - every gap (≤ 0.006) is below the seed spread, so no outcome near these values could read otherwise;
  - the 25 % and 50 % points are single seeds;
  - agreement does not track the play gap between sizes. On hajime, M's agreement is below S's while its play is
    above.
- **So P2 says nothing about size in either direction.**
- **Both sizes still gain from labels:** +0.026 (S) and +0.022 (M) from 25 % to 100 %.
- **Overfitting:** agreement peaks at epochs 5–7 and falls after, so both sizes overfit at 10 epochs.

Per-epoch agreement (epochs 1–10):

| arm | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| S0-f25 | .5467 | .5707 | .6058 | .6038 | **.6165** | .6139 | .6113 | .6129 | .6054 | .6018 |
| S0-f50 | .5709 | .5772 | .6184 | .6102 | .6243 | **.6347** | .6254 | .6278 | .6242 | .6238 |
| S0-f100 | .6033 | .6276 | .6281 | .6423 | **.6477** | .6402 | .6316 | .6320 | .6288 | .6263 |
| S0-f100-s2 | .6045 | .6316 | .6326 | .6276 | .6334 | .6364 | **.6366** | .6310 | .6239 | .6244 |
| M0-f25 | .5527 | .5936 | .6029 | .6108 | .6206 | **.6223** | .6093 | .6157 | .6105 | .6094 |
| M0-f50 | .5911 | .6056 | .6151 | .6186 | **.6393** | .6301 | .6262 | .6294 | .6222 | .6179 |
| M0-f100 | .6045 | .6346 | .6321 | .6430 | .6401 | **.6488** | .6450 | .6353 | .6327 | .6301 |
| M0-f100-s2 | .5974 | .6330 | .6313 | .6366 | .6349 | **.6405** | .6376 | .6346 | .6259 | .6249 |
| S21 (4 epochs) | .6979 | **.6992** | .6959 | .6925 | | | | | | |

## 4. P3, standalone greedy players

- Each arm plays its chosen epoch greedily, as a single network.
- 2.1 alone is the 3-member ensemble, replayed.
- 2.2 alone and FanBudget(2.1) are taken from E2's ledger on the same deals.

**On G** (2,560 deals; collection-equal, family-equal):

| arm | vs 2.1 alone | vs 2.2 alone |
|---|---|---|
| S0-f100 | −14.5 % [−22.9, −7.0] | −19.6 % [−28.1, −12.1] |
| S0-f100-s2 | −12.4 % [−20.7, −5.5] | −17.7 % [−26.2, −10.5] |
| M0-f100 | −9.9 % [−15.0, −4.8] | −15.3 % [−20.4, −10.3] |
| M0-f100-s2 | −9.4 % [−15.4, −3.4] | −14.8 % [−21.1, −8.8] |
| **S21 (the pick)** | **+5.5 % [+2.6, +8.7]** | **−0.8 % [−3.0, +1.4]** |
| FanBudget(2.1) | +23.0 % [+15.8, +31.4] | |

- **The scratch S rows include the 8 zero-score games.** Without their 7 deals, S0-f100 is −12.9 % and S0-f100-s2
  −10.8 % against 2.1 alone ✓.
- **S21 by collection, vs 2.1 alone:**

  | hajime | hif | idolroad | nia | personal |
  |---|---|---|---|---|
  | −1.3 % | +1.9 % | +19.7 % [+8.7, +33.8] | +3.0 % | +5.2 % |

- **S21's robustness** (after the read):
  - Without idolroad: **+2.2 % [−0.3, +4.7]** ✓. Leaving out each other collection gives +5.6 to +7.2 % ✓, all above 0.
    Leaving out one family gives +4.8 to +5.9 %.
  - Against 2.2 alone, leaving out each collection in turn gives −1.7 to +0.8 %, every interval including 0 ✓.
  - "Level with 2.2 alone" means not separated on E2, with ±3 % not excluded.
- **Captured share:** S21 captures **0.26** [0.14, 0.38] of FanBudget's gain over 2.1 alone on G. The interval is the
  reviewer's.

**On H** (the HIF core's 480 practice deals; deal-equal, as in HIFCORE.md):

| arm | vs 2.1 alone |
|---|---|
| S0-f100 | −27.7 % [−31.5, −23.8] |
| S0-f100-s2 | −30.8 % [−34.6, −26.8] |
| M0-f100 | −26.7 % [−30.3, −22.9] |
| M0-f100-s2 | −27.8 % [−31.9, −23.8] |
| **S21** | **−3.4 % [−7.0, +0.2]** (family-equal −4.6 % [−10.7, +1.1]) |
| FanBudget(2.1) | +13.7 % [+9.4, +18.5] |

- **S21 against 2.2 alone on H:** −2.7 % [−6.4, +1.2] ✓.
- **Captured share on H:** −0.27 [−0.70, +0.01]. The point is below 2.1 alone; the interval reaches 0. These are
  practice deals of the HIF core questions, not the site's hidden deals.
- **The fine-tunes lose about 5 points from E2's hif families to the HIF core:**
  - 2.2: +4.7 % on E3's hif collection, −0.7 % on the HIF core;
  - S21: +1.9 % on E2's hif collection, −3.4 % on the HIF core.

**Why the scratch networks play worse** (interpretation, not tested). Two explanations fit:

1. **Worse copying where it matters.** By collection, the scratch networks' play deficit against 2.1 follows their
   agreement deficit against 2.1's ensemble:

   | collection | agreement vs 2.1's ensemble (points, four scratch arms) | play vs 2.1 alone on G |
   |---|---|---|
   | hajime | −4.1 to −9.9 | −17 % to −28 % |
   | hif | −8.1 to −8.5 | −18 % to −26 % |
   | nia | −1.9 to −4.3 | −10 % to −11 % |
   | idolroad | −0.8 to +0.1 | −5.5 % to +1.4 % |
   | personal | +4.5 to +6.8 | +1.5 % to +4.3 % |

2. **Drift.** A greedy network reaches states FanBudget never visits, and the labels teach nothing there.

- There is no direct evidence for drift, and none at all for S21. (The first draft compared scratch agreement with
  G3a's, 0.649, but play with the ensemble's; G3a alone was never played.)
- The one-hot targets also carry none of 2.1's ranking among the other moves.

## 5. P4, the proposer (secondary): F, FanBudget(S21) against FanBudget(2.1) (E2 rr < 256, 1,280 deals)

- **Score:** −0.91 % [−3.22, +1.21]. **Reading: no proposer upgrade.** The bar was a point ≥ +1 % with the lower bound
  > 0.
- **By collection:**

  | hajime | hif | idolroad | nia | personal |
  |---|---|---|---|---|
  | −2.9 % | −1.5 % | +1.3 % | −1.1 % | −0.4 % |

  Leaving out each collection in turn gives −1.5 to −0.4 %, every interval including 0 ✓.
- **Search CPU:** ×0.983.
- **Divergence:** FanBudget's game with S21 differs from its game with 2.1 on 997 of 1,280 deals. The final score
  differs on 870 ✓.
- **Untested reading:** S21 was trained to copy FanBudget's own top move, so it may add little to the shortlist
  FanBudget searches. The 2.2 proposer, trained on R labels, gave +1.49 % on E2.
- **No M network was tried as proposer.** P4 says nothing about size.

## 6. P5, latency (E4's method, 500 screens, 2 threads, the Mac)

| network | median | p95 | median vs 2.1's ensemble |
|---|---|---|---|
| S (S0-f100's ONNX, one 5.35M network) | 4.28 ms | 7.28 ms | ×0.39 (2.1: 10.97 ms) |
| M (M0-f100's ONNX, one 27.4M network) | 15.44 ms | 28.52 ms | ×1.28 (2.1: 12.04 ms) |

- **Measurement:** one run each, against 2.1 in the same run. 2.1 measured 10.97 and 12.04 ms in the two runs, so
  machine load moves the ratios by about 10 %: S is about 0.36–0.39×.
- **S21's latency was not measured.** It is the same architecture as S0-f100.
- **Whole greedy games on G**, in CPU-hours per 2,560 games, agree with the ratios:

  | 2.1 | S | S21 | M |
  |---|---|---|---|
  | 0.88 | 0.33–0.34 | 0.35 | 1.14 |

## 7. Cost

- **Labels:** 316,375 training and 16,407 validation decisions in 80.6 CPU thread-hours (0.87 s a decision).
  - The plan estimated 54 + 3 = 57 thread-hours, at 0.64 s a decision; it was 36 % over. The stop line was 150.
  - 14 training units were refused by the engine and dropped (RUNS.md).
  - R labels cost 18.0 s a decision, so copy labels are about 20× cheaper.
- **Training:** 76 min on the 5090, in lanes.
- **Choice:** 8 min.
- **Evaluation:** G 4.2 thread-hours, H 0.7, F 12.1 (both FanBudget arms), latency 1 min.
- **Wall time:** 15:05–22:34, including the 2 h 45 min stall below.

## 8. What it means for the next step

- **A 27M network trained from scratch on copy labels:** no. It is not competitive (−9 % to −10 % against 2.1 alone
  on E2) and it is 1.28× slower. Its edge over S (about +3 % to +4 %) is unresolved and small next to the effect of
  starting from 2.1.
- **A larger proposer for FanBudget:** not tested; only S21 was run as proposer.
  - PLAN.md expected a realistic learned proposer gain of 0 to +2 % a game, from the earlier fair-judge and headroom
    studies.
  - 2.2 reached +1.49 % with R labels.
- **A fast standalone player:**
  - S21 is one 5.35M network, not separated from 2.2's three-network ensemble on E2, at about 0.36–0.39× of 2.1's
    latency.
  - It is not better than 2.1 alone on the HIF core (−3.4 % [−7.0, +0.2]).
  - Before any new labels, two cheap diagnostics would tell the two explanations in §4 apart:
    1. **G3a alone on G and H:** does one member of 2.1 already play like S21?
    2. **Agreement on the network's own states:** FanBudget labels a few hundred decisions on the states S21 and a
       scratch network reach when they play greedily.
  - Then, depending on the answer:
    1. FanBudget labels on the network's own states (DAgger-style), if drift shows;
    2. more copy labels for a 2.1-initialised member;
    3. soft targets from FanBudget's search values.
- **Size:** a larger network makes sense to test only with 2.1-like pretraining or far more labels. P2 cannot gate
  that question.
- These are offers, not started.

## 9. Incidents (RUNS.md has the times)

- **16:41–17:07, link lost:** the Mac lost the link to the workstation, and a sync step hung for 25 min with no SSH
  keep-alive.
  - Fix: keep-alives (d542e62).
  - Twelve label units were played on both machines; one copy was kept.
- **17:44, out of memory:** nine training runs at once ran out of CUDA memory. My stop command then matched its own
  shell, so the new chain started over the old runs for about 30 s.
  - Recovery: every run stopped, the folder moved aside, and all nine restarted from scratch in lanes.
  - Only the scheduling changed; arms, arguments and seeds did not.
- **19:10–21:55, stalled chain:** the evaluation chain waited on the office-LAN address after the Mac had left that
  network. It was restarted on the Tailscale address. Nothing ran in the gap.

## 10. Limits

- **One label source and one label count.** Size could matter with several million labels, soft targets or 2.1-like
  pretraining; this pilot does not test that.
- **Two seeds at full data.** Seed effects are 2–4 % a network, and of opposite sign on G and H for S. CUDA training is
  not bit-reproducible.
- **Hajime carries 20 % of P1 with 4 families,** and one of them carries its point. A percentile bootstrap over 4
  clusters is poorly calibrated.
- **S21 had 4 epochs at one learning rate.** No other fine-tune was tried, by design.
- **H uses practice deals of the HIF core questions,** not the hosted run. Nothing was sent to gakumas.wiki.
- **Not checkable from the review bundle:** the label counts and CPU hours, export parity, and the agreement of the
  11 deals played twice. These rest on RUNS.md and the local files.
- **Weights stay local.** The ONNX files and checkpoints are in `uinet22-models/pilot/` and are not published:

  | network | sha256 prefix |
  |---|---|
  | S0-f100 | cc6835aa44f3 |
  | S0-f100-s2 | f738d99a66fd |
  | M0-f100 | 240843009786 |
  | M0-f100-s2 | 5a69b69ea587 |
  | S21 | aa7926e16069 |
  | pick (S21 at T 2.32) | 0955c5472389 |

## Files

- **`results/pilot/`:** stats.json, choose.json, latency-S/M.json, the *-merge.json files, sha256.txt (labels), the
  per-deal CSVs and their manifest (input and code sha256).
- **`out/pilot-final/`:** the merged ledgers. The folder is not tracked; the public archive's evidence carries the
  ledgers.
- **`out/pilot-zero/zero.json`:** the replay of the zero-score games.
- **Code:**
  - `pipeline/`: gen_d.py, play_greedy_d.py, zero_check_d.py;
  - `train/`: to_zst_d.py, train_d_lanes.sh, choose_d.py, build_d.py;
  - `eval/`: pilot_stats.py, pilot_deals_csv.py;
  - `env/after_*.sh`.

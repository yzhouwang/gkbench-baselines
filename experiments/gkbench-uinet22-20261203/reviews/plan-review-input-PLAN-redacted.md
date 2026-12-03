# UINet 2.2: plan (2026-12-03, fixed before any label is made)

UINet is FanBudget's move proposer on GKBench (rules 67). FanBudget searches only the moves UINet ranks first. A better
proposer can only help through the moves it puts in that menu. This plan trains 2.2 on fair labels from FanBudget's
own states and decides in advance what counts as better. CLAIMS.md holds the checked starting numbers:
- the fair value of an oracle proposer is +0.20 % a decision [+0.05, +0.42], about +2.2 % a game [+0.5, +4.6];
- a realistic learned gain is 0 to +2 % a game.

## 1. What FanBudget reads from the proposer

`fusion/fusion_policy.py` (frozen, `freeze-fan_budget.json`) uses three things, not only the ranking:
- **menu**: the top three by (−p, legal tuple). It searches the top two, or all three when neff > 2.5 and its bank allows;
- **neff** = exp(entropy of p) sets the budget: under 1.25 it runs a 4+4 world screen with early stop (+8 more if not
  stopped), between 1.25 and 2.5 it gives two roots 16 worlds, over 2.5 it widens to three roots and 24–32 worlds;
- **logits** are the prior of the empirical-Bayes score in the wide case.

So a sharper or flatter 2.2 would move FanBudget's compute even with the same ranking. The plan therefore fixes
2.2's temperature (§5) so that its mean entropy on validation screens equals 2.1's. What remains is mostly the
ranking effect.

## 2. Teacher: R labels (fair, no foresight)

- At a labelled state, every legal move is played in K = 16 worlds. The worlds come from the SDK's own sampler
  (`Referee.sample_world`: the hidden pile shuffled, the RNG and seed redrawn), the same sampler FanBudget's
  evaluator uses. Each world is checked to show the same screen.
- After the move, the continuation network plays every world copy greedily to the end. The label q[a][k] is that
  copy's final score. Nothing in a label sees the true deck, and no search reads a world's draws. This holds for
  timing moves (drink now, end now) as well.
- **Continuation**: member G3a of 2.1 (recovered exactly, `train/recover21.py`), not the three-member ensemble.
  Pilot unit AS-KAS533NW: 56.9 CPU-s with G3a against 150.4 with the ensemble. G3a is also the continuation of
  the group's own R-rollout player.
- **Known limits.**
  - Cards that public history pins at the top or bottom of the pile are shuffled like the rest. The fair judge
    found such states at 28 of 784 (3.6 %); FanBudget's own worlds ignore pins too.
  - R-best is the best move if G3a plays the rest, not if FanBudget does. Audit A1 (§7) measures how often the two
    agree.
- Not used: T labels (GNRPA inside each world reads that world's draws), any oracle or hindsight label, any known
  or recovered draw order.

## 3. States: FanBudget's own play on fresh deals of training families

- Frozen FanBudget with 2.1 (one native thread, bank reset per game) plays each unit, a (question, fresh deal),
  from the start.
- A non-forced decision is labelled when sha256(`uinet22:share:{unit}:{decision}`) falls in the label share of 0.5.
  The record keeps the screen, q, FanBudget's move and 2.1's probabilities. Code: `pipeline/gen_r.py`.
- **Families** are fixed in `split/split.json` (sha256 e0f5bc68…; rule in the file):
  - never labelled: the 36 headroom and fair-judge panel families (analysis only) and the families of the 120 HIF
    core questions;
  - evaluation families come by fixed hash order, preferring families no panel used. Only HIF still has unused
    families: 44 of its 49 evaluation families are unseen.
- **Deviation from "fresh families".** Outside HIF every family was used by some earlier panel (31 panels,
  `panels_counted`). Those panels evaluated other players; none trained a network or tuned FanBudget, except
  confirm/ and bench/, whose 36 families are excluded. 2.2's evaluation families outside HIF are therefore
  unseen by 2.2's training and by FanBudget's design, but not new to the benchmark. All deals are new seeds
  (domains `train`, `val`, `evalr`, `e2`). A HIF-only design would train away from 2.1's weak collections, so it is
  not taken.

| collection | train fam / q | val fam / q | eval fam / q | train units | val units | eval-R units | E2 deals |
|---|---|---|---|---|---|---|---|
| hajime (初) | 9 / 9 | 1 / 1 | 4 / 4 | 600 | 60 | 60 | 512 |
| personal | 14 / 14 | 2 / 2 | 7 / 7 | 1,000 | 100 | 100 | 512 |
| nia | 19 / 20 | 3 / 3 | 10 / 11 | 550 | 55 | 55 | 512 |
| idolroad (偶像之路) | 21 / 102 | 4 / 16 | 11 / 23 | 460 | 46 | 46 | 512 |
| hif | 99 / 143 | 16 / 26 | 49 / 76 | 320 | 32 | 49 | 512 |

Unit counts aim at about 8,000 labelled training decisions per collection, from the pilot's labelled decisions per
game: personal 8, hajime 13.5, nia 14.5, idolroad 17.5, hif 25. Validation and eval-R aim at about 800 each. Units
go round-robin over a collection's families and questions (`pipeline/make_units.py`). Unit files and hashes:
`units/{train,val,evalr,e2}.json`. Realised counts are reported as they come, with no top-ups.

## 4. Model: fine-tune 2.1's three members, same size

- **Fine-tune, not scratch.** About 40k labelled decisions are 1–2 % of what 2.1's members were trained on (G0
  2.4M, G1 3.77M). A 5.35M-parameter net trained from scratch on 40k would be worse than 2.1. Fine-tuning keeps
  2.1's knowledge where the labels are not confident.
- **Size S**, the three members of 2.1 (G3a, G3b, G2; recovered exactly from the release, logits within 7.6e-6 on
  200 screens). 2.2 is the same three-member ensemble with the same latency.
- **Target: the gate** (the gate option of the group's private trainer, used unmodified):
  - by default the target is 2.1's ensemble (all three recovered members as teachers);
  - where the labels' best move r leads the ensemble's choice by at least Z paired standard errors over the 16
    worlds, the target is r alone;
  - this distils a gated rollout player (in an earlier study of the group's, such a player beat G3a by 6.4 % on its own benchmark) and does not
    follow noisy argmaxes.
- **Settings**: each member is initialised from itself and trained with lr 1e-4 (the group's fine-tune rate),
  wd 0.01, batch 256, 4 epochs with `--save-epochs`, `--value-target q`, τ 0.01 and seed 20261203 + i, on the
  Mac's MPS (anaconda torch 2.6).
- **Candidates**: Z ∈ {1, 2} × epoch ∈ {1, 2, 3, 4}, giving 8 ensembles. `train/parity.py` checks the training
  encoder: on the 184 pilot screens (all three pilot files, five collections) the recovered ensemble matches the
  2.1 probabilities that the public path recorded, with worst |Δp| 8.1e-7 and argmax 184/184. It is rerun on
  every validation screen before training.

## 5. Choice, calibration and export (on validation families only)

1. For each candidate ensemble and for 2.1, on every validation decision with two or more legal moves: **recall2**
   = whether a move with the best mean R value is among the top two by (−p, legal tuple); ties at the best all
   count. Statistic: the mean over decisions within each collection, then the mean of the five collections.
2. Pick the candidate with the highest recall2. Ties go to the earlier epoch, then to Z = 1. **If no candidate
   beats 2.1's validation recall2, stop: 2.2 is not shipped and E2 is not run.**
3. **Temperature**: one scalar T (bisection on [0.25, 4]) makes the chosen ensemble's mean entropy over the
   validation screens equal 2.1's. It is applied as logit × 1/T on the ensemble's output and does not change the
   ranking.
4. **Export**:
   - each member goes to ONNX (legacy exporter, opset 17);
   - the ensemble is built with the group's ensemble builder (the mean of the members' log-softmax) (fp16 weights as in the release),
     then the 1/T node is added;
   - check: on 500 screens the ONNX logits match PyTorch (fp16 tolerance: worst |Δp| < 2e-3, argmax ≥ 99 %).
   The file stays local (`uinet22-models/`, sha256 recorded). Nothing replaces the release file or any tool's copy.

## 6. Evaluation (fixed now; eval families only; read once)

| | What | Where | Statistic |
|---|---|---|---|
| E1 | recall2 and recall in FanBudget's menu (top two, or three when neff > 2.5) of R-best, 2.2 against 2.1 | eval-R labels (FanBudget(2.1) states on eval families) | collection-equal mean; family bootstrap interval of the difference; diagnostic only |
| E2 | FanBudget(2.2) against FanBudget(2.1), the same deal and seed for both | 2,560 deals: 512 a collection | below |
| E3 | 2.2 alone (greedy) against 2.1 alone | the same 2,560 deals | as E2 |
| E4 | ms a decision, 2 CPU threads, onnxruntime, interleaved runs, median and p95 | 500 eval screens on the Mac | ratio of medians |

**E2/E3 statistic.**
- Per deal, x = log max(1, score₂.₂) − log max(1, score₂.₁).
- Family mean, then collection mean over families, then the mean of the five collections. The point is exp(·) − 1.
- 95 % interval: hierarchical paired bootstrap with 20,000 replicates and seed 20261203. Within each collection,
  families are resampled, then deals within each resampled family; the interval is percentile. Each collection's
  own interval is reported the same way.
- The FanBudget CPU per game of each arm is recorded (`pipeline/play_eval.py`).

**Ship bars.** 2.2 is recommended as FanBudget's proposer only if all hold:

| | Bar |
|---|---|
| S1 | E2 point ≥ +1.0 % and its 95 % lower bound > 0 |
| S2 | E2 on HIF ≥ −1.0 % (point) and no collection's point below −3.0 % |
| S3 | FanBudget's total CPU on the E2 games with 2.2 ≤ 1.05 × with 2.1 |
| S4 | E4 median latency ≤ 1.10 × 2.1's |
| S5 | E3 95 % lower bound > −3.0 % (2.2 alone is not clearly worse) |

**Readings fixed now.**
- All five pass: ship (recommend; the swap is the user's).
- E2's 95 % upper bound < +1.0 %: **do not ship, no useful gain**; this training recipe is closed.
- E2 point > 0 but S1 fails: **do not ship, inconclusive**; a larger confirmation on new deals is the user's call.
- S1 passes and any of S2–S5 fails: do not ship; report which bar failed.
- One round: no retraining, recalibration or second candidate after E2 is read.

## 7. Audit A1 (diagnostic, no bar): does R-best agree with FanBudget's own continuation?

- Take 96 validation decisions with two or more legal moves (sha256 order of `uinet22:a1:{unit}:{i}`).
- Every legal move is played in the first 8 of R's 16 worlds, then frozen FanBudget (bank 0, one thread) finishes
  the game: F labels.
- Reported:
  - how often R-best equals F-best;
  - R's mean regret under F;
  - recall2 of F-best for 2.1 and for 2.2.
- It runs on the workstation while the Mac trains. If time runs out it is listed as not covered.

## 8. Compute (from the pilot; workstation ≤ 24 threads, nice 10, taskset)

Pilot: ten units, G3a continuation, K = 16, share 0.5 (`out/pilot`, not used for training).

| collection | labelled decisions a game | label CPU-s a decision | FanBudget CPU-s a game |
|---|---|---|---|
| personal | 7–9 | 2.3–5.3 | 1.4–3.4 |
| hajime (E-cores) | 11–16 | 5.2–16.0 | 3.6–16.4 |
| nia | 14–15 | 4.1–8.4 | 6.5–33.1 |
| idolroad | 10–25 | 6.2–10.6 | 14.1–56.5 |
| hif | 22–28 | 11.4–14.6 | 20.7–35.7 |
| all ten units | 15.7 | 9.7 | 19.1 |

All in, 10.9 CPU-s per labelled decision.

| Stage | Estimate |
|---|---|
| R labels: train (≈40k decisions), val (≈4k), eval-R (≈4.4k) | ≈ 132 thread-hours |
| E2: 2 × 2,560 FanBudget games | ≈ 27 thread-hours |
| E3: 2 × 2,560 greedy games | ≈ 2 thread-hours |
| A1: 96 states × ~4.4 moves × 8 worlds × a FanBudget remainder | ≈ 10 thread-hours |
| **Workstation total** | **≈ 171 thread-hours, ≈ 9–10 h wall on 24 threads** |
| Training: 6 runs × 4 epochs × ≈40k decisions, Mac MPS | ≈ 1 h |
| GPU | none |

- Both stop rules are far off: labels 132 of 500 thread-hours, and the whole job under a day.
- The workstation's GPU stays with another GPU service (a TTS). It has no torch, and training a size-S fine-tune on the
  Mac is faster than installing one.
- Label units run in one pool of 24 workers (CPUs 0,2,…,14 and 16–31), validation and eval-R first. One gzip
  JSONL is appended per split and the driver ends with a done-line. Each worker holds 1.0–1.8 GB; 51 GB are free.

## 9. What this plan does not cover

- Fresh families outside HIF (§3). The hosted HIF core is not used at all; no hosted evaluation is made.
- Pinned pile positions (§2).
- Labels from FanBudget's own continuation at scale (A1 is a 96-state sample).
- Whether a larger label set would help further. A learning-curve check (the chosen setting retrained on half the
  training units, validation recall2 only) is reported without a bar.
- Lessons and non-exam phases: GKBench questions are exams only.

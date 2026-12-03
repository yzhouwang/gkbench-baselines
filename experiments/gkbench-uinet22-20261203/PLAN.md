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
- **Target: the gate** (`--gate Z`, the group's private trainer (`uinet/train.py` at a pinned commit), run read-only against the
  rules-67 engine):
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
   - the ensemble is built with GKMSUINet's `tools/build_preview.ensemble_onnx` (fp16 weights as in the release),
     then the 1/T node is added;
   - check: on 500 screens the ONNX logits match PyTorch (fp16 tolerance: worst |Δp| < 2e-3, argmax ≥ 99 %).
   The file stays local (`uinet22-models/`, sha256 recorded). Nothing replaces the release file or any tool's copy.

## 6. Evaluation (fixed now; eval families only; read once)

| | What | Where | Statistic |
|---|---|---|---|
| E1 | recall2, recall3, top1, regret2 of R-best, and recall2 on decisions with three or more legal moves, 2.2 against 2.1 (`eval/e1.py`) | eval-R labels (FanBudget(2.1) states on eval families) | collection-equal mean; family-cluster bootstrap interval of the difference; diagnostic only |
| E2 | FanBudget(2.2) against FanBudget(2.1), the same deal and seed for both, arm order counterbalanced by unit hash | N deals a collection, N from the power rule below (512, 1,024 or 1,536) | below |
| E3 | 2.2 alone (greedy) against 2.1 alone | the same deals | as E2 |
| E4 | ms a decision, 2 CPU threads, onnxruntime; both warmed, then ABBA order per screen (`pipeline/latency.py`) | 500 eval-R screens, 100 a collection by sha256 order, on the Mac | ratio of medians |

**E2/E3 statistic.**
- Per deal, x = log max(1, score₂.₂) − log max(1, score₂.₁).
- Family mean, then collection mean over families, then the mean of the five collections. The point is exp(·) − 1.
- 95 % interval: hierarchical paired bootstrap with 20,000 replicates and seed 20261203. Within each collection,
  families are resampled, then deals within each resampled family; the interval is percentile. Each collection's
  own interval is reported the same way.
- The estimand is the collection-equal, family-equal geometric mean of floored score ratios on these evaluation
  families; a claim beyond them is not made. The two-stage bootstrap is the primary interval (it is the more
  conservative one). Reported beside it: deals resampled within fixed families, leave-one-family-out points, every
  family's point and how often a score hits the log floor (`eval/stats.py`).
- The FanBudget CPU per game of each arm is recorded (`pipeline/play_eval.py`), with its allocations (screen /
  ordinary / expanded, early stops, world-actions, mean neff). E2 measures the whole proposer swap (ranking and
  calibration together), not the ranking alone.

**Size of E2 (power rule, fixed now).** A power pilot swaps 2.1 for its single member G3a inside FanBudget on 320
training-family deals (64 a collection, `units/power.json`). It gives per collection the share of deals whose two
games differ and the spread of the log ratio among them, plus a pooled family-effect SD. `eval/power.py` simulates
E2 on the evaluation allocation with E2's own statistic. N is the smallest of 512, 1,024 or 1,536 deals a
collection at which S1 passes in at least 80 % of simulated sets at a true +2 %, and 1,536 if none qualifies. The E2
units are the first N per collection by round-robin index (`units/e2.json` holds 1,536 a collection, so any smaller
N is a balanced prefix).

**Power rule applied (03:50, before any label was read; `results/power-sim.json`).**
- Pilot: the swap changes 61–88 % of FanBudget's games (personal 61 %, hajime 77 %, nia 81 %, idolroad 84 %,
  hif 88 %). Among those, the SD of the log ratio is 0.33–0.43, and the pooled family SD is 0.030.
- S1 pass rate at a true +2 %: 0.56 at N = 512, **0.84 at N = 1,024**, 0.93 at N = 1,536. At a true +1 % the rates
  are 0.09, 0.26 and 0.38; at 0 they are 0.005–0.01. Median half-width at 1,024: 1.4 %.
- **E2 uses N = 1,024 deals a collection: 5,120 deals, about 57 thread-hours, split over both machines.**
- E2 can reliably confirm a gain of about +2 % or more. A true +1 % gain would usually read "inconclusive".

**Ship bars.** 2.2 is recommended as FanBudget's proposer only if all hold:

| | Bar |
|---|---|
| S1 | E2 point ≥ +1.0 % and its 95 % lower bound > 0 |
| S2 | E2 on HIF ≥ −1.0 % (point) and no collection's point below −3.0 % |
| S3 | FanBudget's total CPU on the E2 games with 2.2 ≤ 1.05 × with 2.1 |
| S4 | E4 median latency ≤ 1.10 × 2.1's |
| S5 | E3 95 % lower bound > −3.0 % (2.2 alone is not clearly worse) |

**Readings fixed now** (`eval/verdict.py`, in this order of precedence; self-tested on six cases):
0. Validation stop (§5 step 2): do not ship; E2 is not run.
1. All five pass: ship (a recommendation; the swap is the user's).
2. E2's 95 % upper bound < +1.0 %: **do not ship, no useful gain** for this estimand on these families; this
   training recipe is closed.
3. S1 passes and any of S2–S5 fails: do not ship; report which bar failed.
4. Otherwise (S1 fails and the upper bound ≥ +1.0 %, whatever the point): **do not ship, inconclusive**; a larger
   confirmation on new deals is the user's call.
- One round: no retraining, recalibration or second candidate after E2 is read. Progress lines of the E2 run carry
  no scores; the scores are read once, by `eval/stats.py` and `eval/verdict.py`.

## 7. Audits (diagnostic, no bar; `pipeline/audit_labels.py`)

**A1: does R-best agree with FanBudget's own continuation?**
- Take 96 validation decisions with two or more legal moves (sha256 order of `uinet22:a1:{unit}:{i}`).
- Every legal move is played in 8 worlds independent of R's (the same 8 for every move). Frozen FanBudget then
  finishes the game with the bank it held after that decision in the source game: F labels.
- Reported:
  - how often R-best equals F-best;
  - R's mean regret under F;
  - recall2 of F-best for 2.1 and for 2.2.

**A2: do the gate's switches hold on new worlds?**
- Take 256 training decisions where the gate at Z = 1 replaces 2.1's choice g by the labels' best r (sha256 order).
- r and g are replayed in 16 new worlds with the same continuation.
- Reported: the share where r still leads g, the mean log difference, by collection and legal-move count.
- The gate tests the largest of several noisy means on the same 16 worlds, so its nominal z overstates confidence.
  A2 measures by how much.

Both run on the workstation while the Mac trains. If time runs out they are listed as not covered.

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
| E2: 2 × 5,120 FanBudget games (N = 1,024 a collection from the power rule) | ≈ 54 thread-hours |
| E3: 2 × 5,120 greedy games | ≈ 3 thread-hours |
| A1: 96 states × ~4.4 moves × 8 worlds × a FanBudget remainder; A2: 256 × 2 × 16 rollouts | ≈ 11 thread-hours |
| Power pilot (320 deals × 2 FanBudget games + 2 greedy), tests | ≈ 4 thread-hours |
| E2 at N = 1,536 instead of 512 (if the power rule asks) | + ≈ 54 thread-hours |
| **Workstation total** | **≈ 171 thread-hours, ≈ 9–10 h wall on 24 threads** |
| Training: 6 runs × 4 epochs × ≈40k decisions, Mac MPS | ≈ 1 h |
| GPU | none |

- Both stop rules are far off: labels 132 of 500 thread-hours, and the whole job under a day.
- The workstation's GPU stays with another GPU service (a TTS). It has no torch, and training a size-S fine-tune on the
  Mac is faster than installing one.
- Label units run in one pool of 24 workers on the workstation (CPUs 0,2,…,14 and 16–31), validation and eval-R
  first. The driver ends with a done-line. Each worker holds 1.0–1.8 GB; 51 GB are free.
- **Amendment (03:33, the user: run on the Mac and the workstation at once).** The
  Mac (M3 Max) runs the same unit list in reverse with 8 workers at nice 10, under caffeinate.
  - Each worker records a unit as started, with the time; `env/peer_sync.sh` shares done and started keys every 90 s,
    so neither machine starts a unit the other has taken.
  - A start older than 45 min counts as free; the longest pilot unit took about 6 min. A lid-closed Mac's
    unfinished units therefore return to the workstation. After its pass, each run sweeps until every unit is done
    here or by the peer, so the workstation reaches its done-line whether or not the Mac reports again (guard
    suggested by the coordinating session). The first Mac run, 10 units under the older claim code, is kept aside
    unmerged (`out/labels-mac-v1-unmerged`).
  - `pipeline/split_labels.py` merges by key (the workstation's row kept if both played a unit) and stops if any unit
    is missing.
  - The Mac reproduces the workstation exactly: on the two smoke units, the same scores, moves and q, with p21 within
    3.6e-7. A label costs 1.17× the CPU on a Mac core.
  - E2 can be split the same way (`play_eval.py --reverse --peer-file`); a pair's two games always run on one
    machine.

## 9. What this plan does not cover

- Fresh families outside HIF (§3). The hosted HIF core is not used at all; no hosted evaluation is made.
- Pinned pile positions (§2).
- Labels from FanBudget's own continuation at scale (A1 is a 96-state sample).
- Whether a larger label set would help further. A learning-curve check (the chosen setting retrained on half the
  training units, validation recall2 only) is reported without a bar.
- Lessons and non-exam phases: GKBench questions are exams only.

## 10. Astra review of this plan (gpt-6.2-astra, high, 2026-12-03) and what changed before any label

The review read only a redacted copy of this plan and the pipeline scripts: names from the group's tree were replaced
by descriptions. One finding came from that redaction itself: the literal `"<engine master tables>"` exists only in
the review copy, and the real code passes the engine's table path.

| Finding | Response |
|---|---|
| P0: a default launch would label 100 % with the 2.1 ensemble; resume by key alone can mix settings; a torn gzip member can hide later rows | `gen_r.py` and `play_eval.py` take every setting explicitly. They write `OUT.manifest.json` (unit, model, code and freeze hashes) and refuse a resume with other settings. Each row is one fsynced gzip member, and a torn tail is cut off before appending (`common.read_jsonl_gz(repair=True)`) |
| P0: the default `collect` domain; checks only within one file | `--domain` is required. `units/audit.py` checks every unit file against the split: hash, family membership, disjoint splits, no analysis or core family, and unique keys and (question, seed) pairs across all files. Result: 11,573 units pass. "Unseen" means unseen by 2.2's training and by FanBudget's design. 2.1 was trained on H.I.F loadouts of its own pools, and whether any of them match these families is not known |
| P0: is a world independent of the hidden state? Does labelling touch the true game? | `pipeline/fairness_test.py`, all four pass. T1: FanBudget's games with labelling on and off are identical on 3 units. T2: world k is the same for every move. T3: from the true game and from a world with a different pile and RNG (same screen), 2,000 worlds each give the same top-card distribution (χ² 8.97, 9 df), and the continuation's mean log score agrees (t 0.71). T4: the wrapped 2.1 equals the stock proposer exactly on 50 screens |
| P0: stock 2.1 against the wrapped proposer | Identity run (`units/identity.json`, 40 deals, wrapped 2.1 as "2.2", arm order counterbalanced, workers reused): 40 of 40 games identical in moves, scores, greedy games and FanBudget allocations. FanBudget reads its network only in `propose` (`fusion_policy.py` line 175); its root search is native, so the swap changes the proposer and nothing else |
| P0: analysis not frozen; no reading for some outcomes | `train/choose.py` (choice and T; an unreachable T is a stop), `eval/stats.py`, `eval/e1.py`, `eval/verdict.py` (exhaustive precedence, six self-test cases). The statistic recovered a planted +2.0 % on synthetic data. E2 prints no scores while it runs |
| P1: the bootstrap estimand; hajime has four families | The estimand is now stated. Sensitivity analyses: deals-only bootstrap, leave-one-family-out, family points |
| P1: power not shown | The power pilot and power rule (§6) set E2's size before E2 |
| P1: the gate's selection optimism | A2 (§7). The trainer's tie and zero-SE rules are as written: r is the first index at the best mean, and z = mean / max(SE, 1e-9). The commands, seeds and loss weights of every training run are recorded in `train/runs.md` |
| P1: equal mean entropy ≠ equal allocation | E2 is the whole swap. FanBudget's allocations are recorded per game, and the export check compares the top two and the neff band as well as the argmax |
| P1: E4 order and screens; E2 arm order | E4 uses frozen hash-chosen screens, 100 per collection, with a warm-up and ABBA order. E2 counterbalances arm order by unit hash |
| P1: narrower claims; A1 shares R's worlds and uses bank 0 | Claims are narrowed (§6). A1 uses independent worlds and the recorded bank |
| P2: p21 rounding; two-move screens | p21 is stored at full precision, with the chosen legal tuple and FanBudget's meta. recall2 is also reported on screens with three or more legal moves |

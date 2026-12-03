# Size pilot: S (5.35M) against M (27.4M) on cheap FanBudget-copy labels (2026-12-03, fixed before any label or score)

The user, after the HIF core round: whether a larger transformer of about 20M parameters would help, then to run this pilot as a size test, then commit and push it. My view going in (REPORT.md, HIFCORE.md): a larger proposer cannot lift FanBudget much,
because the fair ceiling there is about +2 % and the limit is the labels, not capacity. The open question is a fast
**standalone** player: FanBudget's search adds 14–15 % over either network alone. How much of that can a network
copy, and does a 27M network copy more than a 5M one? R labels (18 CPU-s a decision) are too dear to feed a larger
network. FanBudget's own moves cost about 0.64 CPU-s a decision.

Sizes are the group trainer's: S = d 256 × 6 layers × 8 heads (5.35M parameters, 2.1's member size), M = d 512 × 8 ×
8 (27.36M; the trainer has no 20M size, L is 89.6M).

## 1. Labels (`pipeline/gen_d.py`)

- **Units:** fresh deals of the training families of `split/split.json` (162 families), keys
  `uinet22:dcopy:<question>:<deal>`, 2,200 per collection (11,000), from `pipeline/make_units.py train
  hajime=2200,...  --domain dcopy` → `units/dcopy-train.json`. Validation: 120 per collection (600) of the validation
  families, `--domain dcopy-val` → `units/dcopy-val.json`. No evaluation or HIF core family is played for labels.
- **Play:** frozen FanBudget with the 2.1 proposer (one thread, fixed work, bank reset per game), as in gen_r.py and
  play_eval.py.
- **Recorded:** every decision with two or more legal moves: obs, FanBudget's move, 2.1's probabilities, FanBudget's
  meta; the game's final score. No world is drawn for a label and no label sees the deal.
- **Expected size and cost:** E2's FanBudget(2.1) games average 27.5 such decisions and 17.6 CPU-s a game, so about
  300k training decisions for ~54 thread-hours and 16k validation decisions for ~3. The run is split between the workstation
  (24 threads, forward) and the Mac (reverse) with peer files, as for the R labels. **Stop and report** if the label
  runs pass 150 thread-hours.

## 2. Targets

Converted to the trainer's format by `train/to_zst_d.py`: FanBudget's move gets q = [e^10], every other legal move
q = [e^9]. So A = 0 for the move and −1 for the rest; with τ = 0.01 the policy target is one-hot on FanBudget's move,
and the adv head learns 0 / −1. Value target: `final` (the game's final score). Everything else is the trainer's
defaults or the 2.2 runs' settings.

## 3. Training (workstation GPU; the TTS has been stopped since 12:17)

| arm | size | init | data | epochs, lr | seeds |
|---|---|---|---|---|---|
| S0-f{25,50,100} | S | scratch | `--train-frac` 0.25 / 0.5 / 1 (nested by hash) | 10, 3e-4 | 20261203 (f100: also 20261204) |
| M0-f{25,50,100} | M | scratch | same | 10, 3e-4 | same |
| S21 | S | 2.1's member G3a | 1 | 4, 1e-4 | 20261203 |

Common: `--obs v2 --batch 256 --wd 0.01 --tau 0.01 --w-adv 1.0 --w-val 0.5 --value-target final --val-frac 0
--save-epochs`, OneCycle (the trainer's). Nine runs, in parallel on the 5090.

## 4. Choice (validation families only, `train/choose_d.py`)

- **Metric:** top-1 agreement with FanBudget's move on the validation decisions. Ties go to the lower legal tuple, as in
  `ProposerNet.greedy`. The statistic is the mean over the five collections.
- **Per arm:** the epoch with the highest agreement; ties go to the earlier epoch.
- **References** on the same decisions: 2.1's ensemble and its member G3a.
- **Proposer pick:** the full-data arm (S0 ×2 seeds, M0 ×2 seeds, S21) with the highest agreement. Its temperature T
  is set by bisection in [0.05, 50] so its mean entropy on the validation screens equals 2.1's (train/choose.py's rule).
- This choice uses no game score.

## 5. Export and evaluation (the Mac and the workstation's CPUs)

- **ONNX (`train/build_d.py`):** a single network, exported like 2.2's members, then logit × 1/T. The proposer pick
  gets its own T; greedy play is unaffected by T.
- **Parity check:** against PyTorch on 500 validation screens. Worst |dp| < 2e-3, and argmax the same on ≥ 99 %.
- **Exported:** the five full-data arms at their chosen epochs.
- **G (greedy, `pipeline/play_greedy_d.py`):**
  - Deals: E2's units with rr < 512 (2,560 evaluation-family deals, 512 a collection).
  - Arms: every exported network alone, plus 2.1's ensemble alone (replayed).
  - Ledger check: the replayed 2.1 must equal E2's ledger on every deal. A mismatch stops the analysis.
  - Ledger references: E2's FanBudget(2.1) and 2.2-alone scores on the same deals.
- **H (HIF core greedy):** the same arms on HIFCORE.md's 480 practice deals, with that round's ledger for 2.1 alone
  and FanBudget(2.1).
- **F (FanBudget with the proposer pick):** E2's units with rr < 256 (1,280 deals) through `pipeline/play_eval.py`
  unchanged, with the pick's ONNX as the candidate. It replays FanBudget(2.1) and 2.1 alone on every deal, and those
  must equal E2's ledger on every deal.
- **L (latency):** E4's method (`pipeline/latency.py`, 2 threads) for S, M and 2.1's ensemble.

## 6. Statistics and readings (fixed now; one round)

- **Method:** eval/stats.py's hierarchical paired bootstrap (collections equal, families equal within; 20,000
  replicates, seed 20261203), on per-deal x = log max(1, B) − log max(1, A).
- **HIF core:** deal-equal as in HIFCORE.md.
- **P1, size (primary):** on G, M against S. Per deal, x = mean over the two seeds of log M − mean over the two seeds of
  log S.
  - **"M is worth it for a standalone player"** if the point is ≥ +2 % and the lower bound > 0.
  - **"No size gain at this label count"** if the upper bound is < +2 %.
  - Otherwise **inconclusive**.
- **P2, learning curve (diagnostic):** validation agreement by size and data fraction, with the seed spread at f100.
  - If M − S grows from f25 to f100, more labels favour M.
  - If it shrinks or is within the seed spread, they do not.
- **P3, the standalone player:** the best greedy network (picked by validation agreement, not by G) against 2.1 alone,
  on G and on H.
  - The **captured share** is mean x(net vs 2.1 alone) / mean x(FanBudget(2.1) vs 2.1 alone), on the same deals.
- **P4, the proposer (secondary):** F, FanBudget(pick) against FanBudget(2.1), with FanBudget's CPU ratio. The proposer
  reading needs the point ≥ +1 % and the lower bound > 0, as E2's S1.
- **P5:** median latency of S and M against 2.1's ensemble.
- **Rules:** no multiplicity correction; nothing is retrained, re-chosen or re-run after a G, H or F score is read.
  The results are reviewed by Fable 5.2 high (the user's choice while Astra is out until Dec 9).

## 7. Limits known now

- One label source: FanBudget's moves are its 2.1-proposed top 2–3 plus search, so the copy target is bounded by
  FanBudget and biased towards 2.1's own shortlist.
- Scratch S and M see about 300k decisions. 2.1 was trained on far more, so scratch networks may fall below 2.1 alone.
  The S21 arm and the learning curve show how much is label count.
- Two seeds only at full data; CUDA training is not bit-reproducible.
- Nothing is sent to gakumas.wiki; no weights are published (the archive pushes code and results only).

## 8. Amendments (before any pilot label or score was read)

- 15:20, after the chooser's smoke test: networks trained on one-hot targets can be sharper than [0.25, 4] can match
  to 2.1's entropy. The temperature bracket is now [0.05, 50], bisected on log T (§4).
- 15:20: F runs `play_eval.py` unchanged, so FanBudget(2.1) is replayed on all 1,280 deals instead of 32 (§5): twice
  the CPU (~12 thread-hours), and an equality check on every deal.
- Speed test on the validation labels (16,407 decisions, one epoch): S 5 s, M 6 s on the 5090, one CPU each. Ten
  epochs on the full labels are well within the plan.
- 17:44–17:46 (training, before any checkpoint was read): the nine runs at once ran out of the 5090's memory (M0-f50 at
  its first epoch; an M run holds ~12 GB, an S run ~6 GB). All runs were stopped and restarted from scratch with the
  same arms, arguments and seeds in lanes (`train/train_d_lanes.sh`: M one at a time, S two at a time), through
  `env/after_train_ws.sh` (the same choice step after). Scheduling only.

## 9. Erratum (22:55, after the results were read; the Fable review's P2-13)

- §8's header says "before any pilot label or score was read". It should read "before any G, H or F score was read".
  - The 15:12–15:20 chooser smoke test used 18 early validation decisions of the pilot's own labels, with a smoke
    network trained one epoch on 65 of its training decisions.
  - The speed test (committed 15:25) used the complete validation labels (16,407 decisions) for timing only.
  - The 17:44 amendment came after the labels.
  - No label content entered a choice. The bracket amendment had no effect: the pick's T = 2.32 lies inside the old
    [0.25, 4].
- Line 5's "the fair ceiling there is about +2 %" is PLAN.md's expected realistic proposer gain (0 to +2 % a game,
  from the fair-judge and headroom studies). It is not a measured ceiling, and HIFCORE.md does not state it.

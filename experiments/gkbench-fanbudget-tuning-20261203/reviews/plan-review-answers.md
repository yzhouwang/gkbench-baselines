# Answers to the plan review (Astra, gpt-6.2-astra high, 2026-12-03)

The review is in `plan-review-astra.md`. The design changes are PLAN.md's amendment 1 (A1–A11), committed before any
tuning game. The code is in commit 66f3e1c and the commits after it. Each finding below is marked **accepted**,
**accepted in part** or **not taken**, with what was done.

## P0

**1. A cache mismatch does not stop the study. Accepted (A1).**
- `CacheMismatch` now stops the run (`common.shared_passes`: FATAL, exit 3).
- Any other failed game makes the run exit 1.
- Every race and verdict loads rows through `fbtune/rows.py`. It refuses on:
  - an incomplete expected (setting, deal) set;
  - conflicting duplicates;
  - deal metadata that disagrees with the units file;
  - a bad line before a file's end.
- `stats.pairs` also refuses conflicting duplicates.

**2. The factorial can produce invalid or order-dependent players. Accepted (A2).**
- The count is fixed: 27 settings and the control.
- Composition is a union with no precedence: any parameter set to two values makes the cell invalid.
- `check_params` now rejects a sequential rule whose first look is at its cap.
- All 300 cross-group pairs and 1,770 triples were checked before S1 (`factorial-validity.json`):
  - 17 pairs are invalid, including the three cases the review named;
  - every invalid triple contains an invalid pair.
- The next-group rule is deterministic: levels best first, a level joins only if all its cells are valid, a group
  with none is skipped.

**3. The cache key identifies the call only within a fixed runtime. Accepted, and it found a real bug (A3).**
- **Runtime pins:**
  - the core, SDK and UINet runtime package are digested and pinned (identical on both machines);
  - each host's native kernel is pinned;
  - cache files carry a runtime stamp and refuse another;
  - cached runs must play one thread a game.
- **Owned table:** the reviewer was right that the supplied code could not show the arrays were private. They are
  not.
  - The UINet runtime's search memoises prior tables per process and hands every caller the same object.
  - In-place scaling would have contaminated every later search of a worker, the control's included.
  - It is fixed (`search.scaled_table`) and checked by `prior_probe.py`.
  - No tuning game had been played. Step 0 played only the control, which never scales.
- **The feature cache:** `feature_audit.py` checks, on every distinct live card met, that its feature equals its
  plain master row's. If so, a hit that skips filling the cache cannot change a later table.
- **Sequences:** the cache-sequence test of A3:
  - phases A (mixed, workstation), D (cold, Mac), B (every stored call recomputed in another history on the other
    machine, compared byte for byte) and C (all hits);
  - bars: score, moves and every logical counter equal; the control equal to `fan21`;
  - it includes prior-2 and prior-off before the control in one worker history.

## P1

**1. Default parity. Accepted (A4).**
- Step 0's full result was recorded after the bundle was made: 1,280 of 1,280 deals equal `fan21`.
- Thread counts are compared explicitly (timing games vs 1-thread games).
- Deadline parity is declared out of scope: no game in the study has a deadline.

**2. The projected worst step cannot certify the class. Accepted (A5).**
- The projection is dropped.
- CPU ratios come from the uncached 2-thread sample T.
- The worst step is the measured maximum over T and a common tail panel (each finalist's slowest deals, factorial
  cells included), with counts of steps over 8 s and 10 s.
- If 1- and 2-thread moves differ, the deployable thread count must be confirmed before shipping.

**3. The race can discard the class A winner. Accepted (A6).**
- Slots are reserved for class A candidates: 4 of 10 after S1, 2 of 5 after S2.
- The control is eligible at gain 0; an empty class falls back to the control.
- Ties go to the lower T CPU ratio, then the name.
- The 1-point switch compares unrounded gains.
- The cut is called a heuristic.
- Missed interactions are named as a known limit.

**4. What C1 and C2 support. Accepted in part (A7).**
- Added:
  - a fixed-question, seed-resampling interval for C1;
  - a question-clustered deal-equal interval for C2.
- The three registered arms are kept. The task fixed them, and they answer the stated contrasts.
- A tuning gain under 2.2, and the model-by-tuning interaction, are not claimed: they would need `control@2.2`.
- The power figures agree with the reviewer's (47 / 80 / 96 %). The report adds that they are conditional on the race
  keeping a good setting.

**5. The sequential rule can stop on evidence favouring the other move. Accepted (A8).**
- The per-group statistic is now in the estimator's own utility, so the sign of z is the sign of the choice.
- |z| ≥ 2 is called a heuristic.
- An early stop counts only when it saves a block.
- group-4 with seq is invalid (A2).
- The rule was changed before any game of it was played, except a one-deal smoke test of the new code.

**6. Prediction verdicts need fixed evidence and an inconclusive outcome. Accepted (A9).**
- 2a, 2b and 3 are judged on the fixed S1 panel by intervals, with an inconclusive outcome.
- 2a uses an equivalence rule inside ±1.5 %.
- Prediction 4:
  - simultaneous (Bonferroni) bounds;
  - the global setting is among the per-collection candidates;
  - the choice is frozen before C1, and the arm never ships;
  - "not tested" applies if there is no factorial or no confirmation.
- The original point verdicts are reported beside these.

## P2

**1. Labels. Accepted (A10).**
- est-logpair is relabelled as the log of the group mean (pair-smoothed), not per-world log utility.
- prior-off is described as removing the learned prior in favour of the core's built-in bias.
- The scale entries are verified by `prior_probe.py`.

**2. Allocation and sampling claims. Accepted (A10).**
- Unused final credit is recorded per game (`bank_end`) and reported.
- Duplicate group-4 orders are possible only when two or fewer cards remain after the prefix; worlds still differ in
  their random state.
- The claim that the shrinkage weight "cannot move a choice measurably" is withdrawn, as unmeasured.

**3. Confirmation uniqueness. Accepted (A10).** `check_confirm_units.py` checks that:
- (question, seed) is unique across C1 and C2, and against E2 and the HIF core round;
- C1's roster is exactly the 121 evaluation questions;
- the files' sha256 values are as registered.

It passes.

# Size pilot: results review by Fable 5.2 (high), 2026-12-03, in place of Astra (Codex quota out until Dec 9)

- **Setup:** read-only, on the redacted bundle of `reviews/make_bundle.py`: PILOT, PILOT_REPORT, RUNS, HIFCORE,
  REPORT; the pipeline, train, eval and env code of the pilot; `results/pilot/` with the per-deal CSVs. The reviewer's
  scripts are in `reviews/pilot-review-scripts/`.
- **Answers** follow each finding. The report was revised (PILOT_REPORT.md), PILOT.md got an erratum (§9), and
  RUNS.md logs the smoke and speed tests, the review and the zero-score replay.

## Overall (the reviewer's words)

"Every fixed reading stands (P1 'inconclusive', P2 'more labels do not favour M', P4 'no proposer upgrade'), and
every CSV-backed number reproduces. No P0." Its main point: the first draft turned an inconclusive, positive-leaning
P1 into "size is not what limits", and P1's +4.4 % rests partly on 8 zero scores at the log floor.

## What it recomputed (summary)

- **To the last digit, via eval/stats.py:**
  - P1, its per-seed and seed-vs-seed rows, and its collections;
  - all P3 cells on G and H, both captured shares;
  - P4, the CPU ratio, the 997 first differences (870 differ in final score);
  - P5 against latency-*.json;
  - P2 against choose.json: per-epoch table, chosen epochs, pick, gaps, spreads.
- **Two last-digit errors** in §3's table: +0.0011 → +0.0012 and 0.6422 → 0.6421. Both are fixed.
- **Replay checks hold in the CSVs:**
  - greedy21 equals its ledger on 2,560 of 2,560 G deals and 480 of 480 H deals;
  - F's fan21 and greedy21 equal theirs on 1,280 of 1,280;
  - F's pick equals G's S21 on all 1,280 shared keys;
  - the merge counts agree (778 + 513 = 1,280 + 11);
  - the ONNX sha prefixes match.
- **Protocol:**
  - choose_d.py reads only split, collection, obs and a, so no score enters the choice;
  - pilot_stats.py codes the P1 and P4 bars exactly as PILOT.md §6;
  - nothing in the record shows a choice, retrain or rerun after a score;
  - the eval code hashes equal the manifest's.
- **Robustness:** P1 without the zero deals, under other log floors, leaving out one family or one collection,
  deals-only, the cross pairings, on H, and seed noise on G and H; S21 leaving out one collection or one family;
  intervals for the captured share; P4 leaving out one collection. The figures now in PILOT_REPORT.md §2, §4 and §5
  are its numbers; I recomputed those marked ✓ there.

## Findings and answers

### P0

None.

### P1

1. **The headline overstates P1** ("size is not what limits", "no case for a 20M network"). P1 is inconclusive with
   a positive lean.
   - **Answer: agreed, reworded.**
   - The answer section now says the size effect is unresolved, about +3 % to +4 % and borderline, and small next to
     the effect of starting from 2.1. A scratch 27M network is not competitive.
   - It also says the pilot cannot rule on a larger network with 2.1-like pretraining or far more labels.
2. **The log-floor hits are undisclosed and they carry P1.**
   - **Answer: agreed, disclosed and checked.** The 8 zero scores (S arms only; 7 deals in hif AS-BSD63849 and hajime
     AS-EEMMKQ5W) replay to 0 with `pipeline/zero_check_d.py`.
   - They are real final scores: whole games of 13–19 decisions in which the scratch S network spends its stamina or
     never scores (§1).
   - P1 without them is +2.65 % [−0.60, +6.39] (recomputed). The floor variants and the leave-one-family-out range
     are in §2. Hajime's point is the one family, AS-EEMMKQ5W, at +63.3 %.
   - The fixed reading stays inconclusive.
3. **P2 has no power, and "shrinks" is noise.**
   - **Answer: agreed.** §3 now says P2 is uninformative about size in either direction and why. "Shrinks" is gone
     from the answer. §8 no longer gates the size question on this curve.
4. **§8's "A 20M proposer: no" is not tested, and the +2 % ceiling is mis-cited.**
   - **Answer: agreed.** §5 and §8 now say that only S21 was run as proposer.
   - The +2 % is PLAN.md's expected realistic proposer gain (0 to +2 % a game), not a measured ceiling. The citation
     is fixed in the report and in PILOT.md §9.
5. **S21's +5.5 % over 2.1 depends on idolroad.**
   - **Answer: agreed.** Added to the answer and §4:
     - +2.2 % [−0.3, +4.7] without idolroad;
     - −2.7 % [−6.4, +1.2] against 2.2 alone on H;
     - both fine-tunes lose about 5 points from E2's hif families to the HIF core.
   - "Level with 2.2" is now "not separated on E2, ±3 % not excluded". The answer says the standalone gain is not
     shown on the site's question set.
6. **§4's interpretation compares unlike things, and its premise is weak.**
   - **Answer: agreed.** §4 now gives the per-collection agreement-against-play table (recomputed from choose.json and
     the G CSV) and offers drift and worse copying as two candidate explanations.
   - §8 now puts two cheap diagnostics before any DAgger-style labels: G3a alone on G and H, and agreement on the
     network's own states.

### P2

7. **Wording of the second bar.** Fixed: "the lower bound is not above 0 and the upper bound is not below +2 %".
8. **"Below 2.1 alone on the site's benchmark set".** Fixed: the point is below, the interval reaches 0, and these are
   practice deals. Both captured shares now carry their intervals.
9. **P1's interval is conditional on four trained networks.** Stated in §2. H's opposite-sign S seed difference
   (−4.3 %) is in the table and in §10.
10. **"S21 adds nothing" is untested.** Now marked as an untested reading.
11. **The 0.39× was measured on S0-f100's ONNX, in one run.** Stated, with the range 0.36–0.39× and the whole-game
    CPU agreement. S21's latency was not measured; it has the same architecture.
12. **Label cost.** Now compared with the plan's 54 + 3 = 57 thread-hours at 0.64 s a decision (36 % over). The 14
    refused units are mentioned.
13. **The PILOT.md §8 header.**
    - Erratum added as PILOT.md §9: the header should say "before any G, H or F score".
    - The chooser smoke test (15:12–15:20, on 18 early validation decisions) and the speed test (before 15:25, on the
      complete validation labels, timing only) are now logged in RUNS.md.
    - The temperature bracket amendment had no effect: T = 2.32 lies inside [0.25, 4].
14. **Two last-digit cells.** Fixed.
15. **Hajime's weight.** The rule is kept. The leave-one-family-out and deals-only figures now stand beside P1 in §2,
    and §10 names the 4-cluster bootstrap's weakness.

## Not checkable from the bundle (the reviewer's list)

- Commit times, export parity, and the agreement of the 11 duplicates.
- G's per-arm CPU-hours, the label counts and the 80.6 thread-hours.
- Family disjointness (`split/split.json` was not in the bundle).

These rest on RUNS.md, the merge records and the local files. §10 of the report says so.

# Results review by Fable 5.2 (high), 2026-12-03, in place of Astra (Codex quota out until Dec 9)

Read-only, on the redacted bundle of `reviews/make_bundle.py` (REPORT, PLAN, RUNS, results, eval and pipeline code,
the per-deal E2 file). The reviewer's text, as returned:

**Overall: the "ship" verdict stands. No P0.** Every E2/E3 number reproduces exactly from the CSV, the verdict code
applies the fixed precedence correctly, and nothing was found chosen, tuned or re-read after E2 was read. The findings
are wording, caveats and traceability.

## What it recomputed

- E2/E3 points from `out/e2-final/e2-deals.csv` with its own code: E2 +1.487 %, E3 +6.088 %, all ten collection
  points equal `results/e2-stats.json` and REPORT.md.
- Rerunning `eval/stats.py`'s functions on the CSV (20,000 replicates, seed 20261203) reproduces every interval, the
  deals-only intervals, the leave-one-family-out values and all family points to the last digit.
- Bootstrap logic (`eval/stats.py:46-60`, `94-105`) matches PLAN §6. Its own two-stage bootstrap (4,000 replicates):
  E2 [+0.46, +2.55], E3 [+3.50, +9.00]; five other seeds put E2's lower bound at 0.425–0.444. Narrower alternatives:
  families-only [+0.81, +2.15], analytic family-level [+0.79, +2.19]; the reported interval is the widest.
- Robustness of S1: leave-one-collection-out E2 +1.26 to +1.91 %; winsorised at 1 %, +1.41 %; deal wins/losses
  1,793 / 1,507.
- S3: CPU sums 90,254.7 s and 90,400.6 s, ratio 1.0016; by collection 0.983–1.011; by arm order 1.0048 / 0.9984.
- CSV structure: 5,120 unique keys, 1,024 a collection, 81 families (4/7/10/11/49), no floor hits; arm order matches
  sha256(key) parity on 5,120 of 5,120 (2,604 / 2,516); the effect has the same sign in both order groups (E2 +1.57 %,
  +1.32 %).
- Verdict: `verdict.decide` on the three records returns reading 1, all bars true; nine edge cases follow PLAN §6's
  precedence (`eval/verdict.py:19-35`).
- Not recomputable from the bundle: E1, A1, A2, E4, the allocations and the choice table (checked only against the
  JSON records).

## P1

1. Traceability: no hash of `eval/stats.py`, `eval/verdict.py` or `train/choose.py` recorded at the freeze or the
   read; `e2-stats.json` stores neither its input's sha nor the code's; the scripts that made `e2-allocations.json`
   and `e2-deals.csv` are not in the bundle; nothing ties the CSV to the merged file (228f0aa3…). A gap in evidence,
   not a sign of change.
2. §2 Reading overstates E1 ("E1 measures exactly that"): E1 scores the move best under G3a's rollouts, which A1 finds
   is FanBudget's best in only 57 % of cases. E1 is a proxy.
3. "About four times" has no interval and leans on idolroad (+13.0 %; one family at +78 % over 93 deals): without
   idolroad E3 is +4.43 %. "Three to four times, not isolated." FanBudget beats greedy by +22.4 % with 2.1 and
   +17.1 % with 2.2.
4. A1 lacks a noise caveat: F-best is an argmax of 8-world means and R-best of 16-world means, so two noisy argmaxes
   disagree even when the true best is the same; the 5.0 % regret is biased upward; collections rest on 9–27
   decisions; 0.719 → 0.737 is about two decisions, and personal moves the other way (0.815 → 0.741).

## P2

5. "7 of 2,923 refused": the plan's train units are 2,930; 2,923 were kept.
6. RUNS.md says 22 zero-SE switches; the summary implies 23. REPORT's 8.5 % is collection-equal; pooled 9.0 %.
7. hif validation decisions 559 (3,710) in REPORT vs 557 (3,708) scored by `train/choose.py`, which drops decisions
   with no positive best mean; PLAN §5 does not say so. Cannot change the choice (shift ≤ 0.0007 vs a 0.0013 gap).
8. "Median first difference at decision 5": `first_diff` is 0-based (the sixth decision).
9. Rounding of half-way values not uniform (all within 0.005).
10. Half the labels "about +1.5 points": like for like (z1-e1) +1.33; best-of-8 +1.70.
11. "nia above zero on its own": lower bound +0.06 %, uncorrected for five looks; idolroad (+2.38 %, lower bound
    −0.28 %) omitted.
12. "Because the temperature held 2.2's entropy": causal and untested; neff rose 2.64 → 2.70, screens 9.7 → 10.1 %.
13. "The rest were noise": "holds" is itself a 16-world comparison.
14. "More labels would help only a little": one seed; differences about the size of validation noise.
15. "Fixed before any label was made": N = 1,024 was fixed at 03:50, after the label runs started (03:36, 03:42),
    before any label was read; PLAN.md §3's table still shows 512.
16. "Bit for bit" across machines is supported for a few label units only (three by score, count and q hash); the 18
    E2 deals played on both machines were not compared; the CSV has no machine column.
17. Missing deviations: the half-data check trained both Z; the Mac ran 11 label workers after 06:00; A1 shared six
    CPUs with E2 until 12:58; one E2 unit played in the 07:10 dry run with a smoke ONNX (not read); `merge_e2.py`
    written at 12:31, after E2 started; the 08:45–09:56 stop and restart of the Mac label run.
18. RUNS.md does not say whether the watchdog restarted E2 (`code_history` is empty).
19. Missing from Not covered: 2.1's own training exposure to these families; A2 by legal-move count (n = 3, 28, 225);
    E4 has no interval.
20. E1 is family-equal within a collection, the choice statistic decision-equal; both called "collection-equal".
21. `AS-283S67SS:10` listed only as "train"; all seven refused units are idolroad.

## Protocol: clean

E2's progress lines carry no scores (`pipeline/play_eval.py:119-126`); the merge prints counts. `env/after_e2.sh`
runs E4 before `stats.py`; stats and verdict ran once. `merge_e2.py` keeps the first run's row, requires equal
manifests, stops on extra, missing or refused-with-a-row deals. `train/choose.py:46-47` refuses non-validation units;
T and the export check use validation screens. E1, A1, A2 and the learning curve were read while E2 ran (diagnostics;
nothing followed from them). The only post-hoc change is the audit summary's median z, disclosed.

**Judgement:** the verdict "ship (reading 1, all five bars pass)" is correctly derived and faithfully reported; fix the
P1 wording and traceability items before the report is passed on.

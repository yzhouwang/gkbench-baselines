# Answers to the Astra results review, pass 2 (2026-12-04, 08:09–08:20 HKT)

The review: [results-review-pass2-astra.md](results-review-pass2-astra.md). It ran on Astra 6.2 at high effort,
read-only, on a redacted bundle of 70 files. The prompt is
[results-review-pass2-prompt.md](results-review-pass2-prompt.md). The review started at 08:05:48 and returned at
08:09.

It found no P0. It confirmed:
- the shipping verdict and predictions 1 and 4 on the unrounded fields;
- the bounds and the contrast sizes: 4,185 C1 pairs, 774 C2 pairs, 65 frozen pairs and 0 secondary pairs;
- that the selection survives the CPU-ratio fix;
- that no score chose a job or a cut.

Every finding is answered below. No number in a decision file changed, and no verdict changed. Commits are in this
repo.

## P1

1. **Qualify "0 processes left everywhere."** Done in REPORT §9 and in RUNS 08:00 (answer appended there).
   - What is now stated: on the three machines, `stop_stage.sh` counted every live member of each pool's process
     group, and 0 were left.
   - On Colab, `colab.sh kill` counted processes running `play.py` (0 on each runtime). It did not inspect group
     members.
   - Every block that has confirmation rows had logged DONE before the stop, and the two blocks that never started
     have no rows.
   - Not changed: `colab.sh` itself. The stop is over, and editing the script now would not change what was
     observed. The fix (count every live member of each recorded group and propagate a failure) is listed as a
     follow-up for any future run.
2. **The seven games after 08:00.** Listed in `results/confirm/after-0800.txt`, with host, log time, job key, rr, set,
   and whether each lies inside the prefix. All seven are C1 at rr 842–861, against the C1 bound of rr < 837, so all
   are outside it. REPORT §9 cites the file and says the analysis has no time filter.
3. **What set the prefix; the missing incidents; C2 coverage.**
   - "Score-blind" stays. REPORT §9 now also names what did set each roster's reach: runtime and scheduling events.
   - §9 now covers:
     - the 07:14 `colab.sh fetch` that restored fbt3-b7's dead reservation, after which the restarted Mac pool
       skipped 241 jobs of the hole;
     - fbt1-b9, the second block that never started;
     - the release of both dead blocks with `colab.sh release`;
     - the Mac pool's second restart;
     - the [7600:8000] hole complete at 07:33;
     - fbt1-b10 verified running.
   - The second rebalance's script and JSON (`fbtune/replan2_confirm.py`, `results/confirm/replan-0712.json`) were
     committed in 2068bf1; they were left out of the bundle only. §9 now names them.
   - The summary now gives C2's coverage: 54 questions with 7 deals and 66 with 6, as in `coverage.c2_deals_a_question`.
4. **UINet comparators, attribution, wording, and the winner's curse.**
   - The summary now says:
     - +3.78 % is tuned@2.2 against control@2.1;
     - +1.25 % is tuned@2.2 against tuned@2.1;
     - there was no control@2.2 arm, so the tuning gain under 2.2 is not measured.
   - §4 names UINet 2.1 as the comparator of the +1.25 %; its table already labels the +3.78 % row "vs control",
     and the model-contrasts note further down says that a control@2.2 arm was not played.
   - Attribution: in the summary and §3, "most of the gain is ord-32's" is now limited to the tuning deals, and the
     report states that the confirmation tested the combined setting only.
   - Wording: "doubles every world schedule" now reads "doubles the ordinary and rich world counts and the bank
     income". §6 says `low_block` is the sequential rule's block size (2 blocks of 8), still capped at 16 worlds a
     candidate.
   - §4 now reports only that the confirmation's estimate is above the tuning estimate, and the winner's-curse
     inference is dropped.
5. **Timing tails.** REPORT §3 now gives the mean, p99, maximum and steps over 8 s and 10 s, from
   `results/timing-v2/timing-v2.json`:
   - final: 0.92 / 4.83 / 6.48 s, with none over either bound in 2,363 decisions;
   - control: 0.52 / 2.38 / 3.85 s;
   - ord-32: 1.03 / 5.05 / 6.82 s;
   - income-40: 0.62 / 3.84 / 7.69 s;
   - only trans-20000 (3 over 8 s and 2 over 10 s, of 1,748) and trans-40000 (8 and 4, of 1,718) exceed a bound.

## P2

1. **The prefix reader.**
   - Fixed: `colab_claims.row_keys(..., failed=False)` now takes its keys from `rows.read_members`, the same complete
     gzip members that `rows.load` reads. A torn trailer can no longer lend a key.
   - `env/next.sh` now takes `CONFIRM_OUT`, so the rerun could write to its own file.
   - The rerun (`CONFIRM_OUT=out/confirm/confirm-rerun-p2.json env/next.sh confirm`) produced a decision file
     identical to `results/confirm/confirm.json`, with the same bounds, contrasts and verdicts.
2. **Rounding once.**
   - ord-8 now reads −4.89 % in the S1 table and in the prose of §3 (`point_log` −4.885405 %).
   - 2a, 2b and 3: `results/report/predictions-2-3.json` stores the bounds to 0.001 points. The closest any of them
     comes to its threshold is 0.702 points: 2b's upper end, −2.298, against −3. Rounding moves a value by at most
     0.0005, so it cannot change a verdict. The three stay inconclusive, inconclusive and fails, as the review says.
   - The predictions code is unchanged, so the file stays the code's output.
3. **The review record.** `{{results_review}}` in REPORT §8 now links both passes and both answer files.

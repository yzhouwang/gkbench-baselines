# Answers to the Astra results review, pass 1 (2026-12-04, 05:31–06:05 HKT)

The review: [results-review-pass1-astra.md](results-review-pass1-astra.md) (Astra 6.2 high, read-only, on the redacted
bundle; prompt [results-review-pass1-prompt.md](results-review-pass1-prompt.md)). It reproduced the race, the four
continuers, the full ten, the factorial cell, both job lists, the 1.23-point switch to class B and the verdicts on
predictions 2a, 2b and 3. Every finding below was handled before the 08:00 hard stop, so the confirmation's analysis
runs on the fixed code. Commits are in this repo.

## P0

1. **CPU ratio denominator** (timing.py used total over total; §8 says mean over mean). Fixed in 1ee9202. Re-run on
   T, the panel and the cell's T games: the cell ×1.737 (was 1.746), ord-32 ×1.986, income-40 ×1.195, prior-off
   ×1.204; largest change 0.026. Re-running `race.py after-s1`, `after-s1-capped` and `final.py` with it gives the
   same behind list, class A candidates, continuers, winners, final and per-collection choices
   (`results/timing-v2/`). The decision files stay as made; the report's tables show the corrected ratios.
2. **Rounding before a comparison.** Fixed in 1cef417: `stats.exact()` gives unrounded percentages, and worth
   shipping, prediction 1 and prediction 4 compare those (`confirm.py`). `pct()` is for display only.

## P1

1. **Which rows existed at 08:00.** Fixed in b002cd9, with the hard-stop runner replaced before 08:00:
   - `env/stop_stage.sh` exits 1 if a group holding the Claude app was skipped or any process is left. It counts
     play.py of the stage and anything left in a stopped group, since the pool's spawn workers carry no play.py in
     their command line. It prints one `ROWS` line per rows file: bytes, sha256 and the last log line.
   - `env/colab.sh kill` also sweeps any play.py left on the runtime, counts what is left in each block's group,
     and prints the same `ROWS` lines.
   - The runner stops every machine and runtime at once, ends the peer sync, and collects. It then reconciles every
     collected copy against its `ROWS` line by bytes and sha256, and logs all of it to `out/confirm/hard-stop.log`.
   - A row's time is its log line's. Pass 2 reports, per host, how many games finished between 08:00:00 and that
     host's kill.
2. **Prefix from successful rows.** Fixed in 1cef417:
   - `stages.prefix(..., rows_only=True)` no longer counts `.failed` keys.
   - `rows.read_strict` drops a torn last gzip member and refuses one mid-file.
   - The frozen check is cut where frozen and control both have rows. A secondary arm is cut where it and the final
     both have rows on its collection.
   - All bounds and their n are printed.
   - Dry run on fake rows of the real list, with a missing final@22 row at rr 2 and a `.failed` key at rr 500: the
     C1 bounds were 2 and 500, and the frozen bound stayed 13.
3. **Score-blind, not "unbiased for the full roster".** The report will say the cut is score-blind and fixed by
   the list's order and the clock. `confirm.json` now records coverage (C1 deals a collection; C2 deals a question,
   min and max), and the report shows it beside each bound, including C2's incomplete cycle.
4. **Replicate counts and A9 output.**
   - The C1 seed interval now uses the registered 20,000 replicates.
   - The final table's intervals are `final.py`'s 4,000, now stated in the report; `results/final/split-half.json`
     gives the finalists at 20,000.
   - Prediction 4 now writes its point-only verdict and the exactly-zero collections.
   - The report prints all three contrasts by collection, the 2.2 ones included.
5. **Thread parity.** Measured with T, the panel and the cell's T games against the one-thread S1+S2 rows: every
   setting, 0 of 65 games (81 for the finalists) differ in moves. The report's contention sentence is qualified: the
   cell's T games ran later, and 15 of the 16 panel deals come from one question.
6. **Parity and incident claims narrowed** (f35b2da):
   - The control's `fan21` bar is now separate from cross-machine agreement of any setting.
   - The 59 pre-snapshot Mac rows are named.
   - A12 is listed as a change of two acceptance bars after their data were seen.
   - "None changed a row" became: no game's score or moves changed; duplicates and zombies cost time and so moved
     the cut.
7. **Split halves and attribution.** `fbtune/split_half.py` writes `results/final/split-half.json`: each finalist
   on rr < 256, rr 256–511 and rr < 512 at 20,000 replicates, and the paired contrasts of the cell against ord-32
   and against low-seq-z2. The report's attribution sentence rests on those contrasts.

## P2

1. **Rounding:** income-40 +0.63 % and the cell −0.22 % on the personal collection, in RUNS and the report.
2. **A10 allocation:** `fbtune/allocation.py` gives world-actions a game and credit left on S1's rows. ord-12
   spends 0.96 × and leaves 58.8 (97 % of games); income-40 spends 1.22 × and leaves 67.2 (97 %); the control
   leaves 29.1 (82 %). The table is in the report.
3. **Continuation order:** S3 is now played before the third factorial level is chosen from its table, and the
   cells are played before `final.py` on 5,120 deals.
4. **Bundle hashes.** On the original files every pin holds: E2 614fac66, C1 bacd56b3, C2 21f2b2bc, and both
   lists' own sha256. The bundle's C1 and E2 differ only because the redaction rewrites the personal collection's
   name, which appears 1,024 times in C1 and 1,537 in E2; C2 has none, which is why it verified.

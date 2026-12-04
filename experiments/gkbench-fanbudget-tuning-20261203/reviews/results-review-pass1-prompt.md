**Pass 1 of 2 (written 2026-12-04 05:35 HKT).** The confirmation is still being played; its hard stop is 08:00.
REPORT.md therefore has placeholders (`{{…}}`) for the confirmation's tables, predictions 1 and 4, the CPU used and
the hard stop; stages/confirm.jobs.json is the list being played. Review everything else now, including the code that
will produce the confirmation's numbers (confirm.py, stages.py prefix, rows.py, stats.py) and the hard-stop modules
(env/stop_stage.sh, env/colab.sh kill). A second pass will give you the confirmation's decision file and the finished
report. Questions about numbers that do not exist yet: answer for the code path instead.

You are reviewing, read-only, the results of a hyperparameter-tuning study whose plan you reviewed before its first
tuning game (your plan review and our answers are in reviews/). The files in this directory are a redacted copy:
placeholders in angle brackets stand for private names, paths and machines; treat them as opaque and do not ask
about them.

Context. FanBudget is a screen-only player of a card game's exams: a neural net proposes moves and native search
scores the top two on sampled decks, with an entropy rule that spends search where decisions are hard. The study
(PLAN.md, with amendment 1 answering your plan review, and A12–A15) tuned its hand-set constants with paired local
games against the recorded frozen player on 5,120 practice deals (E2), then confirmed the one chosen setting once on
untouched deals: C1 (new seeds of the tuning questions) and C2 (another question set, the HIF core), with arms
control, final (UINet 2.1), final@22 (UINet 2.2), a frozen-class check and per-collection secondary arms.
Amendment A15 capped the run at 09:00 at the user's request: four settings (two reserved for class A) and one
factorial cell continued from the screen S1 to S2, the final was chosen on 2,560 deals, and the confirmation had a
hard stop with a complete-prefix analysis. RUNS.md is the log; REPORT.md is the report under review; out/ holds the
decision files each step wrote (race tables, factorial choice, timing classes, final choice, confirmation).

Please answer, citing file:line or the JSON key:
1. Rules as registered: were A6 (racing, class-A reserve), A2/A15 (factorial cell), the final-setting rule with the
   two CPU classes, A7 (confirmation intervals), A9 (prediction verdicts) and A15 (cap, hard stop, prefix) applied as
   written? Compare the code (fbtune/race.py, factorial.py, final.py, confirm.py, stages.py) and the decision files
   with PLAN.md. Name any step where the outcome depended on a choice made after seeing data.
2. Selection and leakage: can any tuning information reach the confirmation (deal overlap, cache reuse, the final
   chosen on 2,560 deals, the secondary arms chosen per collection on tuning deals)? Is the complete-prefix cut
   (largest rr below which every main-arm job has its row) unbiased given how rr was assigned (units files) and the
   order jobs were played (stages.py make-confirm)?
3. Statistics: are the reported intervals the registered ones (E2 weighting, hierarchical paired bootstrap, seed
   interval, C2's three variants)? Is "worth shipping" (point >= +1 % and lower end > 0 on C1) evaluated correctly?
4. Timing classes: the final's class rests on T (65 deals, 2 threads) plus the tail panel; the factorial cell's CPU
   ratio comes from its own T games against T's control rows. Is the class assignment sound, and is any finalist's
   worst step close enough to 8 s that the class is fragile?
5. Predictions: is each verdict in REPORT.md what A9's rule gives on the reported interval?
6. Incidents in RUNS.md (code edits while pools ran, the cache fix, machine parity, the Colab zombie processes, the
   hard stop): could any of them change a reported number or verdict?
7. REPORT.md: any claim the decision files do not support, or any number that differs from them?

Format: "### P0 — wrong result or verdict", "### P1 — should fix in the report", "### P2 — minor", each finding with
the file and line (or JSON key) and a concrete fix. Be specific and brief; do not restate the report.

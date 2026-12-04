You are reviewing, read-only, a pre-registration addendum and the script that will analyse it, before any game it
covers has been played. The files are a redacted bundle of a small research repository on a game-playing search
algorithm (FanBudget) and cheaper or stronger variants of it ("arms"), compared in paired games against a "tuned
setting" and a "control". Everything you need is in this folder; do not look elsewhere on the disk.

Read PILOT.md (the pilot's plan and its addenda; addendum 8 is the last), frontier/c2_read.py (addendum 8's reader),
fbtune/confirm.py (its `contrast_c2`, reused), fbtune/stats.py and fbtune/rows.py (statistics and the row loader),
frontier/results/c2-read-test.txt (the reader's test on relabelled rows), and RUNS.md (the run log, for what has been
read so far and the parity checks between code versions). The stage lists stages/pilot-c2-*.jobs.json are the games
addendum 8 would play.

Questions:

1. Validity. Addendum 8 pairs each arm's new C2 games with stored C2 rows of the tuned setting and the control that
   an earlier stage (the confirmation) played with earlier code. Is that a valid paired comparison here (look at
   what RUNS.md says about parity between the code versions and how the C1 reads already do the same)? Anything
   that would make a C2 verdict misleading?
2. The reader. Does frontier/c2_read.py compute what addendum 8 says: the rows it loads, the completeness check and
   the stop rule, the contrasts and pairs, the verdict rule (on unrounded values; "held", "not contradicted",
   "reversed"), the C1 bars? Any bug, edge case or mismatch with the addendum? Cite file:line.
3. The steps. Are the order, the conditions (N5's second half only if its interim point against arm A is at least
   -1.0 %; N5 on C2 only if its last C1 point against the tuned setting is at least +4.0 %) and the budget rule
   (790 workstation-equivalent CPU-hours, projected costs) well defined, checkable from the files, and free of
   choices that depend on outcomes not yet seen in a way that would bias a read? Note what has been read already
   (RUNS.md) and what has not.
4. Interpretation. With six arms on 774 deals, is the verdict rule sensible (multiplicity, the width of the
   interval, C2's 6 or 7 deals a question, the deal-equal against the family-equal weighting)? Would you change the
   rule before any game, and how?

Report findings as P0 (would make a read wrong or the registration invalid), P1 (should be fixed before the games),
P2 (worth noting), each with the file and line and a concrete fix. Say plainly if you find none of a kind. Be brief.

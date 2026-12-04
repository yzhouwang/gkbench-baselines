# Answers to the pre-game review of addendum 8 (Astra 6.2, high; 2026-12-04 19:40)

The review is `addendum8-review-astra.md`. It was asked for after addendum 8 was registered (a989f0a, 19:39) and
before any C2 game of the pilot's arms. Every answer below was made before any C2 game and before any of the reads
named in the addendum's title. It went into PILOT.md as addendum 8, part 5 (443e099, 19:47) and into
`frontier/cpu_tally.py` and `frontier/c2_read.py`. No finding is disputed. "The addendum" is PILOT.md's addendum 8.

## P0

None. The review found the stored-row pairing valid: the same 774 keys in all six stage lists, each arm on its C1
snapshot, and the loader checks deal metadata. The parity evidence covers score, moves and logical work across
machines. Nothing changed for this.

## P1

1. **Make the 790-hour decision reproducible.** Accepted (part 5, first bullet).
   - One tool decides: `frontier/cpu_tally.py`. Its constants are frozen in the file.
   - The opening balance is 420.0: the tuning study's 399.8 plus 20.2 allowed for the frontier's analysis runs
     before the pilot, which have no row-level record. The review's 399.8-against-420 gap is that allowance, now
     written down.
   - Rows are the Mac's copies after `env/fetch_rows.sh`, converted by the tally's machine factors.
   - The projection prices only the games still to play: queued jobs with no row on the Mac × the arm's CPU ratio
     × h (× 1.34 on C2). Played games are in the tally and nowhere else, so nothing is counted twice.
   - Step 1 is one admission decision for its four arms.
   - 790 is a ceiling. The tally and projection run again at every read and every admission. If they pass 790,
     the last admitted step's unstarted items leave the queues, and it is read on its complete prefix as a
     resource stop.
   - Every tally and decision is in RUNS.md: 19:46–19:48 (676.0; step 1 admitted at 755.6) and 20:11–20:13
     (689.3; steps 2 and 3 admitted at 781.4; step 4 waits for N5's final read and a fresh tally).
2. **Close the stopped-read loophole.** Accepted (part 5, second bullet). `c2_read.py`:
   - reads `frontier/results/reads.log`, and an arm that already has a C2 verdict gets none again; a later read
     that names it computes only its pairs with the new arms (`read_before()`, `new`);
   - refuses a run where every named arm has already been read;
   - requires 20,000 resamples unless `--test`; a test is labelled so and is not logged;
   - treats a prefix of 0 as no read;
   - accepts a bound below 774 only with `--stop REASON`, and only as the largest prefix every named arm is
     complete to.

   Re-tested after the change with a second read of an arm (refused) and 2,000 resamples outside a test (refused).
   The output is in `frontier/results/c2-read-test.txt`.

## P2

1. **Labels.** Accepted (part 5, third bullet).
   - The verdict is on the deal-equal point and the questions-then-deals interval: **held** if the lower end is
     above 0, **reversed** if the upper end is below 0, **inconclusive** otherwise. This replaces "not
     contradicted" and "reversed if the point is 0 or below".
   - Whether the point meets the arm's C1 bar is reported apart from the label, so a cheap arm that meets a
     negative bar is not called a success.
   - **N3 is the one confirmatory arm**, named before play. The other five are exploratory, every interval is
     nominal, and no claim is made that some arm of the six wins.
   - The family-equal point and interval are printed beside the verdict, not used for it.
2. **Bootstrap order and duplicate costs.** Accepted (part 5, fourth bullet).
   - The reader sorts the pairs by unit, then setting, before resampling. A fixed seed now gives the same interval
     whatever the rows files' order; a shuffled rows file gave the same intervals in the re-test.
   - `same_costs()` refuses duplicate rows of a (setting, unit) that differ in score, moves, world-actions or
     kernel searches, so the exact logical costs it prints are well defined.

## What the review confirmed as written

The reader loads the designated sources, refuses missing reference or arm rows, computes the three registered
summaries, both reference contrasts and the four oriented pairs, and uses unrounded values with inclusive `>=` for
the six C1 bars.

The sequence matches the addendum: N3, S2, A, N4 on C2; then N5's second C1 half if its interim against A is at
least -1.0 %; then B on C2; then N5 on C2 if its last C1 point against the tuned setting is at least +4.0 %. A failed
score gate skips its item; a failed budget gate ends the sequence.

The review notes that the N5 gates select on C1 and can favour its reported C1 result, but neither uses an unseen C2
outcome. That stands: N5's C1 final will be reported as the second half of a run continued on its interim's
strength, beside the interim.

# Answers to the pre-read review (Astra 6.2, high; 2026-12-04 13:02)

The review is `frontier-review-pass1-astra.md`. It was asked for while the pilot's arms were running and before any
pilot score was read; every answer below was also made before any read (commit f52cb8e and the one after it). No
finding is disputed. "Addendum 3" is PILOT.md's; "the memo" is FRONTIER.md.

## P0

1. **A partial read could pass as final.** Accepted. `frontier/pilot_read2.py` is rewritten: the bound is a required
   argument and must be 418 or 837; `--arms` is required; every named arm must be complete to the bound or the
   reader exits having printed only each arm's complete prefix; another bound needs `--stop REASON`, must be the
   largest prefix all named arms are complete to, and is labelled "stopped"; the selective arm's rr >= 20 contrasts
   are printed beside its all-deal ones; every read is appended to `frontier/results/reads.log`. Tested without
   reading a pilot score, on the stored rows of the control and the tuned setting relabelled as the arms: the
   known contrast comes out (relabelled control against tuned -3.36 %, the reverse of the stored +3.48 % on
   rr < 418), identical arms give exactly 0, and the four refusals fire (an arm short of the bound, a bound of 300
   without a reason, a stop below the largest prefix, a stop at a registered bound).
2. **P-shape's formula.** Accepted. Now on the log scale from unrounded collection means: the share is
   m_idolroad / sum(m_c); both clauses are tested (share above 0.5 with a positive sum; hajime strictly the
   smallest); a sum at or below zero gives "no gain to apportion"; it covers A and B and holds only if it holds for
   both (addendum 3, item 3).
3. **Cost gates.** Accepted. Each of P-A, P-B, P-R1, P-R2 now carries the timing panel's unrounded CPU ratio, its
   interval and a cost verdict, and "holds" needs both parts ("dominates" for B too). The panel must be complete
   (`rows.load` refuses otherwise) and free of cache hits. The rule (met at the point; the reader says when the
   upper end is above the bound) was written with the timing results known, so addendum 3 prints both readings:
   they differ only for P-R1 (0.631 [0.599, 0.669] against 0.65). P-R2's cost bound is missed either way
   (0.806 [0.753, 0.860] against 0.75), so P-R2 fails whatever its score.

## P1

1. **A plan can outlive its game; the screen check.** Accepted, audited, and fixed for later arms.
   - Audit (`frontier/reuse_audit.py`, score-blind: it replays recorded moves through the referee, no search): in
     2,106 games no recorded move was played at a game's first decision. A leftover was present at 78 % of first
     decisions but it was the empty record with its reason. 60 of 21,606 reused moves (0.28 %) had their previous
     decision in an earlier turn, 59 of them on piles of at most three cards (the draw was determined); 2,737
     (12.7 %) followed a change of the pile's size inside the turn, three quarters of them a card added to the pile.
   - What stays true of the arms as played: the test is against the screen predicted from the decision's own
     scrubbed world, not the screen recorded at the search's node, and an "agreed" step (8.7 % of reused moves) can
     cross a draw on fewer matching worlds than it reports. Addendum 3, item 7 says so.
   - Fix: the record is cleared at every game from the selective arm's stage on; `reuse_strict` (off in the five
     arms) keeps the node's screen through `merge()`, requires it to equal the game's screen, and ends an agreed
     run at a draw or a turn boundary. The audit is repeated on the complete rows at the final read.
2. **Two selective rules.** Accepted. The arm's rule is by rank, and addendum 3 (item 5) and the memo now say so.
   On the shadow run's 100 deals no rich-path decision separates the two rules (0 decisions; rich decisions are
   1.75 % of the tuned setting's decisions on C1). No membership version is defined; it would be a new arm.
3. **The independence statement.** Accepted. The memo's "one sample" paragraph is replaced by what C1 had already
   carried at each registration (the anchor, the timing samples' counters, the shadow figures behind P-R0, the
   probe that chose the selective rule), the five arms and their shared reference, the one interim look, the
   nominal intervals, both selective samples, and the remark that the interim half is the half where the stored
   tuned rows did better. Section 3 now says the emulated rules are the survivors of several hundred tried.
4. **The shadow table's CPU shares.** Accepted: the column was wrong. It used the shadow rows' own CPU, which
   includes the probes' searches. `frontier/shadow_table.py` regenerates the table with one denominator (the tuned
   setting's decision CPU on the same deals), the 16-world filter throughout, rank and menu membership explicit:
   20.1 / 9.5 / 5.7 % (sum 35.4 %); settled by comparison 72 %, unanimous 21 %, agreed 7 %. The selective rule
   reuses decisions worth 25.9 % of the tuned setting's CPU, not 31.0 %. Addendum 3 (item 8) carries the
   correction and what it does to P-R3's cost expectation (about 0.74, not 0.69; the bound of 0.73 is unchanged).
   Parity is now checked on world-actions of every decision (2,705 of 2,705) and kernel searches of every game
   (100 of 100) against the timing rows of the same deals.
5. **Mean advantage, not frequency.** Accepted. The table now gives wins, ties and losses and a standard error
   from resampling deals; the memo calls the splits exploratory, drops "right more often than not" and "the better
   judge", and marks the explanation of the second-move result as untested. "+0.9 % a game" is given as the sum of
   a game's probe differences, +0.94 % (se 0.68).
6. **The vote log.** Accepted. The memo keeps the counts with their denominators, says what they do not price, and
   no longer draws a score-for-CPU conclusion; the 11 % margin is given as conditional on the less-voted move
   winning in the 50 to 60 % bin. The "two orders of one plan" figure is withdrawn: it compared hand positions.
   The transplant probe now counts by card identity (section 6.5).
7. **The 58 %.** Accepted. `frontier/luck_read.py` adds intervals by resampling deals and the comparison actually
   made: luck is 0.58 [0.46, 0.68] of the variance of one world's difference and 0.58 [0.40, 0.70] of the variance
   of the decision's mean difference (measured over seeds, so the reconciling step's coupling is inside it; 32
   times the luck variance of the mean is 0.99 [0.73, 1.22] of one world's). The 62 failed offset searches and
   their treatment are stated. 1.4 to 1.9 times the worlds and +1.2 % are labelled projections.
8. **The worst step.** Accepted. Section 7 now gives the observed one-thread process-CPU figures as such, with
   counts over 8 and 10 CPU-s for every arm of both samples, says the study's two-thread protocol was not repeated
   and the class is open, and compares A's 96 world-actions with the tuned setting's early ordinary decisions
   (64) and its rich ones (192, later in a game, 4.1 s at most). Section 1 labels 1.74 (CPU a decision, two
   threads, E2) and 2.10 (CPU a game, one thread, C1; 2.08 a decision). Section 7's table marks every cost as
   measured, emulated or projected.
9. **Projections read as observations.** Accepted. The memo marks the 64-world step as emulated, "B with reuse at
   half the CPU" as a projection with no game, the luck lever's size as a projection, and says that C1's +2.50 %
   tested the combined tuned setting; section 3 says the stored scores of a state were reconciled over all its
   worlds together.

## P2

1. **Interpretation frozen.** Addendum 3, item 4: which lines are verdicts, which are point-based gates, which are
   descriptive; thresholds for "as often as predicted" (6 %), "rarely" (3 %), "clearly below" (both intervals
   wholly below zero); P-R2's condition explains its size only; transfer from unrounded values with its divisors.
   The reader labels the non-screen path "searched", not "race".
2. **Three numbers.** Corrected in the memo: the race without a prior is +0.073 at 0.64 x (and +0.110 at 0.71 x with
   one more look); the loss formula gives 0.40 / 0.24 / 0.13 % and the memo's 0.31 / 0.19 / 0.10 are those times the
   component's weight of 0.79, now said. PILOT.md line 17's "changes no figure below" is too strong: fitting on the
   opposite half keeps the two headline points and moves the intervals and some collection figures in the third
   decimal (`frontier/results/pilot-predict.txt`); noted here, the registered text is left as it was.
3. **Equivalence claims.** Narrowed in section 3 to what the test covers.

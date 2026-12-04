# Answers to the final outside review of FRONTIER.md (pass 2)

Review: `reviews/frontier-review-pass2-astra.md` (gpt-6.2-astra, reasoning high, read-only, on a redacted bundle of
87 files; 23:30:57 to 23:35:36 on 12-04). Prompt: `reviews/frontier-review-pass2-prompt.md`. Two P0, six P1 and three
P2 findings. No verdict changes. Each finding was checked against the code, the read files or the timing extracts
before the memo was changed.
The memo's changes are one commit, which follows this file. The chart's caption and hover text changed with them;
its points did not.

## P0

**1. "Survives both sets" overstates C2 (S2, B, N5).** Accepted. S2's C2 interval [-2.95, +4.09] admits a loss
larger than its -1.5 % bar, and its CPU is C1's. The Summary now says that S2 gained score at lower measured CPU on
C1. It says that C2 does not establish that S2 keeps the tuned setting's score, so S2 stays a candidate to confirm.
"The frontier move that survives both sets" is now "what the two sets leave as candidates", and §1's "the movement
that both sets allow" is now "leave open", with the 3.4-point width stated. The C2 section now gives S2's
interval against the control, +3.81 % [+0.06, +7.76] (from `out/frontier/c2read-s2.txt`).

**2. The frontier's membership (R1, the dominated designs).** Accepted. Checked on the unrounded points
(`out/frontier/pilot-read-837-*.json`, `c2-read-*.json`):
- C1, cheapest first: N4 (0.331, 1.846), S2 (0.456, 2.162), N3 (0.472, 3.6326), R2 (0.807, 4.133), N5 (0.848,
  4.709) and A (1.046, 4.879). S1's point, 3.6319, is 0.0007 below N3's at more CPU.
- C2, at C1's CPU: N4, S2 (0.4544) and A (0.4754).

§6.1's "The two reuse arms are on the frontier" is now "by points R2 is on the frontier; R1 is not". "N2 is the one
design dominated outright" now says that N1 dominates N2 and that N4 dominates N1: +2.26 % [+0.71, +3.94] at 0.74 x
N1's CPU (`out/frontier/read-837-nr3.txt`). By points R1, R3, S1 and B also sit below cheaper arms. The Summary and §1
give both frontiers, labelled as point rankings with no test.

## P1

**1. The C1 statistic.** Accepted. `fbtune/stats.py` takes the log score ratio of each deal and averages it within
each family. Families weigh equally within a collection, and the five collections weigh equally. The bootstrap
resamples families, then deals within each family. The memo's "ratio of total scores" and "deals resampled" were
wrong. They are corrected in the Summary, §6.1's introduction, the C2 table's note and the chart's caption and
hover text (`frontier/frontier_chart.py`, rebuilt). No figure changes: the saved reads used the right code.

**2. What was fixed before each result (A/B, R1/R2, addendum 3, P-R0, R3).** Accepted. §8's sample bullet now
lists these in order. The Summary points to it. R1's pass now carries a note in §6.1's table: it rests on
addendum 3's point reading of the cost bound (0.631, upper end 0.669, bound 0.65). That reading was written after the
timing and before any score. P-R0 and R3's selection were already disclosed in §8 and §6.1, and R3's rr >= 20 read
is kept.

**3. The later arms' selection histories.** Accepted, with the facts as the review gives them; each was checked
against PILOT.md's addendum headers and RUNS.md:
- S1/S2 were fixed before the read that chose between them (B's +2.91 %, R1's +1.06 %).
- N1/N2 were fixed after five cost-only smoke deals each.
- N3/N4 were registered at 15:32, and N5 at 16:22, after N1's 16:20 interim. N5 met its -1.43 % against -1.5 % rule.
- N5's final also rests on addendum 8's rule to continue after its interim.
- C2's six arms were chosen after C1 and before their C2 games.

The blanket "stage 2's and C2's arms chosen after reads" is gone from the Summary and §8.

**4. Budget tallies at every read.** Accepted as a documentation gap, not a breach. Addendum 8, part 5 asked for
the tally and the projection at every read and every admission. They were logged at 19:46, 20:11, 21:44, 22:41,
23:08 and 23:28. Not at:
- N2's read (20:26);
- R3's interim (20:45);
- N3's and N4's finals (21:12);
- the C2 reads of N3, S2, A and N4 (21:52 to 22:31).

The logged tallies bracket every one of these. Each projected its queues' end at or below 789.5, and the closing
tally is 789.1. So no read in a gap could have found the 790 ceiling passed, unless the projection had been off by
eight hours or more. The bracketing tallies agree within 1.4 hours: 781.4, 781.2 and 780.0. §8 now says this. It
is also logged in RUNS.md. Contemporaneous tallies cannot be supplied after the fact, and none is reconstructed.

**5. Narrow the prose around the verdicts.** Accepted. The verdicts in §6.1 and §7 stand, and the review agrees
with them: passes for A, B, R1, S2, N1, N3 and N4; R2 and S1 fail on CPU, R3 on searches, N2 on score and N5 on A.
Changes:
- Reuse "costs at most about 0.7 %" is now R2 against A, -0.71 % [-1.89, +0.50].
- N1's "most likely nothing" is gone, in §4.4 and §6.1. The step is worth +0.41 % [-0.94, +1.72] in the tuned
  setting.
- N5 "bought the loss back" is now: N5's point is within 0.3 of A's on both sets, and the intervals cannot say how
  much it bought back. This is changed in the Summary, §6.1 and §9.
- §9's mention of N2 now gives -1.91 % [-3.66, -0.11] on C1's first 2,090 deals.
- N2's -1.26 % chord is labelled as drawn with the full-C1 control anchor, as registered.

**6. The confirmation's arms and size.** Accepted.
- §9 item 1 now names S2 as the candidate to take forward. It asks to register its tolerable loss, for example
  1.5 points, with a sample sized from C2's spread by question and by deal.
- It keeps B and N5 as comparators.
- It adds A, so that the reconciling step is tested on N3 against A, the one pair that differs only by the step.
- The cost is now about 105 hours for 1,000 deals of each kind, and more at the size the tolerance needs. That is
  past the 10.9 hours left under the 800 allowed, so it needs the user's word on a new allowance.

**7. Emulated gains stay hypothetical.** Accepted. Changes:
- §1: the +2.50 % row is now "the tuned setting, which doubles the worlds together with the sequential rule". It
  no longer says that doubling the worlds alone gains 2.5 %.
- §4.5's two-candidate race is labelled a projection: not played, and the emulator was not shown to make the
  player's choices.
- §4.8 and §7: UINet 2.2's +1.25 % was measured with the tuned setting alone, and on any other row it is untested.
- §7's "Reading the table before the games" is labelled a projection that the games' column replaces.
- §6.5 already called the line exchange's frontier place "as written" and unplayed ("An arm exists ... unplayed").
  It is left as it is.

## P2

**1. Implementation labels.** Accepted. Checked in `fbtune/norecon.py`:
- `none` writes each first-search line's score into its world's slot.
- `turn` reconciles while all unfinished worlds share one screen, and leaves each group alone from the first split.
  It has no turn counter.

N2's name in the Summary, §6.1, §6.5, §7 and §9 is now "while every unfinished world shows one screen", and §6.1
notes what the code does. In §7 the cap is described as the code does it: the leader and the best other move by
posterior mean, among those the stop kept. The run8 emulation is labelled cap-only at a one-deviation stop on both
sides. §7 now says that the played S2 against S1, -1.42 % [-2.42, -0.42], prices the cap and the half-deviation stop
together. The cache detail (both modes bypass it, `full` keeps it) was already in the code's comments, and the memo
makes no claim about it.

**2. Timing transcription.** Accepted; recomputed from `out/frontier/timing-extract/*.jsonl`:
- The tuned setting averages 26.1662 s a game, so §1's 26.1 is now 26.2.
- World-actions: 165,056 / 82,840 = 1.9925, so 1.97 is now 1.99.
- R3's slowest step: 10.1454 s, so 10.2 is now 10.1.
- The 99th percentiles: every row but one matched linear interpolation. R2's 6.5 was the nearest rank; it is now
  6.0, and the column header names the convention. N5's 3.3 was already linear.
- §8 now names sample 6's machine, the workstation's P-cores.

**3. The literature paragraph.** Accepted. §4.4's paragraph now states non-locality as Frank and Basin define it,
with an opponent's revealing play as one example. It gives Long et al.'s properties (leaf correlation, bias,
disambiguation) as things to measure here. The explanation for this player is labelled a hypothesis that nothing in
the study tests. It also says that the papers were not re-read for this memo.

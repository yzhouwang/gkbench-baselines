# Frontier pilot: a race over three candidates (2026-12-04)

Written before any game of the pilot's arms. Exploratory: it comes after the study's verdicts (REPORT.md) and changes
none of them. It tests in whole games the lever that the frontier analysis (frontier/, FRONTIER.md) ranks first.

## What is tested

The tuned setting `low-seq-z2+ord-32` compares the proposer's first two moves on 32 worlds each. The analysis on
stored decisions says its largest remaining loss is the menu (the best move is the proposer's third or later in 12 %
of decisions), not the noise between the first two. The arms keep the tuned screen path (neff < 1.25) and replace the
ordinary and rich paths by a race (`fbtune/policy.py::race_look`, `ord_rule="race"`):

- the proposer's first three moves start; each block gives every move still in the race the same new worlds;
- a move's advantage over the first move still in the race is measured on pairs, as a fraction of the mean score, and
  combined with a prior: mean 0.024 x the difference of log probability (minus 0.019 for a drink against a card), in
  a two-scale normal mixture (0.79 at deviation 0.044, 0.21 at 0.226), fitted on the stored decisions
  (frontier/mixfit.py; fitting on half of the questions and testing on the other half changes no figure below);
- after a block a move leaves when the leader's posterior mean is ahead of its own by 1.0 posterior deviations;
- the pick is the highest posterior mean. The bank plays no part.

| arm | blocks | emulated cost x tuned | role |
|---|---|---|---|
| `race3-16x2` (A) | 16 worlds, at most 2 | world-actions 1.06, CPU 1.09 | the same cost as the tuned setting |
| `race3-8x3` (B) | 8 worlds, at most 3 | world-actions 0.69, CPU 0.71 | cheaper than the tuned setting |

The emulated CPU counts every world-action at the stored state's own cost. Real calls of 16 worlds carry fewer
repairs a world than calls of 32 (1.80 against 1.95 searches a world-action in the confirmation's calls), so the
real ratios should be a little lower. Proposer: UINet 2.1, as the tuned arm's.

## Games

- Deals: C1 (`units/confirm.json`), rr < 837, the 4,185 deals of the confirmation's complete prefix, in
  `stages/pilot-race.jobs.json` order (rr, then key; the two arms of a deal adjacent). Reference arms: the stored
  confirmation rows of `low-seq-z2+ord-32` and `control` on the same deals (out/confirm/, every machine).
- Machine: the Mac only, 9 workers of one thread (one thread is left for analysis; the limit is 10), nice 10,
  caffeinate; its own decision cache (`out/cache/pilot-mac.sqlite`, a copy of the Mac's; the study's is not written).
- Before it, a timing sample: control, tuned, A and B on C1 rr < 20 (100 deals), no cache, the four arms of a deal
  adjacent, so that the CPU ratios are measured under one load. It is also the end-to-end check of the race path.
- Parity of the edited code under the old settings: 30 deals of control and tuned replayed on the Mac
  (out/pilot/parity.jsonl.gz): score, moves and logical work equal the stored rows in 60 of 60 games.
- Cost: about 55 CPU-hours (the study stands at 400 of the 800 it may use without asking).

## Read (frontier/pilot_read.py, written before any game)

On the largest complete prefix (every deal with rr below the bound has both arms): each arm against the tuned setting
and against the control, and A against B, by the study's statistic (collection-equal point of the log score ratio,
hierarchical bootstrap interval, fbtune/stats.py), each collection apart. Cost: world-actions and native searches a
game (logical, any machine) and CPU from the timing sample. Mechanism: the share of race decisions that pick the
third move, blocks used.

One interim read at rr < 418, reported as interim. The run is not stopped on a score. The final read is rr < 837 if
the run completes; if it is stopped earlier (the Mac is needed), the largest complete prefix, and it says so.

## Predictions

From the simulator on 4,546 stored decisions of 36 questions (frontier/pilot_predict.py, 16 repetitions; judged gain
a decision over the tuned setting, the mean over collections of each collection's mean):

| | judged gain a decision [95 %, questions resampled] | hajime | hif | idolroad | nia | user set |
|---|---|---|---|---|---|---|
| A | +0.189 % [+0.116, +0.278] | +0.05 | +0.13 | +0.55 | +0.09 | +0.13 |
| B | +0.141 % [+0.067, +0.228] | +0.02 | +0.05 | +0.51 | +0.04 | +0.09 |
| control | -0.101 % [-0.123, -0.079] | -0.06 | -0.13 | -0.10 | -0.13 | -0.09 |

Two ways to turn a judged gain into a game's score, both carried:

1. Anchor on the confirmed gain of the tuned setting over the control (+2.50 % [+1.01, +4.09] for 0.101 judged):
   24.8 game-% a judged-% (10 to 40 by the confirmation's interval). A: **+4.7 %**; B: **+3.5 %**.
2. The fair judge's ratios by kind of change (0.65 card for card, 0.19 where a drink or the end of the turn is
   involved; 28 searched decisions a game), which give the tuned setting +1.4 % over the control. A: **+2.8 %**;
   B: **+2.3 %**.

- **P-A.** A beats the tuned setting: point at least +1 % and the interval's lower end above 0 (the study's bar for
  shipping), at no more than 1.1 x its CPU. Expected size +2.8 % to +4.7 %.
- **P-B.** B is not worse than the tuned setting (point at least 0) at no more than 0.75 x its CPU; it dominates if
  the lower end is above 0. Expected size +2.3 % to +3.5 %.
- **P-shape.** More than half of the gain comes from idolroad; hajime gains least. In the simulator three idolroad
  questions carry most of the pooled gain, so the collection-equal figure rests on few questions and may be far off
  on C1's 121.
- **P-mech.** On the race path the third move is picked in about 9 % of decisions (tuned: 0.2 %), the second in
  24 % (tuned: 30 %).
- **Transfer.** Measured gain over 24.8 x the predicted judged gain is the transfer of the menu's gain relative to
  the gain of more worlds. Below one half (A under +2.3 %) the simulator overstates a wider menu, and the likeliest
  causes, in order, are: the judge shares the search's foresight (moves that end the turn or drink look better than
  they are; the fair judge found such changes worth 0.19 of their judged size, and a switch from a card to ending
  the turn worth less than nothing); the stored decisions come from other arms' games; three questions carry the
  pooled figure.

What each result would mean: A passes and B holds: the frontier moves at both ends, and the next test is the
confirmation's HIF core and a fourth candidate. A passes, B fails: blocks of 8 are too coarse a first look. A fails
with the third move picked as often as predicted: the judge's foresight, and the next step is the fair judge on
these decisions. A fails with the third move rarely picked: the prior or the race is wrong in the player.

## Addendum 1 (2026-12-04, before any game of the reuse arms): the turn's later decisions

Found while the first two arms were being prepared. In the stored games 45 % of the searched decisions follow
another decision of the same turn with nothing new revealed (the pile is unchanged), and they take 41 % of the tuned
setting's CPU. The search of the previous decision has already decided them: a call reconciles its worlds, so after
the root move all of them (they share one public screen) must play the same next move, chosen between the two moves
most of their own lines start with, by the sum of their scores, and so on down the turn
(perworld.WorldSearch.collect). FanBudget then throws that away and searches the next decision afresh.

`fbtune/plan.py` records that chain for each root of a call (the worlds must still be one group; a step is
"compared", "unanimous" or "agreed" when every world's whole line is the same). With `reuse="plan"` the player plays
the recorded move at the next decision instead of searching, when: the pile size is unchanged; the public screen
equals the one predicted by stepping this decision's own scrubbed world (forced moves followed as the runner does);
the step rests on at least 16 worlds; and, when the root was evaluated in several calls (blocks), every call's plan
names the same move. Otherwise it searches as before. A reused decision adds no income to the bank.

| arm | what | emulated cost x tuned | emulated judged gain a decision |
|---|---|---|---|
| `reuse-shadow` | the tuned setting, searching as always, recording whether the recorded move equals its pick | 1 | 0 (the same games) |
| `reuse-tuned` | the tuned setting with reuse | 0.58 | +0.096 pooled, +0.05 collection-equal |
| `reuse-race3-16x2` | arm A with reuse | 0.65 | +0.216 pooled, +0.15 collection-equal |

The emulation (frontier/run6.py, sim.carry) is kinder than the player: its votes are the best of one search a move,
the player's are one search a world; it compares reconciled root scores, the player's recorded comparison is between
the lines' own scores; it reuses on any world count and pools a race's blocks, the player needs 16 worlds and
agreeing blocks. Its gain on reused decisions comes from the votes reaching beyond the proposer's first two moves
(12 % of those decisions), which the hindsight judge likes and the fair judge discounts.

Order: (1) `reuse-shadow` on C1 rr < 4 (20 deals): score and moves must equal the stored rows of the tuned setting
(it is the check that plan.py changes no score); (2) the two reuse arms on C1, rr < 837, stage `pilot-reuse`, no
decision cache (a cached call has no plan), as many of the Mac's workers as the first stage leaves.

- **P-R0 (shadow).** A recorded move exists at 40 % to 50 % of searched decisions; it equals the search's pick in
  about 75 % of them (two fresh searches agree in 84 %); it is outside the proposer's first two in about 12 %.
- **P-R1.** `reuse-tuned` costs at most 0.65 x the tuned setting's CPU and scores no more than 1 % below it (the line
  between the control and the tuned setting gives -2.0 % at that cost): a frontier point. Expected -0.5 % to +1.5 %.
- **P-R2.** `reuse-race3-16x2` beats the tuned setting (point at least +1 %, lower end above 0) at no more than
  0.75 x its CPU. Expected +2 % to +3.6 %, on the condition that arm A's own gain is real.
- If P-R1 fails by score with the shadow agreement as predicted, the recorded comparison is worse than a fresh one
  (own-line scores, the same worlds twice) and the next step is to reconcile both candidates before recording; if
  the shadow agreement is far below 75 %, the lines' votes are too noisy and reuse should keep a small fresh look.

What was known when this addendum was committed (no game of a reuse arm had been played):
- `reuse-shadow` on C1 rr < 4 (20 games, snapshot a3158fa6cfc3): score and moves equal the stored rows of the tuned
  setting in all 20. A recorded move existed at 166 of 491 searched decisions (0.338, below P-R0's 40 % to 50 %; their
  share of CPU 0.336) and equalled the search's pick in 0.735 (as P-R0 says). So the cost of `reuse-tuned` is more
  likely near 0.66 x the tuned setting's than the emulated 0.58, and P-R1's cost bound of 0.65 may fail by that much.
- A second shadow sample with a probe (`reuse-shadowx8`, snapshot cf28e1e7fbed: where the recorded move differs from
  the pick, the two are compared on 32 new worlds) was running: after 7 games, 24 probes, the recorded move
  -0.42 % (se 0.76) against the pick on the new worlds, and no sign yet of the emulated +2.2 % where it lies outside
  the proposer's two (13 probes, -0.83 %). Almost every recorded move rests on 24 or more worlds (2 of 86 on 8), so
  the 16-world minimum excludes little. By how the move was settled: "compared" 74 % of recorded moves (0.64 equal to
  the pick, 36 % of the tuned setting's CPU), "unanimous" 17 % (0.93 equal, 3 % of CPU), "agreed" 8 % (all equal,
  0.3 % of CPU): nearly all of the CPU that reuse saves is in the compared steps.
- Machines: the workstation is full with another session's jobs and the laptop is not reachable, so the reuse stage
  runs on three Colab CPU runtimes (fbp1 to fbp3, each checked against `fan21` on 10 deals: 0 mismatches) in slices
  of `stages/pilot-reuse.jobs.json`, first rr < 418 (jobs 0:4180), then the rest. Scores do not depend on the
  machine (every game played twice in the study agreed); CPU ratios come from a same-machine timing sample on the
  Mac (tuned, `reuse-tuned`, `reuse-race3-16x2` interleaved by deal), not from the stage's rows.

## Addendum 2 (2026-12-04 12:08, before any game of this arm): selective reuse

The shadow run with a probe finished (`reuse-shadowx8`, C1 rr < 20, 100 games, all equal to the stored tuned rows;
`frontier/results/shadowx8.txt`). P-R0: a recorded move on at least 16 worlds at 0.384 of searched decisions
(predicted 0.40 to 0.50: just below), equal to the search's pick in 0.744 (predicted about 0.75), outside the two
searched moves in 0.105 of them (predicted about 0.12). Where the recorded move and the pick differ, both were
tried on 32 new worlds (266 probes): the recorded move -0.08 % (se 0.32) against the pick. So reuse of everything
is neutral in the search's own terms, as the first reuse arms assume. But the average hides three cases:

| the recorded move is | recorded decisions | the tuned setting's CPU | the fresh search picks another | recorded minus fresh pick on new worlds |
|---|---|---|---|---|
| the proposer's first move | 676 | 21.0 % | 0.111 | -0.37 % (se 0.47, 75 probes) |
| the proposer's second move | 253 | 11.8 % | 0.324 | -1.41 % (se 0.50, 82 probes) |
| outside the proposer's first two | 109 | 10.0 % | always | +1.12 % (se 0.58, 109 probes) |

Reading: where the last search and the proposer agree, a new search rarely changes the move and gains nothing;
where they disagree about the two moves a new search would compare, the new search is the better judge (it
searches both moves afresh in every world; the recorded comparison lets each world keep its own line for the move
it voted for); where the last search prefers a move the new search would not even try, the last search is right
more often than not.

**The arm.** `reusesel-tuned`: the tuned setting with reuse only when the recorded move is the proposer's first
move or lies outside the two moves a search would compare (`reuse_when="sel"`); when it is the proposer's second
move, search as before. Stage `pilot-sel`, C1 rr < 837, read like the others (one interim look at rr < 418).

This rule was read off the 100 shadow deals, which are C1 deals with rr < 20; the arm's result is given for all
deals and for rr >= 20 alone.

- **P-R3 cost.** Kernel searches at most 0.73 x the tuned setting's (expected 0.69: the shadow's CPU share of the
  decisions it reuses is 31.0 %).
- **P-R3 score.** Against the tuned setting: point at least -0.5 %; expected 0 to +1 % (the probes sum to +0.9 % a
  game in the search's own units; the fair judge's ratios make that +0.3 to +0.6 %). Against `reuse-tuned` on the
  same deals: higher, expected +0.5 to +1.1 %, for about 0.05 x more searches.
- If it scores below `reuse-tuned`, the probe's split does not carry into play (the search's own units again) and
  plain reuse is the rule to keep. If both reuse arms sit clearly below the tuned setting, the recorded comparison
  is not good enough to act on at all, and the fix is to make it unbiased before recording (search both moves
  afresh in the worlds of the node), which costs most of what reuse saves.

Other measurements made beside the arms (no prediction; FRONTIER.md has the numbers): `reuse-shadowv` (C1 rr < 8,
the vote log: every comparison the reconciliation makes, and whether the two candidates lead into each other) and
`frontier/luck_audit.py` (20 C1 deals: the same call repeated under other search seeds).

## Addendum 3 (2026-12-04 13:23, before any pilot score was read): how the reads are made

Written after the first outside review of this file and of the reader (`reviews/frontier-review-pass1-astra.md`,
answered in `reviews/frontier-review-pass1-answers.md`). No score of a pilot arm had been read: the race arms stood
at rr < 218 of 837, the two reuse arms at 2,046 of their first 4,180 games, and the selective arm had no game. It
changes no prediction. It fixes what the wording above left open and says what was already known.

**1. Reads.** `frontier/pilot_read2.py BOUND --arms …` (rewritten for the review; `frontier/pilot_read.py` is not
used). A read is made only at rr < 418 (interim, one look an arm) and rr < 837 (final). Every named arm must be
complete to the bound or nothing is printed; no arm is dropped. Another bound is a resource stop: it needs a stated
reason, is the largest prefix all named arms are complete to, and is labelled as stopped. Every read is logged in
`frontier/results/reads.log`. The stages finish at different times, so their arms are read at different times; a
contrast between arms of two stages (A against A with reuse, plain reuse against selective reuse) is made in a joint
read at the same bound, which prints the earlier arms' figures again on the same deals.

**2. Cost.** CPU is the ratio of total CPU to the tuned setting's in the same-machine timing sample of the arm's
panel (one thread a game, arms interleaved by deal, no decision cache, the Mac under other load; deals resampled for
the interval). The panel must be complete or the reader refuses. A cost bound is met when the point is at or below
it; the reader also says when the interval's upper end is above the bound. This rule is written with the timing
results known (they hold no score), so both readings are given here:

| arm | panel | CPU x tuned [95 %] | bound | by the point | by the upper end |
|---|---|---|---|---|---|
| A `race3-16x2` | C1 rr < 20, 100 deals | 1.046 [1.007, 1.085] | 1.1 | met | met |
| B `race3-8x3` | the same | 0.671 [0.637, 0.703] | 0.75 | met | met |
| `reuse-tuned` | C1 rr < 12, 60 deals | 0.631 [0.599, 0.669] | 0.65 | met | missed |
| `reuse-race3-16x2` | the same | 0.806 [0.753, 0.860] | 0.75 | missed | missed |
| `reusesel-tuned` | the same | 0.718 [0.685, 0.757] | (searches 0.73) | | |

So P-R2 fails on cost whatever its score, and P-R1's cost part depends on the reading. P-R3's bound is on kernel
searches, which are exact and are taken from the read's own rows against the stored tuned rows of the same deals
(0.727 in the timing sample: at the edge). Per game the tuned setting took 2.10 x the control's CPU in the first
sample; REPORT.md's 1.74 x is CPU a decision on other deals.

**3. P-shape.** On the log scale and unrounded. m_c is collection c's mean log score ratio of the arm against the
tuned setting, and the share is m_idolroad / (the sum of the five m_c). "More than half of the gain comes from
idolroad" holds when the sum is positive and the share is above 0.5; "hajime gains least" holds when m_hajime is
strictly the smallest of the five. With a sum at or below zero there is no gain to apportion and the prediction is
not confirmed for that arm. It covers A and B, each printed, and holds only if it holds for both.

**4. Which lines are verdicts.** P-A, P-B, P-R1, P-R2 and P-R3 pass or fail by their stated numbers, score part and
cost part both. The score parts of P-B, P-R1 and P-R3 are gates on the point alone: passing one is not evidence that
the arm equals the tuned setting, and the interval is reported beside it. P-R2's condition on arm A explains its
expected size and does not enter its verdict. P-mech and P-R0 are descriptive: the measured shares are reported
beside the predicted ones with no bar (P-R0's are in addendum 2). Transfer is the measured gain over the tuned
setting divided by 24.8 x the predicted judged gain, unrounded: A's divisor is 4.697 %, B's 3.498 %; "below one
half" is A under +2.35 %. For the reading of a failed P-A: the third move picked on the race path in at least 6 %
of decisions is "as often as predicted", under 3 % is "rarely", between the two is undecided. For addendum 2's last
bullet: "clearly below" means both reuse arms' intervals lie wholly below zero against the tuned setting.

**5. The selective arm's rule, as played.** `reuse_when="sel"` is by the proposer's rank: the recorded move is
played unless it is the proposer's second move. On a rich decision (three moves compared; 1.75 % of the tuned
setting's decisions on these deals, 4.5 % of its world-actions) a recorded move that is the proposer's third is
therefore played although a search there would have compared it. The shadow table of addendum 2 is by rank as well
("outside the proposer's first two"), so the arm plays the rule the table describes; "outside the two moves a search
would compare" in addendum 2's text is exact for the ordinary path only.

**6. What was known, and what the intervals do not cover.**
- The confirmed gain of the tuned setting over the control on these same deals (+2.50 %) set the anchor of 24.8, so
  the predicted sizes in game-% are calibrated on C1 itself. On the first half alone (rr < 418) the stored rows give
  the tuned setting +3.48 % [+1.32, +5.79] over the control, and on the second half +1.52 % [-0.36, +3.58]: the
  interim look sits on the half where the reference arm did better, so an arm compared with it there starts behind.
- CPU, kernel searches and the picks' ranks of A and B were seen on rr < 20 before the stage ran (timing sample 1);
  the reuse arms' the same on rr < 12 (timing sample 2). Both files hold those games' scores; they were not read.
- P-R0's figures were known in part at addendum 1 (20 deals) and in full at addendum 2 (100 deals), and the
  selective rule was chosen from that 100-deal probe, which is why its result is also given for rr >= 20 alone.
- Five arms are compared with one stored reference arm, so their contrasts share that arm's luck; each arm gets one
  interim look; the intervals are nominal 95 % intervals with no allowance for five arms or for the look.
- The deals with rr < 20 also carried the shadow runs, the vote log, the luck audit and the line-sharing probe, all
  with the tuned setting's own games (scores equal to the stored rows).

**7. The reuse code, as played (review P1-1).** `frontier/reuse_audit.py` replays the recorded moves of the reuse
arms' games through the referee, with no search and no score read, and notes the turn and the pile at every
decision. On the 2,106 games fetched at 13:13 (two arms on Colab, three in timing sample 2; 21,606 reused moves):
- `fbtune/play.py` reset the bank between a worker's games but not the recorded plan. No recorded move was played
  at a game's first decision (0 of 2,106); what was left over at 78 % of first decisions was an empty record with
  its reason. From the selective arm's stage on, the record is cleared at every game.
- 60 reused moves (0.28 %) had their previous decision in an earlier turn: the move before ended the turn and every
  sampled world, the scrubbed world and the true game showed the same screen after the draw (piles of 0 to 3 cards
  in 59 of them). 2,737 (12.7 %) followed a change of the pile's size within the turn, three quarters of them a card
  added to the pile. In all of these the game's screen equalled the one predicted from the decision's own scrubbed
  world, which is the test the arms apply.
- Two weaknesses stay in the arms as played and are described, not changed: the test compares the game's screen
  with the scrubbed world's prediction and not with the screen recorded at the search's own node (they can differ
  only if every sampled world agrees on a draw that the scrubbed world does not share); and an "agreed" step
  (8.7 % of reused moves: every world's line is the same list of moves) is carried across a draw on the strength of
  the worlds whose draw matched the game's, which may be fewer than the 32 it reports. A stricter matching
  (`reuse_strict`) is written for later arms and is off in these five.
- `reuse-tuned` and `reuse-race3-16x2` run from the code packed at 11:39; `reusesel-tuned` from the head at its
  start, which adds the per-game reset and the stricter option (off).

**8. Correction to addendum 2's table (review P1-4).** Its CPU column was taken from the shadow rows' own CPU, which
includes the probes' searches, so its three shares sum to 42.8 % where the recorded decisions take 35.4 % of the
tuned setting's CPU. With one denominator (the tuned setting's own decision CPU on the same 100 deals, timing sample
1; `frontier/shadow_table.py`, `frontier/results/shadow-table.txt`), at the arms' minimum of 16 worlds:

| the recorded move is | recorded decisions | the tuned setting's CPU | the fresh search picks another | recorded minus fresh pick on new worlds (se by deals) | recorded wins / ties / loses |
|---|---|---|---|---|---|
| the proposer's first move | 676 | 20.1 % | 0.111 | -0.37 % (0.48), 75 probes | 38 / 2 / 35 |
| the proposer's second move | 253 | 9.5 % | 0.324 | -1.41 % (0.54), 82 probes | 34 / 1 / 47 |
| outside the searched moves | 109 | 5.7 % | always | +1.12 % (0.55), 109 probes | 52 / 18 / 39 |
| all | 1,038 | 35.4 % | 0.256 | -0.08 % (0.26), 266 probes | 124 / 21 / 121 |

The counts, rates and probe means of addendum 2 stand. What changes: the selective rule reuses decisions worth
25.9 % of the tuned setting's CPU, not 31.0 %, so the expectation behind P-R3's cost bound should have been about
0.74 x the tuned setting's searches, not 0.69, and the bound of 0.73 (unchanged) is likely to be met or missed by
little (0.727 in timing sample 2). No rich-path decision of the shadow run separates the rank rule from membership
in the searched moves. The probes are mean advantages on the tuned setting's own trajectories, with a spread that
leaves the sign of each row open (wins and losses above); the sum of a game's probe differences over the decisions
the selective rule reuses is +0.94 % (se 0.68 over 100 deals), which is what "+0.9 % a game" in addendum 2 stood on.

## Addendum 4 (2026-12-04 14:05, before any pilot score was read): a third machine, and what the interim read decides

**1. Machines.** From 14:02 the workstation plays the race stage beside the Mac: 16 workers on its E-cores (another
session's jobs keep the P-cores), from the Mac's code snapshot 7b2b77462566 (copied; its hash recomputed there),
with no decision cache, jobs 0:4180 from the top down while the Mac goes up, claims shared every minute
(`env/peer_sync_ws.sh`). A game does not depend on the machine that plays it (the tuning study's parity checks); a
game played twice must agree in every stored field or the reader refuses. The Colab runtimes keep the reuse stage;
the workstation and the Mac join it when the race stage is done. Nothing else in the registration changes.

**2. Stage 2: stacked arms, chosen with the interim read in hand.** The pilot's five arms test one mechanism each
(a third candidate, reuse). What moves the frontier's low end is both together, and no such arm is registered. The
interim read (rr < 418) of the five arms is therefore also used to choose which stacked arms are played. The rule is
fixed here, before that read:

- **The race.** If arm B's interim point against the tuned setting is at least -0.5 %, the stack uses B's race
  (three candidates, blocks of 8, three looks). If it is lower and arm A's interim point is at least +1 %, no new
  race arm is played (A with reuse is already in the pilot). If neither, stage 2 has no race arm.
- **The reuse rule.** The pilot's plain rule if `reuse-tuned`'s interim point against the tuned setting is at least
  -0.5 %; otherwise the selective rule (`reuse_when="sel"`).
- **The arms, if the stack uses B's race** (C1 rr < 837, the pilot's deals; from the head's code, which is the
  pilot's reuse code plus the per-game reset; `reuse_strict` off as in the pilot):
  - S1, `reuse-race3-8x3` (or `reusesel-race3-8x3`): arm B with reuse. Nothing new but the combination.
  - S2, `reuse-race3q-8x3` (or `reusesel-race3q-8x3`): the same race keeping at most two candidates after the
    first look (`race_keep=2`, new, off in every other arm) and stopping at half a posterior deviation
    (`race_z=0.5`). Emulated before any game (`frontier/run9.py`, `frontier/results/run9.txt`): +0.126 judged a
    decision over the tuned setting [+0.012, +0.270] at 0.53 x its CPU before reuse, against B's +0.180 at 0.71 x.
- `pilot-sel` (addendum 2, no game played yet) is played as registered, after the stacked arms' first halves.
- Stage 2 is exploratory twice over: its arms are chosen on an interim look, and S2's two race changes come from
  the emulator alone. Its reads are reported as such; the pilot's registered verdicts are the five arms' final
  reads and nothing else.

**3. Predictions for the stacked arms** (fixed now; they apply to whichever reuse rule the stack gets).

| | CPU x the tuned setting (timing sample 3, point) | against the tuned setting (point) | against the control |
|---|---|---|---|
| P-S1 (`reuse-race3-8x3`) | at most 0.56 (0.61 with the selective rule) | at least -1.0 % | point at least +1.5 %, interval above 0 |
| P-S2 (`reuse-race3q-8x3`) | at most 0.46 (0.51 with the selective rule) | at least -1.5 % | point at least +1.0 %, interval above 0 |

The control costs 0.477 x the tuned setting on these deals. An arm that meets its line is a measured point with
most of the tuned setting's gain at about the control's cost, which is what "the frontier moved at its low end"
means here. Where the numbers come from: B measured 0.671 x; reuse left 0.63 of the tuned setting's CPU and 0.77 of
A's; the emulator puts S2's race at 0.75 of B's cost. Score: the registered expectations for B and for reuse,
less about 1.3 % for S2's cheaper race (the emulated difference, 0.054 judged, at the anchor).

**4. Timing sample 3.** The tuned setting and the stacked arms on C1 rr < 12 (60 deals), interleaved by deal, one
thread a game, no cache, on the Mac; read for CPU, kernel searches and step CPU before the stage's scores, as
samples 1 and 2 were. The reader gets the two arms, their stage and their panel before any stage-2 game is read.

## Addendum 5 (2026-12-04 14:22, before any pilot score was read): the reconciling step itself

**1. What the bench found** (`frontier/recon_bench.py`, `frontier/results/recon.txt`; 117 ordinary decisions of 15
C1 deals, each call's first searches repeated under four search seeds and then reconciled in nine ways; stopped by
hand at 15 of 40 deals for compute, at a time fixed by the clock). On the tuned setting the reconciling step makes
58 repair searches a decision beside the 64 first searches and takes 59.5 % of a call's CPU. With no reconciling at
all (a candidate's score in a world is that world's own first search) the pick is the frozen step's in 86 % of
decisions and seeds; judged by the other seeds' sums under the frozen step it loses 0.048 % of score a decision
more than the frozen step does [-0.032, +0.161], and judged by its own sums it loses 0.110 % less
[-0.220, -0.008]. Each yardstick favours its own pipeline, so the bench cannot say which is right; the step is
there to stop a world from playing with knowledge of its own draws, which a judge built from the same searches
cannot price. Cheaper repairs did worse than none: replayed lines lose 0.45 % a decision [+0.15, +0.89], repairs at
a quarter of the budget 0.08 % [-0.03, +0.21], a cheap pre-comparison 0.22 to 0.24 %; repairs at half the budget
lose nothing measurable (+0.007 % [-0.046, +0.063]) for 18 % of a call's CPU.

**2. Two arms** (stage 2, exploratory; not conditional on the interim read; C1 rr < 837, the pilot's deals; from the
head's code; `fbtune/norecon.py`, which leaves `search.py` and the cache's namespace unchanged):
- N1, `norecon-tuned`: the tuned setting with no reconciling step.
- N2, `turnrecon-tuned`: the tuned setting reconciling only while every world of the call shows one screen (the
  rest of the current turn), not after a draw has separated them.
Both ran on five deals before registration (C1 rr < 1; cost only: N1 0.55 x the tuned setting's CPU and 0.555 x its
kernel searches, N2 0.89 x and 0.81 x). N1 is played first and in full; N2 at least to rr < 418.

**3. Predictions.**

| | CPU x the tuned setting (timing sample 3, point) | against the tuned setting (point) |
|---|---|---|
| P-N1 (`norecon-tuned`) | at most 0.60 | at least -1.5 % |
| P-N2 (`turnrecon-tuned`) | at most 0.92 | at least -0.5 % |

The reading that matters for the frontier is the chord between the control (0.477 x the tuned setting's CPU,
-2.44 % against it on these deals) and the tuned setting: an arm at x times the CPU is above the chord if its point
against the tuned setting is above -2.44 % x (1 - x) / 0.523. At 0.55 x that is -2.1 %; at 0.89 x, -0.5 %. The
reader prints the chord's value at the arm's measured CPU. What I expect: N1 between -2.5 % and +0.5 % (the bench's
+0.048 % a decision at about 24 ordinary decisions a game is -1.2 %, on a yardstick that favours the frozen step),
so the registered line is roughly its middle; N2 close to the tuned setting, since the worlds' forced agreement
inside the turn is the larger part of what the step enforces.

**4. Timing samples.** Sample 3: the tuned setting, N1 and N2 on C1 rr < 12, interleaved, one thread a game, no
cache, on the Mac (`out/pilot/timing3.jsonl.gz`). The stacked arms of addendum 4 get sample 4
(`out/pilot/timing4.jsonl.gz`), where addendum 4 said sample 3.

## Addendum 6 (2026-12-04 15:32, before any score of N1, N2, S1 or S2 was read): the races on first searches alone

**1. Why.** Timing samples 3 and 4 (cost only, no score read) put N1 `norecon-tuned` at 0.447 x the tuned setting's
CPU, below the control's 0.477, with its slowest step at 2.5 CPU-seconds against the tuned setting's 10.1: dropping
the reconciling step removes 47 % of the kernel searches and every repair. If the step's value is about the same
in a race as in the tuned setting (the bench: about -0.05 % of score a decision, uncertain in sign), the race
without it would sit far above the chord whatever N1's own result: arm A's interim +4.92 % at 1.05 x would become
roughly +3.5 % at about 0.47 x. Two arms test that. They are not conditional on N1's read, so that N1's read cannot
pick them.

**2. Arms** (stage 2, exploratory; stage list `pilot-nr3`, both on C1 rr < 837, interleaved; from the head's code,
snapshot d797c423e682, the code of N1 and N2): N3 `norecon-race3-16x2` (arm A without the reconciling step), N4
`norecon-race3-8x3` (arm B without it). Played at least to rr < 418, after the race stage and before `pilot-sel`;
to rr < 837 if the machines are free before the stack and N1 finish. Timing sample 5: the tuned setting, N3 and N4
on C1 rr < 12, as samples 3 and 4.

**3. Predictions.**

| | CPU x the tuned setting (timing sample 5, point) | against the tuned setting (point) | against the control (point) |
|---|---|---|---|
| P-N3 (`norecon-race3-16x2`) | at most 0.55 | at least +1.0 % | |
| P-N4 (`norecon-race3-8x3`) | at most 0.38 | at least -1.0 % | at least 0 |

The reader also prints each arm against its race with the step (N3 against A, N4 against B), beside N1 against the
tuned setting when both are read: the same quantity, the step's value, measured three times. Expected (mine):
N3 +2 to +4 %, N4 0 to +2 %; the step worth the same 0 to -2 % in all three.

## Addendum 7 (2026-12-04 16:22, before any score of N2, N3, N4, S1 or S2 was read; after N1's interim read): spend the freed CPU on worlds

**1. Why.** N1's interim read (rr < 418): the tuned setting without the reconciling step is -0.52 % [-2.42, +1.39]
against itself at 0.447 x its CPU. If the step is worth as little in the race, arm A's race without it (N3,
addendum 6) costs about half of A, and the half it frees can buy worlds. One arm tests that: A's race on blocks of
32 worlds instead of 16, without the step. Doubling the worlds was emulated at about +1.5 % of score (section 3 of
FRONTIER.md), so if N3 is close to A this arm should sit above A at less CPU, at the top of the frontier.

**2. The rule** (fixed now, applied at N3's interim read, by the reader's "N3 vs A" line on rr < 418): N5
`norecon-race3-32x2` is played to rr < 418 if N3's point against arm A is at least -1.5 %; otherwise not at all.
If played: stage list `pilot-nr5` (C1 rr < 837, played from the start), from a snapshot of this commit's code
(the only change from d797c423e682 is the setting's entry); timing sample 6: the tuned setting and N5 on C1 rr < 12,
as the others. It goes to rr < 837 only if every registered arm is complete first.

**3. Predictions.**

| | CPU x the tuned setting (timing sample 6, point) | against the tuned setting (point) | against arm A (point) |
|---|---|---|---|
| P-N5 (`norecon-race3-32x2`) | at most 1.0 | at least +4.0 % | at least 0 |

## Addendum 8 (2026-12-04 19:39, before any score of N2, `reusesel-tuned` or N5 was read and before N3's and N4's final reads; after the stack's final read): the frontier on held-out families

**1. Why.** Every pilot read is on C1, whose questions are the tuning set's (on new deals), and the designs now on
the frontier were found there. C2 (`units/confirm-hifcore.json`: the 120 HIF core questions in 89 families, none in
the tuning set, on new deals) was played by the tuned setting and the control in the confirmation, complete below
rr 774 (774 deals, 6 or 7 a question; the tuned setting +3.34 % [+0.98, +5.81] over the control there, deal-equal).
An arm's own C2 games, paired with those stored rows, test whether its standing on C1 holds on families that
neither the tuning nor the pilot saw. Compute, not time, is the limit: the study stands at about 670
workstation-equivalent CPU-hours (rows' cost fields, the study's convention) and its registered C1 work ends near
727; it may not pass 790 (the user's 800 stop, with a margin).

**2. Steps, in this order.** Each arm on C2 rr < 774 from the code snapshot it played C1 from, one stage list an
arm (`stages/pilot-c2-<arm>.jobs.json`, rows in `out/pilot-c2/`), split over the machines' lanes. The steps are
queued after every registered C1 item, in this order on every lane:

1. On C2: N3 `norecon-race3-16x2` (snapshot d797c423e682), S2 `reuse-race3q-8x3` (d797c423e682), A `race3-16x2`
   (7b2b77462566), N4 `norecon-race3-8x3` (d797c423e682): the two arms read as beating the tuned setting at under
   half its CPU, the top of the frontier, and the cheapest arm.
2. N5's C1 games to rr < 837 (addendum 7: only once every registered arm is complete), and now only if N5's
   interim point against arm A (read with A, rr < 418) is at least -1.0 %: then N5 may be at or above A, the top of
   the frontier, at 0.85 x the tuned setting's CPU, and the second half is worth its 17 or so CPU-hours; otherwise
   N5's interim read is its read.
3. On C2: B `race3-8x3` (7b2b77462566), the race that S2 is built on.
4. On C2: N5 `norecon-race3-32x2` (5890e822fb60), only if N5's last C1 read (the final if step 2 played it, else the
   interim) has its point against the tuned setting at least +4.0 % (P-N5's score part).

A step is queued only if the study's CPU tally of the rows present, plus the projected cost of every queued step not
yet finished, plus its own, is at most 790; otherwise neither it nor any later step is played. A step's projected
cost: its games x the arm's measured CPU ratio (timing samples) x the tally's ws-equivalent hours a tuned-equivalent
game over the pilot's C1 rows at the time (about 0.0094 now), x 1.34 for a C2 game (the tuned setting's mean CPU a
game on the Mac's confirmation rows: 35.6 s on C2, 26.6 s on C1). Now: step 1 about 22 hours (N3 4.6, S2 4.5, A 10.2,
N4 3.2), step 2 about 17, step 3 6.5, step 4 8.3. A step cut by the 09:00 deadline is read on its complete prefix,
labelled as a stop.

**3. The read.** `frontier/c2_read.py` (written and tested with this addendum, before any C2 game of these arms: on
the control's C2 rows relabelled as an arm it gives that arm and the control equal on every deal, and the tuned
setting against the control as the confirmation had it, +3.34 %). One read an arm, when it is complete below rr 774;
no interim look. The contrasts are the confirmation's C2 contrasts (`fbtune/confirm.py` `contrast_c2`, 20,000
resamples): each arm against the tuned setting and against the control, and N3 against A (the reconciling step's
value on C2), N4 against B, N5 against A and N3 against S2 when both arms are read together. Exact kernel searches
and world-actions a game against the tuned setting's on the same deals.

**4. Verdicts and predictions.** On each arm against the tuned setting, on the deal-equal point with the interval
that resamples questions then deals (the one that keeps C2's design): **held** if the interval's lower end is above
0, **not contradicted** if the point is above 0 and the lower end is not, **reversed** if the point is 0 or below;
beside it, whether the point meets the arm's registered C1 bar (P-N3 +1.0 %, P-S2 -1.5 %, P-A +1.0 %, P-N4 -1.0 %,
P-B 0, P-N5 +4.0 %). The interval is wide (the confirmation's tuned setting against the control: about 3 points on
either side of its point), so only arms with large C1 gains are expected to be held.

| | against the tuned setting on C2 (mine, point) | verdict expected |
|---|---|---|
| N3 | +1 to +4 % | not contradicted, held if near +4 |
| S2 | 0 to +3 % | not contradicted |
| A | +2 to +5 % | held or not contradicted |
| N4 | -1 to +2 % | not contradicted or reversed |
| B | +1 to +4 % | not contradicted |
| N5 (if played) | +2 to +5 % | held or not contradicted |
| N3 against A | 0 to -2 % (the step's value on C2) | |

**5. Amended after the pre-game review** (2026-12-04 19:47, `reviews/addendum8-review-astra.md`: no P0, two P1, two
P2; before any C2 game of these arms and before any of the reads named in this addendum's title).

- *The budget, made reproducible (P1).* One tool decides: `frontier/cpu_tally.py`, with its constants frozen there.
  The opening balance is 420.0 workstation-equivalent hours: the tuning study's 399.8 (REPORT.md) plus 20.2 allowed
  since 15:00 for the frontier's analysis runs before the pilot, which have no row-level record. Rows are counted
  from the Mac's copies after `env/fetch_rows.sh`; the machine factors are the tally's (Mac 1.0, workstation 1.15,
  laptop 2.15, Colab 2.87). The projection prices only the games still to play: each queued item's jobs with no row
  x its arm's CPU ratio x h (the tally's hours a tuned-equivalent game over the pilot's C1 arm rows), x 1.34 on C2;
  games already played are in the tally and nowhere else. A step is admitted when the tally plus the projection of
  every queued item (the registered C1 work included) plus the step's own is at most 790; step 1 is one decision
  for its four arms. At 19:46 the tally was 676.0, the queued registered work 55.6 (731.6 at its end), h 0.01006;
  step 1 is projected at 24.0 (N3 4.9, S2 4.8, A 10.9, N4 3.5), step 2 at 17.9, step 3 at 7.0, step 4 at 8.9. 790 is
  a ceiling: the tally and the projection are run again at every read and every admission, and if they pass 790 the
  last admitted step's items that have not started are taken out of the queues; its items under way finish, and it
  is read on its complete prefix as a resource stop. Every tally and decision goes in RUNS.md.
- *Stopped reads (P1).* An arm's verdict comes from its first C2 read only (the reader checks the reads log); a
  later read that names it again computes only its pairs with the arms new to that read. A prefix of 0 is no read.
  Official reads use 20,000 resamples; any other number only in a test, which is labelled so and not logged.
- *Labels (P2).* On the deal-equal point and the questions-then-deals interval against the tuned setting:
  **held** if the lower end is above 0, **reversed** if the upper end is below 0, **inconclusive** otherwise. Whether
  the point meets the arm's C1 bar is reported apart from the label. **N3 is the one confirmatory arm** (the design
  section 9 of FRONTIER.md would recommend: above the tuned setting at under half its CPU on C1, interim); the other
  arms are exploratory and every interval is nominal, with no claim that some arm of the six wins.
- *Order of resampling (P2).* The reader sorts the pairs by unit before resampling, so a fixed seed gives the same
  interval whatever the order of the rows files, and refuses duplicate rows that differ in score, moves,
  world-actions or kernel searches.

The table of section 4's expected verdicts reads with these labels: "not contradicted" there is now "inconclusive",
and N4's "reversed" would need its whole interval below 0.

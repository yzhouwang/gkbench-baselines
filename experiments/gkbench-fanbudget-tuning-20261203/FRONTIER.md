# FanBudget after the tuning: where the score-for-CPU frontier can still move

2026-12-04. Starts from the tuned setting `low-seq-z2+ord-32` (REPORT.md). The tuning changed constants. This memo
asks what changes to the algorithm itself would buy more score at the same CPU, or the same score for less, and
tests the first two in real games (PILOT.md). Everything here is exploratory: nothing is wired into the shipped
player, nothing went to the site, and no model was trained or changed.

## Summary

*State at 23:40 on 12-04: every registered read is made, on C1 and C2 (addendum 8's four steps all played), and the
final outside review is answered (`reviews/frontier-review-pass2-answers.md`). This block replaces the one of 12:50.*

**The answer, in two parts.** On C1 (4,185 new deals of the tuning set's questions), two changes to the algorithm
move the frontier well beyond the tuned setting. A third candidate move, raced under a prior from the proposer (the
race, 4.1), buys score. Dropping the reconciling step (4.4) halves the CPU for 0.4 to 1.7 points. Together they make
N3 `norecon-race3-16x2`: +3.63 % [+1.92, +5.50] over the tuned setting at 0.47 x its CPU, the frozen player's CPU.
On C2 (the HIF core's held-out families, 774 deals, none of whose questions or families is in C1), neither gain
showed. The races scored at the tuned setting's level (A +0.47 %, B -0.44 %), and so did N5, which drops the step but
plays twice A's worlds (+0.21 %); the two arms that drop the step on their race's own worlds scored below it (N3
-2.18 %, N4 -1.64 %). Every C2 interval spans zero. N3, the one arm named confirmatory, is
inconclusive on C2 with its point below its bar. The candidate both sets leave standing is a cost saving that keeps
the step: S2 `reuse-race3q-8x3`, B's race with reuse and an early stop, gained +2.16 % [+0.49, +3.96] on C1 against
the tuned setting at 0.46 x its measured CPU (about the frozen player's), and on C2 scored +0.45 % [-2.95, +4.09]. C2
does not establish that S2 keeps the tuned setting's score: that interval admits a loss larger than S2's -1.5 % bar.
It leaves S2 a candidate to confirm.

**The frontier in games.** CPU is a multiple of the tuned setting's from same-machine timing samples (C1's; C2 was
not timed). Scores are against the tuned setting's stored games on the same deals, as the mean log score ratio a
deal shown in percent: on C1 families weigh equally within each collection and the five collections equally, with
intervals resampling families then deals; on C2 every deal weighs equally, with intervals resampling questions then
deals. The chord from the frozen player (0.48 x, -2.4 %) to the tuned setting is the old frontier.

| CPU x tuned | arm | C1 (4,185 deals) | C2 (774 deals) |
|---|---|---|---|
| 0.33 | N4: B's race without the step | +1.85 % [+0.26, +3.53] | -1.64 % [-4.96, +1.86] |
| 0.45 | N1: the tuned setting without the step | -0.41 % [-1.72, +0.94] | not played |
| 0.46 | **S2: B's race with reuse, two moves after a look** | **+2.16 % [+0.49, +3.96]** | **+0.45 % [-2.95, +4.09]** |
| 0.47 | N3: A's race without the step | +3.63 % [+1.92, +5.50] | -2.18 % [-5.49, +1.23] |
| 0.48 | the frozen player (control) | -2.44 % | -3.23 % |
| 0.61 | S1: B's race with reuse | +3.63 % [+1.96, +5.44] | not played |
| 0.63 | R1: the tuned setting with reuse | +1.12 % [-0.61, +2.83] | not played |
| 0.67 | B: race, 8+8+8 worlds | +3.59 % [+1.81, +5.58] | -0.44 % [-3.99, +3.25] |
| 0.72 | R3: the tuned setting with selective reuse | +1.59 % [-0.11, +3.21] | not played |
| 0.73 | N2: the step inside the turn only | -1.91 % [-3.66, -0.11] (2,090 deals) | not played |
| 0.81 | R2: A's race with reuse | +4.13 % [+2.32, +6.03] | not played |
| 0.85 | N5: A's race on 32+32 worlds, without the step | +4.71 % [+3.05, +6.49] | +0.21 % [-3.60, +4.04] |
| 1 | the tuned setting | 0 | 0 |
| 1.05 | A: race, 16+16 worlds | +4.88 % [+3.25, +6.57] | +0.47 % [-2.76, +3.93] |

**What the two sets say together.** The race's gain is real on C1 (all five collections' points positive for A;
the registered transfer from the emulation held at 1.04 times its size) and did not appear on the HIF core's
held-out families; on C1's hif collection, the nearest C1 has to C2, A's interval was the only one of the five that
reached zero. The reconciling step costs little in the tuned setting (-0.41 % on C1) and 1.2 to 2.6 % in the races on
both sets (C1: -1.19 % in A's race, -1.68 % in B's; C2: -2.64 % and -1.20 %), so on C2, where the race adds nothing
measurable, N3 and N4 fall below the tuned setting. The CPU the step frees, spent on twice A's worlds (N5), buys its
value back in part or whole: N5's point is within 0.3 of A's on both sets (-0.16 % [-1.38, +1.11] on C1, -0.27 %
[-3.77, +3.11] on C2) at 0.85 x the tuned setting's CPU, but those intervals cannot say how much it bought back.
Reuse costs nothing measurable where it was read (S1 against B +0.04 % [-0.85, +0.92] on C1). What the two sets
leave as candidates is on the CPU axis: the tuned setting's score for under half its CPU (S2), two thirds (B) or 0.85
(N5), not more score at the tuned setting's CPU. C2 does not establish it (its intervals run about 3.4 points either
side); it is what to confirm.

By points alone, and only as a ranking (no test), the arms nobody beats at less CPU are, cheapest first, N4, S2, N3,
R2, N5 and A on C1 (N3 above S1 by 0.0007 points) and N4, S2 and A on C2 at C1's CPU (A above S2 by 0.02 points).

**Not settled.** The C2 intervals are about 3.4 points wide on either side, wide enough to hide a 2-point gain or
loss; every interval is nominal (twelve arms on C1 and six on C2, one shared reference arm's luck). What was fixed
before each result differs by arm (section 8): every arm's setting and bound came before its own scores, but the
later arms were chosen from earlier arms' reads, and C2's six from C1's. The worst-step and two-thread limits the site uses were not re-measured for the new
arms. A hosted run needs the user's word; nothing went to the site, no model was trained or changed. The study used 789.1 of the
800 workstation-equivalent CPU-hours the user allowed (420.0 before the pilot).

Words used below. A *decision* is one move FanBudget chooses with more than one legal move. A *world* is one
sampled order of the hidden draw pile. A *world-action* is one candidate move evaluated in one world. A *call* is
one batch of world-actions (the same worlds for every candidate). The *kernel* is the native search (GNRPA, 10,000
transitions) that plays one world to the end and returns a line and its score. *Reconciling* is the step that makes
worlds showing the same public screen play the same next move. A *repair* is a kernel search made during
reconciling, for a world that is forced onto a move its own line did not start with. *Judged* gains are measured by
the same search on held-out worlds (the hindsight judge); *fair* gains by the fair judge of 12-02, which finishes
the game with FanBudget on fresh decks and has no foresight.

## 1. The frontier before the pilot, and after it (real games)

| setting | CPU x control | score against the control | deals |
|---|---|---|---|
| ord-8 (half the worlds) | 0.53 | -4.89 % [-7.25, -2.59] | 1,280 (S1) |
| trans-2500 (a quarter of the kernel) | 0.51 | -4.83 % [-7.43, -2.33] | 1,280 |
| trans-5000 | 0.67 | -2.98 % [-5.34, -0.67] | 1,280 |
| joint-half (20,000 transitions, 8 worlds) | 0.79 | -5.17 % [-7.72, -2.75] | 1,280 |
| control (frozen FanBudget) | 1 | 0 | |
| joint-x2 (5,000 transitions, 32 worlds) | 1.32 | -0.18 % [-2.31, +1.88] | 1,280 |
| trans-20000 | 1.53 | -2.38 % [-4.53, -0.28] | 1,280 |
| trans-40000 | 2.43 | -0.87 % [-3.04, +1.30] | 1,280 |
| **tuned** (`low-seq-z2+ord-32`) | 2.10 (see below) | **+2.50 % [+1.01, +4.09]** | 4,185 (C1) |

Reading. Worlds buy score and kernel budget does not: halving the worlds costs 4.9 %, the tuned setting, which
doubles them together with the sequential rule, gains 2.5 %, while two and four times the transitions gain nothing
that S1 could see. So around the tuned setting the frontier's
slope is about 2 to 2.5 % of score for a doubling of CPU, and it flattens upward (the emulation below puts the next
doubling of worlds at about +1.6 %). A lever is worth having if it beats that exchange rate.

CPU of the tuned setting. REPORT.md gives x1.74: mean CPU a decision against the control's, at two threads a game,
on its own timing deals (E2). A second timing sample for this memo (100 C1 deals, four arms interleaved by deal, one
thread a game, no decision cache, 9 workers) gives 26.2 s against 12.5 s of CPU a game: x2.10 [2.03, 2.17] (a
decision: 0.97 s against 0.47 s, x2.08); the world-actions ratio is 1.99. Both are measurements of the same code on
different deals; the C1 figure is the one that belongs beside the C1 score, so the tuned setting buys +2.50 % for
about twice the CPU, not for 1.74 times. The other rows' ratios are REPORT.md's, a decision, on E2.

**After the pilot.** The Summary's table lists every arm played. `frontier/results/frontier.html` draws them on two
panels with shared scales, C1 above and C2 below: each arm against the tuned setting with its 95 % intervals, at its
CPU from C1's timing samples. Measured against the exchange rate above (2 to 2.5 % of score for a doubling of CPU),
the race was worth about two doublings on C1 (A +4.88 % at 1.05 x), and at under half the tuned setting's CPU the
arms without the reconciling step scored -0.41 % (N1), +1.85 % (N4, at 0.33 x) and +3.63 % (N3) against it. On C2 the arms that
keep the step sit within half a point of the tuned setting at 0.46 to 1.05 x its CPU, as does N5 (without it, on
twice A's worlds, at 0.85 x); N3 and N4 sit 1.6 to 2.2 points below it. The movement both sets leave open is
leftward, the same score for less CPU; C2's intervals (about 3.4 points either side) cannot establish it. By points
alone the C1 frontier is N4, S2, N3, R2, N5 and A, and the C2 frontier at C1's CPU N4, S2 and A (a ranking, no test).

## 2. Where the CPU goes and where the lost score sits

CPU of a tuned game (about 27 searched decisions, 26 s on one M3 Max core):

- By component (the known-deck kernel study, measured without hooks): kernel 78 %, projecting worlds to public
  screens 10 %, the proposal net 5 %, the rest 7 %.
- By kind of kernel search: 51 to 55 % are the first search of a world-action, 45 to 49 % are repairs.
- By place in the turn: decisions that follow another decision of the same turn with nothing new revealed are 34 to
  45 % of searched decisions and 34 to 41 % of CPU (stored games 45 % and 41 %; the player's own shadow run 34 %
  and 34 %, section 4.2).
- By fifth of the game: 33.5 / 28.1 / 21.4 / 12.6 / 4.4 %. The kernel is weakest where the CPU is spent (0.72 of a
  long search's score with nine or more turns left, 0.95 to 0.99 with four or fewer; kernel study).
- By path: the screen path (the proposer almost sure, effective moves below 1.25) is 10 % of decisions and little
  CPU; the ordinary path carries nearly everything.

Lost score, on 4,546 stored decisions of 36 questions (the decision bank, section 3), in judged % a decision
against the tuned setting's own choice:

| from | to | judged gain a decision |
|---|---|---|
| the proposer's first move | the control | +0.70 |
| the control | the tuned setting | +0.11 |
| the tuned setting | its two candidates with no noise (128 worlds) | +0.12 |
| ... | the third candidate added | +0.24 |
| ... | the fourth | +0.09 |
| ... | every legal move | +0.04 |

Of the +0.50 that is left above the tuned setting, three quarters lies outside the two moves it searches (the
headroom study of 12-02 found 65 % outside the menu, on other states). More worlds on the same two moves can reach
+0.12 at most, and reach it slowly: 64 worlds on both moves gets +0.06 to +0.07 for 1.96 times the CPU.

Where the noise in a comparison comes from. The two candidates are compared on the same worlds, in pairs that share
the pile's first four cards and reverse the rest.
- The pairing does almost nothing in the states that matter: within a pair the two worlds' differences correlate at
  +0.008, so a pair is two independent worlds.
- Which cards come next explains little: 64 % of the bank's states have a pile of at most five cards, and there the
  pile's order explains 2.6 % of the variance of the difference between the two moves. With the pile empty or at
  one card (30 % of states, nothing left to learn about this cycle) the difference still has a standard deviation
  of 13.5 to 15.6 % of the score a world.
- So the noise is the later shuffles and the kernel's own luck. The kernel study's three seeds give a spread of
  10.2 % of the score for one move in one world at 10,000 transitions, falling little with budget. Section 4.7 has
  the direct measurement made for this memo.

**A small model that ties these numbers together.** Fit on the bank, the true difference between the proposer's
first two moves is small in four decisions out of five (a spread of 4.4 % of the score around the proposer's lean)
and large in the fifth (22.6 %). The comparison's error is 14.5 % a world, so 3.6 % on 16 worlds, 2.6 % on 32 and
1.8 % on 64. A choice by the sign of a noisy difference loses, for a spread t and an error s,
t/sqrt(2 pi) x (1 - t/sqrt(t^2 + s^2)). For the small component that is 0.40 % a decision on 16 worlds, 0.24 % on
32 and 0.13 % on 64; times its weight of 0.79, 0.31, 0.19 and 0.10 (the large component adds little: its choices
are clear at any of these counts). That gives +0.13 for the control to the tuned setting (emulated +0.11, and
+2.50 % in games for the whole tuned setting) and +0.08 for doubling again (emulated +0.07). The same formula prices the kernel's luck (section 6.4): with the luck's
58 % of the variance gone, 32 worlds would lose 0.09 instead of 0.19; with it half shared between the candidates,
0.14.

## 3. How the levers were measured before any game

**The decision bank.** 4,546 decisions of 36 questions in all five collections (hajime 1 question, hif 19, idolroad
8, nia 5, the user set 3), taken from the stored games of the headroom study of 12-02 (72 deals; none of them is a
C1 deal), each with the kernel's reconciled score of every legal move in 128 or more worlds. A rule is emulated on a random part of a state's
worlds, drawn as FanBudget's sampler draws them (pairs), and its choice is valued on the worlds it did not see.
`frontier/sim.py`. The player's race loop, given the same score vectors, picks the same move and does the same
work as the emulated one in 20,000 of 20,000 synthetic states (`frontier/test_race.py`); that test does not
exercise the sampler, the deadline or the reconciling step, which the timing sample and the stage itself run.

**From judged gains to game score: two calibrations, both shown.**
1. The anchor. The one real contrast at hand: the tuned setting against the control is +2.50 % [+1.01, +4.09] in
   games and +0.101 judged % a decision in the emulation (collection-equal). That is 24.8 % of game score for one
   judged % a decision (10 to 40 by the interval). It is a contrast between two-candidate rules, so it may flatter
   a rule that gains by reaching a third candidate.
2. The fair judge's ratios. On 12-02 a judged gain kept 0.65 of its size under the fair judge when one card play
   replaced another, and 0.19 when a drink or the end of the turn was involved; times about 28 decisions a game.
   This gives the tuned setting +1.4 % over the control, below the measured +2.5 %, so it is the cautious one.

**What the emulation cannot see.** It judges with the same kernel that the player uses, so a rule that agrees with
the kernel's foresight looks better than it plays. Its states come from games an oracle-guided player played. One
collection (idolroad, 8 questions) carries most of the pooled gain of every rule that widens the menu. The stored
scores of a state were reconciled over all of its worlds together, so the worlds a rule chooses on and the worlds
that value its choice are different worlds whose scores were not computed apart. And the rules compared here are
the survivors of several hundred tried on the same bank; fitting the prior on other questions does not undo that
choice. Section 8 lists these threats; the pilot (section 6) is the check.

## 4. The levers

Each lever: what it changes, why it should pay, the evidence, what it is predicted to do, and where it stands.
Emulated gains are judged % a decision against the tuned setting, pooled over the bank's states, with the CPU as a
multiple of the tuned setting's.

### 4.1 Search a third candidate, and let the proposer's confidence decide how long (the race)

**What.** The ordinary and rich paths become one race. Start with the proposer's first three moves on 16 worlds.
After each block, turn every candidate's paired difference to the proposer's first move into a posterior: prior
mean 0.024 x the difference of the log-probabilities (and -0.019 for a drink against a card), prior spread a mix of
two scales (0.79 weight at 0.044, 0.21 at 0.226, fitted on the bank and stable across halves). Drop a candidate
whose posterior is one standard error behind the leader; stop when one is left or after the last block.
`policy.race_look`; arm A is 16 then 32 worlds (`race3-16x2`), arm B 8, 16, 24 (`race3-8x3`).

**Why it should pay.** Three quarters of the score still lost sits outside the two moves searched (section 2). The
frozen player has a wide path, but it opens only when the proposer is unsure and the bank is full, and it weighs
all three candidates with one fixed shrinkage. The race looks at the third move everywhere, cheaply, and the prior
does two things a plain comparison cannot: it lets a clear leader end the search after one block (so the third
candidate costs little where it has no chance), and it asks more evidence of a move the proposer ranks low (so a
lucky third move does not win on 16 worlds). Without the prior the same race (8, 16, 24 worlds, the same stop)
reaches +0.073 at 0.64 x CPU; the race without a prior nearest to arm B's cost (one more look, 0.71 x) reaches
+0.110 where arm B's emulation has +0.180.

**Emulation** (cross-fitted: the prior fitted on half of the questions, used on the other half).

| rule | CPU x tuned | judged gain a decision |
|---|---|---|
| two candidates, race 8/16/24 | 0.49 | -0.026 [-0.051, -0.004] (the control, at the same cost: -0.113) |
| three candidates, 8/16 | 0.57 | +0.121 [+0.012, +0.261] |
| three, 8/16/24 (arm B) | 0.71 | +0.180 [+0.067, +0.321] |
| three, 8/16/24/32 | 0.82 | +0.208 [+0.096, +0.349] |
| four, 8/16/24/32 | 1.00 | +0.268 [+0.146, +0.416] |
| three, 16/32 (arm A) | 1.09 | +0.239 [+0.128, +0.378] |
| four, 16/32 | 1.36 | +0.300 |
| four, 16/32/64 | 1.95 | +0.382 |
| two candidates, 64 worlds (more of the same) | 1.96 | +0.070 [+0.044, +0.096] |

Collection-equal, arm A is +0.189 [+0.116, +0.278] and arm B +0.141 [+0.067, +0.228]. By collection A gains hajime
+0.05, hif +0.13, idolroad +0.55, nia +0.09, the user set +0.13: positive everywhere, but idolroad's eight
questions carry more than half. 83 % of the 36 questions gain; the median question gains +0.09. By kind of
decision, of A's pooled +0.244: one card for another +0.160, timing (a drink, or the end of the turn, against a
card) +0.084, of which +0.041 is "end the turn instead of the play", the one switch the fair judge scored below
zero on 12-02.

**Predicted in games** (registered in PILOT.md before any game): A +2.8 % (fair ratios) to +4.7 % (anchor) at 1.05
to 1.1 x the tuned setting's CPU; B +2.3 % to +3.5 % at 0.7 x.

**Result.** Section 6.

### 4.2 Do not search the same turn twice (turn-plan reuse)

**What.** When FanBudget evaluates a move, the reconciling step already fixes what every world does next: after
the root move all sampled worlds still show one public screen (nothing has been drawn), so they must agree on the
next move; the search takes the two moves most of their own lines start with, tries both on all the worlds, and
keeps the one with the larger sum; and so on down the turn. Then the player makes the root move, arrives at exactly
that screen, and searches it again from nothing. `fbtune/plan.py` keeps the chain the call already settled, and
with `reuse="plan"` the player plays it while the screen is the one predicted (same pile, same public screen, at
least 16 worlds behind the step, every block of a race agreeing), and searches as before otherwise.

**Why it should pay.** It is the same kind of comparison a fresh search would make (two moves, the same number of
worlds, the same kernel), already paid for. The fresh search differs in two ways: it compares the proposer's two
moves, the recorded one compares the two moves the worlds' own lines prefer; and its worlds are new.

**Evidence before the games.**
- Emulated on the bank: the tuned setting with reuse +0.096 [+0.039, +0.174] at 0.58 x CPU; arm A with reuse +0.216
  at 0.65 x. The emulation is kinder than the player (addendum 1 lists how), and its gain came from the recorded
  move reaching outside the proposer's two.
- The player's own shadow run (the tuned setting searching as always, recording what reuse would have played; the
  games are identical to the stored ones): see section 6.2. In short, a recorded move is there at 38 % of
  searched decisions, equals the fresh search's pick in 74 %, and where the two differ a third sample of 32 new
  worlds cannot tell them apart on average.

**Predicted in games:** the tuned setting with reuse within 1 % of the tuned setting at about 0.65 x its CPU; arm A
with reuse keeps arm A's gain at about 0.75 x.

**A second rule, read off the shadow run.** On new worlds the recorded move is level with a new search's pick where
it is the proposer's first move, ahead where it lies outside the moves a new search compares, and behind where it
is the proposer's second move (section 6.2; mean advantages on 100 deals, none of them sure of its sign). Selective
reuse plays the recorded move unless it is the proposer's second: 0.72 x the tuned setting's CPU instead of 0.63 x
(timing sample 2), and the probes' sum a game moves from -0.2 % to +0.9 % (se 0.7) in the search's own terms. Arm
`reusesel-tuned` (PILOT.md addendum 2); the rule is by the proposer's rank.

**Result.** Section 6.

### 4.3 Let the search's own lines name the candidates (votes as the menu)

**What.** Every world's kernel search returns a whole line, so after one search a world from the decision itself
the first moves of those lines are votes. Search the two (or three) most-voted moves, plus the proposer's first
move, instead of the proposer's first two. Inside a turn the votes are free: they are the recorded plan of 4.2.

**Why it might pay.** The proposer never saw this deal's worlds; the votes did. In the emulation the most-voted
move is outside the proposer's first two at 11 % of continued decisions, and those are the decisions where a third
candidate is worth most.

**Emulation** (`frontier/run7.py`; cost: one search a world from the decision, then for each candidate the worlds
that did not vote for it). Votes for two candidates on 32 worlds: +0.220 [+0.093, +0.368] at 1.09 x; on 24 worlds
+0.141 at 0.82 x; with the proposer's first move added and the prior of 4.1: +0.186 at 0.59 x, +0.263 at 0.88 x,
+0.308 at 1.17 x. That is the race's frontier again, a little above it at low cost and level with it at 1 x; it
loses in hajime and gains most in idolroad. The emulation takes its votes from each world's best stored move, which
is cleaner than a real line's first move.

**Standing.** Not built into the player as a menu. The shadow probe of 4.2 is the first real evidence on it: where
the recorded (voted) move lies outside the moves the search compared, 32 new worlds put it +1.12 % ahead of the
tuned setting's pick on average (se 0.55 by deals; it wins 52, ties 18 and loses 39 of 109 probes), about half of
what the emulation promised; that happens at 4 % of all decisions. Selective reuse (4.2) already plays those moves. The fuller form, a race whose candidates are the
proposer's first three and the recorded move, is the natural next build if the race itself holds in games.

### 4.4 A cheaper reconciling step, or none (measured; the "none" end played in games)

Repairs are 46.5 % of all kernel searches and the step is 55 to 60 % of a call's CPU, so it looked like the largest
saving left. Counted in the player (section 6.3): following a clear majority of the worlds' own lines without
trying the other move would skip 5 to 19 % of the searches, and in those comparisons the less-voted move wins a
fifth to a third of the time. The reconciling bench (section 6.5) then priced nine ways to reconcile the same first
searches: cheaper repairs lose score in proportion to what they cut, lines replayed in place of repairs lose most,
and only repairs at half the budget look neutral, for 18 % of a call. None of these is a lever.

The open question was the other end: drop the step. Each world's own first search then scores its candidate,
which lets a world play with knowledge of its own draws, and the step exists to prevent exactly that; but its
measured value a decision is small (about -0.05 % of score by the frozen yardstick, interval across zero) and its
price is half the CPU. Four arms test it in games: N1 and N2 on the tuned setting (PILOT.md addendum 5), N3 and N4
on the races (addendum 6). Without the step the tuned setting costs 0.447 x its CPU, less than the frozen player,
and its slowest step falls from 10.1 to 2.5 CPU-seconds (section 7).

N1's final read (section 6.1): -0.41 % [-1.72, +0.94] against the tuned setting on 4,185 deals. In the tuned
setting the step is worth +0.41 % [-0.94, +1.72] of score for 2.24 times the CPU. That is the largest single saving found in
this memo, and it frees CPU that other levers can spend (N3 to N5, section 6.1).

Why a step that removes a known bias might be worth little here: context and a hypothesis, not measured in this
study, and the papers were not re-read for it. Sampling the hidden information and searching each sample as if it
were known is perfect-information Monte Carlo. Frank and Basin (1998, for bridge) named two of its errors: strategy
fusion (a world plays as if it knew its own future, so each candidate looks better than any real policy could make
it) and non-locality (a position's value can depend on play outside its own subtree, for example on what an
opponent's choices reveal). Long, Sturtevant, Buro and Furtak (AAAI 2010) studied when the method does well in model
game trees through properties of the tree: how correlated the leaves are, its bias, and how soon the hidden
information is disambiguated. Those properties are worth measuring here; this study did not. The hypothesis: this
game has no opponent whose choices reveal anything, and the hidden pile is revealed card by card each turn, so
strategy fusion is the error that matters; a bias both candidates share does not change which one is chosen, and the
step removes it only on the moves it compares. Nothing here tests that. The caveat is the one in section 8: every
judged figure in this memo is scored by the same kind of search, so the step's value is measured here only by games,
which is why the N arms were played and not emulated.

### 4.5 A two-candidate race for the low end

For a cheaper player than the tuned one, the first thing to drop is certainty that is already there. Emulated (a
projection: no arm of it was played, and the emulator was not shown to make the same choices as the player): two
candidates in blocks of 8 with the prior and a one-standard-error stop reach -0.026 at 0.49 x (the control costs
the same and sits at -0.113), and 16 then 32 worlds with the same stop reach +0.016 at 0.75 x, judged as good as the
tuned setting's choices for three quarters of its CPU. This is the tuning study's sequential rule (`low-seq-z2`, which made the
screen path cheaper at no loss in games) moved to the ordinary path, with the proposer as the prior. It is a
smaller gain than 4.1 at every cost, so it matters only if the third candidate fails in games.

### 4.6 The kernel's foresight in timing decisions (not tested here)

The fair judge of 12-02 kept 0.65 of a judged gain when one card replaced another and 0.19 when a drink or the end
of the turn was involved; where the oracle ended the turn instead of FanBudget's play, the fair gain was -1.02 %
against +3.97 % judged; where it kept a drink FanBudget used, +2.26 % [+0.18, +4.42] fair. Every lever above is
scored by the judged kind of evidence, so every one of them inherits this. Two cheap consequences:
- In the race, the fitted prior already asks more of a drink than of a card (-0.019). The fair judge says the
  same thing more strongly, and says "end the turn" should be asked for more still. A handicap of that kind cannot
  be fitted on the bank (the bank's judge has the foresight); it needs either games or fair-judge labels.
- How often it can matter: of 136 ordinary decisions audited in tuned games (section 6.4), the two candidates were
  two cards in 110, a drink against a card in 19, two drinks in 3, and the end of the turn against a card in 4
  (the card was played in all four). So today's two-candidate player rarely gets to end a turn early by its own
  comparison. The question grows with the menu: in the bank the end of the turn is among the proposer's first two
  moves in 7 % of states and is its third move in 17 %.
- Test, when wanted: arm A with one extra rule, "the end of the turn replaces a card play only if it leads by two
  standard errors", against arm A. From A's own picks: the switch is worth +0.041 judged of A's +0.244, so if it
  is fair-negative as on 12-02 the rule gains score and saves nothing; about 25 CPU-hours.

### 4.7 Make the candidates share the kernel's luck (measured here; the change itself is the kernel's)

58 % [40, 70] of the variance of a comparison between two moves is the kernel's own luck, and the two candidates'
luck in one world is uncorrelated (section 6.4; 136 decisions of 20 deals). So more than half of what the worlds
are sampled for is not the hidden cards at all. A projection from that: if the two searches of one world shared
their luck at a correlation of 0.5, a comparison would be as sharp as with 1.4 times the worlds, about +1.2 % of
score if the emulated value of more worlds holds, and it would stack with the levers above because it changes the
noise, not the rule. Section 6.4 lists three ways to get there; section 6.5 tries the one that needs no change to
the kernel, and finds less than this: exchanging lines between the candidates correlates their luck at +0.31 and
makes a comparison as sharp as 1.2 times the worlds, not 1.4, while changing what is estimated. So the lever is
smaller than projected unless the kernel itself shares its search between the two candidates.

### 4.8 The proposer (UINet 2.2), and why it stacks

The 2.2 retrain raised the share of decisions whose best searched move is in the first two by 1.2 points and
FanBudget's score by +1.49 % [+0.45, +2.51] on E2 at no CPU; in the confirmation the tuned setting with 2.2 was
+1.25 % over the tuned setting with 2.1; that gain was measured with the tuned setting alone, and on any other row
of this memo it is untested. A better first two and a third candidate attack the same loss (the best
move missing from the menu), so their gains will overlap in part, but the race needs the proposer's probabilities
only as a prior, and a sharper proposer makes the race stop sooner. Not measured together.

### 4.9 Projection and bookkeeping

Projecting worlds to public screens is 10 to 11 % of decision CPU (the profile of section 6.5: 0.87 ms a
projection, 42,000 in ten games) and the proposal net 2 to 5 %. Reuse removes a third of
both with the searches. The kernel study lists a cheaper projection as untested; nothing here adds to that.

## 5. What does not move the frontier (emulated, same bank)

| idea | result (judged gain a decision, CPU x tuned) |
|---|---|
| another estimator for the comparison (log of pair sums, log, median, trimmed, sign, winsorised) | sum -0.115, others -0.106 to -0.198 at 16 worlds: none better than the plain sum |
| shrinking the difference to the proposer with one scale | +0.02 to +0.04 at best; the two-scale prior does this and more inside the race |
| a schedule of worlds by turns left | on the same line as "fewer or more worlds": -0.033 at 0.84 x, +0.023 at 1.35 x |
| skipping the search when the proposer is sure | -0.033 at 0.94 x (p >= 0.9), -0.010 at 0.97 x (p >= 0.95): the screen path already does it |
| successive halving over three or four candidates | +0.083 at 0.89 x, +0.100 at 1.00 x: below the race with the prior (+0.21, +0.27) |
| the menu's width from the proposer's probabilities | +0.095 to +0.181, below a fixed three or four |
| sampling the pile's order evenly, or balancing the next hand | the order explains 2.6 % of the variance in the 64 % of states with at most five cards in the pile |
| another pairing of worlds | within-pair correlation of the difference is +0.008 already |
| more kernel budget (real games, S1) | 20,000 transitions -2.38 %, 40,000 -0.87 %, both dearer |
| more worlds on the same two moves | +0.045 at 1.47 x, +0.070 at 1.96 x: the slope every lever has to beat |

## 6. What was measured in the player

### 6.1 The pilot's arms in games

All arms are played on the confirmation's C1 deals (5 collections, 837 deals each at the final read), paired by deal
with the tuned setting's and the control's stored games. Scores are the reader's (`frontier/pilot_read2.py`, with
`fbtune/stats.py`): the log of the score ratio a deal, averaged within each family, families weighing equally within
each collection and the five collections equally, shown in percent; 95 % intervals from 20,000 resamplings of
families and then deals within each family. CPU is a multiple of the tuned
setting's from a same-machine timing sample (one thread a game, arms interleaved by deal, no decision cache).
Every read is in `frontier/results/reads.log`; the reads themselves are `out/frontier/read-*.txt`. The
intervals quoted here are the reader's printout, which rounds values already rounded to three decimals: an endpoint
can differ by 0.01 from the unrounded value the verdicts use and the chart draws (A's upper end, 6.5646, prints as
+6.57).

**The race (arms A and B; final read, 4,185 deals).**

| arm | CPU x tuned | against the tuned setting | against the control | prediction |
|---|---|---|---|---|
| A `race3-16x2` | 1.05 [1.01, 1.09] | **+4.88 % [+3.25, +6.57]** | +7.50 % [+5.39, +9.81] | P-A (+1 % and above 0, CPU at most 1.1): holds |
| B `race3-8x3` | 0.67 [0.64, 0.70] | **+3.59 % [+1.81, +5.58]** | +6.18 % [+3.96, +8.76] | P-B (at least 0, CPU at most 0.75): holds, and dominates the tuned setting |
| A against B | | +1.25 % [-0.22, +2.72] | | |

The registered transfer held at full size: the emulator's judged gain a decision, turned into game score by the
anchor of section 3, predicted +4.70 % for A and +3.50 % for B; the games gave 1.04 and 1.03 times that. The
mechanism matches the emulation too: on the searched path A picks the proposer's first, second and third moves
68.1 %, 23.0 % and 8.9 % of the time (B 68.1 / 22.9 / 9.0), and stops after one block in 44 % of decisions (B:
38 % after one, 14 % after two). What failed is the shape (P-shape): idolroad carries 39 % of A's log gain and
52 % of B's, not "more than half" for both, and the collection that gains least is not hajime. Idolroad amplifies
every search improvement, not the race in particular: the tuned setting's own gain over the control is +5.3 %
there against +1.0 to +2.6 % elsewhere, and the race picks the third move no more often there (8.5 % of searched
decisions against 6 to 10 % elsewhere, rr < 418).

**Reuse of the turn's plan (final read, 4,185 deals).**

| arm | CPU x tuned | against the tuned setting | against the control | prediction |
|---|---|---|---|---|
| `reuse-tuned` | 0.63 [0.60, 0.67] | **+1.12 % [-0.61, +2.83]** | +3.65 % [+1.29, +6.13] | P-R1 (at least -1 %, CPU at most 0.65): holds at the point (addendum 3 reads a cost bound at the point, written after the timing and before any score; the interval's upper end is 0.669) |
| `reuse-race3-16x2` | 0.81 [0.75, 0.86] | **+4.13 % [+2.32, +6.03]** | +6.73 % [+4.45, +9.18] | P-R2: score part holds, cost part missed (0.81 > 0.75) |
| `reuse-race3-16x2` against A | | -0.71 % [-1.89, +0.50] | | |
| `reuse-race3-16x2` against `reuse-tuned` | | +2.98 % [+1.46, +4.64] | | |

The interim read (2,090 deals) had +1.06 % and +4.34 %. Reuse plays the recorded move in 40 % of `reuse-tuned`'s
decisions and 35 % of R2's; where it can be measured against its own search it reads -0.71 % [-1.89, +0.50] (R2
against A). With reuse the tuned setting sits above the chord at 0.63 x (the chord there is -1.72 %), and arm A's
race at 0.81 x scores within a point of A at 1.05 x. By points R2 is on the final frontier (section 1); R1 is not,
as N4, S2 and N3 all score more for less CPU. The third reading of the same lever, the selective rule (R3 `reusesel-tuned`, the recorded move reused unless it is
the proposer's second move, which is searched afresh; final read, 4,185 deals), is +1.59 % [-0.11, +3.21] against the
tuned setting at 0.72 x its CPU and +0.46 % [-0.28, +1.22] against plain reuse (R1) for 1.14 x R1's CPU; on the deals
its rule was not fitted on (rr >= 20) +1.67 % and +0.36 % [-0.39, +1.14]. P-R3's score part holds (its point above
R1's on all deals and on rr >= 20); its cost part, kernel searches at most 0.73 x on the read's own deals, is missed
by a hair (0.7366 x; 0.727 x in its timing sample), so P-R3 fails. The interim read (2,090 deals) had the same
point, +1.59 % [-0.34, +3.50], and +0.53 % against R1. It reuses 31 % of decisions against R1's 40 %, and the score it
buys back is within noise of none: R3 sits above the chord (-1.32 % at its CPU) but under B, S1 and N3, which score
more for less.

**The reconciling step dropped (N1; final read, 4,185 deals).**

| arm | CPU x tuned | against the tuned setting | against the control | prediction |
|---|---|---|---|---|
| N1 `norecon-tuned` | 0.45 [0.42, 0.48] | **-0.41 % [-1.72, +0.94]** | +2.08 % [+0.56, +3.71] | P-N1 (at least -1.5 %, CPU at most 0.60): holds; above the chord (-2.58 % at its CPU), interval included |

The interim read (2,090 deals) had -0.52 % [-2.42, +1.39]. Without the step the setting makes 0.521 x the tuned
setting's kernel searches on the same world-actions (0.997 x), its slowest decision takes 2.5 CPU-seconds against
10.1, and it picks the proposer's first move in 67 % of searched decisions and its second in 33 % (0.2 % other moves). So the step costs 2.24 x the CPU of the setting without it and
is worth +0.41 % [-0.94, +1.72] of score: the bench's guess (section 4.4, 0 to -2 %)
was right in sign and size. By collection the loss is within a point everywhere (account +0.8, the others -0.5 to
-0.9), none of the five intervals excluding zero.

**The step kept while every unfinished world shows one screen (N2; its one registered read, rr < 418, 2,090 deals).** Addendum 5 registered
N2 to rr < 418 only, so this is its read. Read with N1, whose own figure on these deals is its interim.

| arm | CPU x tuned | against the tuned setting | against the control | prediction |
|---|---|---|---|---|
| N2 `turnrecon-tuned` | 0.73 [0.70, 0.77] | **-1.91 % [-3.66, -0.11]** | +1.50 % [-0.27, +3.40] | P-N2 (at least -0.5 %, CPU at most 0.92): fails; below the chord (-1.26 % at its CPU, the chord drawn with the full-C1 control anchor, as registered) |
| N2 against N1 | 1.64 x N1's | -1.40 % [-2.80, -0.08] | | |

Reconciling only while every unfinished world still shows one screen is worse than not reconciling at all, and
costs 1.64 x as much: N2 makes 0.741 x the tuned setting's kernel searches (N1 0.520) on the same world-actions. (The
code, `fbtune/norecon.py`, has no turn counter: it reconciles while all unfinished worlds share one screen and leaves
each group alone from the first split, which the hidden draws mostly cause at the next turn.) Half a reconciling step
is dominated by a cheaper arm on the same deals, N1. It is not the only design so dominated: N1 is in turn below N4,
+2.26 % [+0.71, +3.94] for N4 at 0.74 x N1's CPU, and by points alone R1, R3, S1 and B sit below cheaper arms
(section 1). Why the half step loses more than none is not measured here.

**Reuse stacked on arm B's race (S1, S2; final read, 4,185 deals).** By addendum 4's rule (read off the reuse arms'
interim) the stack uses plain reuse. S2 also keeps only two moves after the first look and stops at half a
deviation. Read with B as well (`--tag joint`), so that the reader prints reuse's value inside B's race.

| arm | CPU x tuned | against the tuned setting | against the control | prediction |
|---|---|---|---|---|
| S1 `reuse-race3-8x3` | 0.61 [0.57, 0.65] | **+3.63 % [+1.96, +5.44]** | +6.22 % [+4.08, +8.69] | P-S1 (at least -1 %, at least +1.5 % against the control, CPU at most 0.56): score part holds, cost part missed |
| S2 `reuse-race3q-8x3` | 0.46 [0.43, 0.48] | **+2.16 % [+0.49, +3.96]** | +4.71 % [+2.68, +7.08] | P-S2 (at least -1.5 %, at least +1.0 % against the control, CPU at most 0.46): holds at the point |
| S1 against B (reuse's value in B's race) | 0.91 x B's | +0.04 % [-0.85, +0.92] | | |
| S2 against S1 (the third move and the full stop) | 0.75 x S1's | -1.42 % [-2.42, -0.42] | | |

The interim read (2,090 deals) had S1 +3.10 % and S2 +2.24 % [+0.06, +4.44]; on all the deals both intervals clear
zero by half a point or more. Reuse costs B's race nothing that the games can see: S1 and B tie on 2,344 of 4,185
deals and differ by +0.04 %, for 9 % less CPU. In the tuned setting reuse was worth +1.12 % (R1) and in A's race
-0.71 % (R2 against A); none of the three intervals excludes zero, so reuse reads as free everywhere and its CPU
saving as what it buys. S2 beats the tuned setting at under half its CPU with its interval clear of
zero, at about the control's CPU (0.46 x against 0.48 x) and +4.71 % over the control. What S2 drops (the third move
after the first look, the stop at half a deviation) costs 1.42 %, the one contrast in the stack whose interval
excludes zero, and saves a quarter of S1's CPU. Reuse replaces 20 % of S1's decisions and 15 % of S2's; S2's half-deviation
stop ends 59 % of its races after the first look (S1: 38 %).

**The races without the reconciling step (N3, N4; final read, 4,185 deals).** Read jointly with A, B and N1 so
that the reader prints the step's value three times on the same deals. The interim read (2,090 deals) had N3 +3.41 %
[+1.02, +5.89] and N4 +1.62 % [-0.48, +3.80], N3 -1.43 % against A and N4 -1.26 % against B; it decided N5 by
addendum 7's rule.

| arm | CPU x tuned | against the tuned setting | against the control | prediction |
|---|---|---|---|---|
| N3 `norecon-race3-16x2` | 0.47 [0.45, 0.50] | **+3.63 % [+1.92, +5.50]** | +6.22 % [+4.08, +8.67] | P-N3 (at least +1.0 %, CPU at most 0.55): holds; above the chord (-2.47 % at its CPU), interval included |
| N4 `norecon-race3-8x3` | 0.33 [0.31, 0.36] | **+1.85 % [+0.26, +3.53]** | +4.39 % [+2.34, +6.71] | P-N4 (at least -1.0 %, at least 0 against the control, CPU at most 0.38): holds; above the chord (-3.12 % at its CPU), interval included |
| N3 against A | 0.45 x A's | -1.19 % [-2.47, +0.15] | | the step's value in A's race |
| N4 against B | 0.49 x B's | **-1.68 % [-2.98, -0.43]** | | the step's value in B's race |
| N1 against the tuned setting | 0.45 x | -0.41 % [-1.72, +0.94] | | the step's value in the tuned setting |
| N3 against N1 | | +4.06 % [+2.33, +5.94] | | A's race against the tuned setting, both without the step |
| N3 against N4 | | +1.75 % [+0.43, +3.15] | | |

N3 keeps three quarters of A's gain over the tuned setting (+3.63 % against A's +4.88 %) for 45 % of A's CPU. It
scores above the tuned setting at under half of its CPU, and it sits at the control's CPU (0.47 x against 0.48 x)
with +6.22 % over the control. It scores what S1 and B score (+3.63 % and +3.59 %) at 0.77 and 0.70 of their CPU. It
costs about what S2 costs (0.47 x against 0.46 x) with a point 1.5 higher against the tuned setting on the same
deals; that pair was not read on C1, and addendum 8 reads it on C2. N4 keeps about half of B's gain (+1.85 % against
+3.59 %) for 49 % of B's CPU; it is the cheapest arm read and the cheapest with its interval clear of zero. The step
is worth 1.68 % in B's race, the one place among the three where its interval excludes zero, 1.19 % in A's and 0.41 %
in the tuned setting. Its mechanism is the races' own: N3 picks the proposer's three moves 68.4 / 22.6 / 8.9 % of the
time and settles 44.8 % of decisions at the first look (A 68.1 / 23.0 / 8.9 % and 43.9 %), N4 68.1 / 23.0 / 8.9 % and
39.6 % (B 68.1 / 22.9 / 9.0 % and 38.5 %), so what the step changes is the comparison, not which moves are
compared. By addendum 7's rule, read at the interim (N3's point against A at least -1.5 %; it was -1.43 %), N5, A's
race on blocks of 32 worlds without the step, is played: the CPU the step freed, spent on worlds.

**A's race on twice the worlds, without the step (N5; final read, 4,185 deals).** Read jointly with A and N3. The
interim read (2,090 deals) had +4.43 % [+2.37, +6.63] and -0.47 % against A; by addendum 8's rule (that point at
least -1.0 %) the second half was played.

| arm | CPU x tuned | against the tuned setting | against the control | prediction |
|---|---|---|---|---|
| N5 `norecon-race3-32x2` | 0.85 [0.81, 0.89] | **+4.71 % [+3.05, +6.49]** | +7.33 % [+5.22, +9.77] | P-N5 (at least +4.0 %, at least 0 against A, CPU at most 1.0): fails, on A |
| N5 against A | 0.81 x A's | -0.16 % [-1.38, +1.11] | | |
| N5 against N3 | 1.80 x N3's | +1.04 % [-0.18, +2.26] | | the worlds bought with the freed CPU |

Spent on worlds, the CPU the step freed moves the point against A from N3's -1.19 % to N5's -0.16 %, for 0.85 x the
tuned setting's CPU against A's 1.05: on C1, N5's point is A's for a fifth less CPU. Its interval against A is about
1.3 points either side of zero, so how much of the step's value the worlds bought back is not established. Doubling the worlds was emulated at
about +1.5 % (section 3); here it is +1.04 % [-0.18, +2.26] over N3. N5 settles 52 % of decisions after one block (A
44 %) and picks the proposer's moves 68.1 / 22.6 / 9.3 %; its slowest step is 5.2 CPU-s against the tuned setting's
7.5 in the same sample. Its point against the tuned setting (+4.71 %) met addendum 8's rule for step 4, N5 on C2.

**On held-out families (C2; PILOT.md addendum 8).** The designs went on to C2, the confirmation's other set: the
HIF core's 120 questions in 89 families, none in the tuning set, and none (question or family) among C1's 76 hif
questions; 774 deals, 6 or 7 a question. Each arm's games are paired with the tuned setting's and the control's
stored C2 games (`frontier/c2_read.py`: the deal-equal point, the interval that resamples questions then deals,
20,000 resamples; one read an arm). N3 is the one confirmatory arm, named before any C2 game; the others are
exploratory and every interval is nominal. CPU is the C1 timing samples'; the kernel searches are exact on C2's own
games and track C1's (N3 0.48 x against 0.54 x, S2 0.40 against 0.41, A 1.01 against 1.00, N4 0.32 against 0.35,
B 0.60 against 0.61; N5 0.91 against 1.03).

| arm | CPU x tuned | on C2 against the tuned setting | against the control | verdict (C1 bar) | C1 final | C1, hif collection |
|---|---|---|---|---|---|---|
| N4 `norecon-race3-8x3` | 0.33 | -1.64 % [-4.96, +1.86] | +1.65 % | inconclusive (misses -1.0 %) | +1.85 % | -0.39 % [-3.94, +3.26] |
| S2 `reuse-race3q-8x3` | 0.46 | +0.45 % [-2.95, +4.09] | +3.81 % | inconclusive (meets -1.5 %) | +2.16 % | +1.69 % [-2.19, +6.02] |
| **N3** `norecon-race3-16x2` | 0.47 | **-2.18 % [-5.49, +1.23]** | +1.09 % | **inconclusive (misses +1.0 %)** | +3.63 % | +2.75 % [-1.21, +7.16] |
| B `race3-8x3` | 0.67 | -0.44 % [-3.99, +3.25] | +2.88 % | inconclusive (misses 0) | +3.59 % | +3.21 % [-0.59, +7.41] |
| N5 `norecon-race3-32x2` | 0.85 | +0.21 % [-3.60, +4.04] | +3.55 % | inconclusive (misses +4.0 %) | +4.71 % | +5.30 % [+1.48, +9.80] |
| A `race3-16x2` | 1.05 | +0.47 % [-2.76, +3.93] | +3.83 % | inconclusive (misses +1.0 %) | +4.88 % | +4.20 % [-0.06, +8.60] |
| the tuned setting | 1 | | +3.34 % [+0.25, +6.47] | (the confirmation's) | | |
| N3 against A | | -2.64 % [-5.65, +0.38] | | the step's value in A's race | -1.19 % | -1.40 % [-4.92, +2.83] |
| N3 against S2 | | -2.62 % [-6.26, +1.08] | | | | |
| N5 against A | | -0.27 % [-3.77, +3.11] | | twice the worlds in place of the step | -0.16 % | +1.06 % [-2.42, +5.04] |
| N4 against B | | -1.20 % [-4.63, +2.58] | | the step's value in B's race | -1.68 % | -3.48 % [-7.23, -0.15] |

Intervals on C2 resample questions then deals; on C1 families then deals, with C1's collection-equal weighting. The C1 columns are other deals and other
questions, given for comparison only.

No arm is held or reversed on C2: every interval spans zero, and they are about 3.4 points wide on either side.
What C2 shows is a pattern, not a verdict. The arms that keep the reconciling step score at the tuned setting's level
(A +0.47 %, S2 +0.45 %, B -0.44 %), and so does N5, which drops it but plays twice A's worlds (+0.21 %;
-0.27 % against A, -0.16 % on C1); the two arms that drop it on their race's own worlds sit below it (N3 -2.18 %,
N4 -1.64 %). The step's value in A's race is 2.64 % on C2 against 1.19 % on C1 (its deal-resampled interval on C2, [-4.96, -0.26], excludes zero; the
questions-then-deals one does not), and in B's race 1.20 % on C2 against 1.68 % on C1: on both sets the step is worth
something in the races, more than in the tuned setting on C1 (0.41 %), and the two races do not agree on whether it is
worth more on C2. The race's own gain on C1 does not appear on C2: A +4.88 % on C1 against +0.47 % on C2, B +3.59 % against -0.44 %.
A rough check, not a registered one (the two intervals' half-widths in quadrature): against C1 as a whole the gap is
larger than the two intervals allow together for A (4.4 points against 3.7) and about at the limit for B (4.0
against 4.1); against C1's hif collection, the nearest C1 has to C2 (no question or family in common), it is within
them (A +4.20 % [-0.06, +8.60], the only collection whose interval reached zero: 3.7 against 5.5; B 3.7 against 5.4).
Idolroad (+9.82 % for A) lifted the C1 average. So C2 neither confirms nor refutes the race. It does not support N3's C1 standing:
the confirmatory arm's point is below the tuned setting's and misses its bar. N3's search runs on C2 as on C1 (picks
by the proposer's rank 68.8 / 22.8 / 8.4 %, one block in 43 %; counted after its read, without scores), so the
difference is in what the same search is worth there, not in what it does. The design whose C2 point is at the
tuned setting's level for under half its CPU is S2, which keeps the step: +3.81 % [+0.06, +7.76] over the control at about the
control's CPU (0.46 x against 0.48 x), where the tuned setting gives +3.34 % for 2.1 times the control's CPU.

### 6.2 The shadow run of reuse, with a probe (100 C1 deals; the games are the tuned setting's own)

The tuned setting plays as always; before each search the player notes whether the previous search left a recorded
move for this decision; where it did and the new search picks another move, both moves are then tried on 32 new
worlds (the probe). All 100 games equal the stored tuned rows in score and every move, so recording changes
nothing. `frontier/results/shadowx8.txt`.

- A recorded move resting on at least 16 worlds is there at 38.4 % of the 2,705 decisions with a choice; those
  decisions take 35.4 % of the tuned setting's CPU. Where there is none, the worlds had split (58 %: a new turn,
  new cards) or the plan had run out (1 %).
- It equals the new search's pick in 74.4 %. Where it differs (266 probes) the new worlds put the recorded move at
  -0.08 % (se 0.26 by deals) against the pick: it wins 124, ties 21 and loses 121. Summed over a game, -0.21 %
  (se 0.69). In the search's own terms, playing every recorded move is neutral on average; the probes cannot show
  that the two are equal.
- By the proposer's rank of the recorded move (`frontier/shadow_table.py`; CPU is the tuned setting's own decision
  CPU on these deals from timing sample 1, one denominator for every row):

| the recorded move is | decisions | the tuned setting's CPU | the new search picks another | recorded minus new pick on new worlds (se by deals) | recorded wins / ties / loses |
|---|---|---|---|---|---|
| the proposer's first move | 676 | 20.1 % | 11 % | -0.37 % (0.48), 75 probes | 38 / 2 / 35 |
| the proposer's second move | 253 | 9.5 % | 32 % | -1.41 % (0.54), 82 probes | 34 / 1 / 47 |
| outside the searched moves | 109 | 5.7 % | always | +1.12 % (0.55), 109 probes | 52 / 18 / 39 |
| all | 1,038 | 35.4 % | 26 % | -0.08 % (0.26), 266 probes | 124 / 21 / 121 |

  These are mean advantages along the tuned setting's own games, on the 100 deals that then chose the selective
  rule, so they are exploratory. Read with that care: where the last search and the proposer agree, a new search
  rarely changes the move and the probes see no gain from it. Where they disagree about the two moves a new search
  would compare, the new search's pick does better on new worlds. Where the last search prefers a move the new
  search does not try, that move is ahead on average (and loses 39 probes in 109): the first evidence from the
  player for 4.3, at 4 % of all decisions.
- A possible reason why the recorded comparison is the weaker judge of the same two moves (not tested): at a node
  the search lets every world keep its own line for the move it voted for and searches again only for the other
  move. A world's own line is the best of everything its search saw, so it flatters the move it starts with; the
  more-voted move gets more of that flattery. A new search at the next decision searches both moves afresh in
  every world.
- By how the recorded move was settled (at 16 worlds or more): compared 72 % of recorded moves and 89 % of the CPU
  reuse would save, equal to the new pick in 67 %; unanimous 21 % (10 % of the CPU), equal in 93 %; identical
  lines 7 % (0.5 % of the CPU), equal in 97 %. Reuse saves CPU almost only where a comparison was made.
- The shadow games equal the tuned setting's timing rows of the same deals in score, every move, the path of every
  decision and the world-actions of every decision (2,705 of 2,705), and in kernel searches a game (100 of 100).

**What follows for the design.** Play the recorded move unless it is the proposer's second: that reuses decisions
worth 25.9 % of the tuned setting's CPU (plain reuse: 35.4 %) and moves the probes' sum from -0.2 % to +0.9 % a
game (se 0.7) in the search's own terms. This is the arm `reusesel-tuned` (PILOT.md addendum 2), read off these 100
deals and therefore in need of its own games. An earlier version of this table gave the CPU shares as 21.0, 11.8
and 10.0 %: those included the probes' own searches (PILOT.md addendum 3, item 8).

### 6.3 What the reconciling step spends and decides (the vote log, 40 C1 deals)

Every comparison the reconciling step made in 40 tuned games: 10,007 conflict nodes, 115,188 kernel searches.
`frontier/results/shadowv.txt`.

- Repairs are 46.5 % of all kernel searches: 15.5 % search the dissenting worlds again under the more-voted move,
  31.1 % try the less-voted move on the worlds that did not vote for it.
- 74 % of the nodes are evenly split: the more-voted move has 50 to 60 % of the votes (mostly two worlds that share
  their next hand and start differently). There the comparison goes to the less-voted move in 51 % of nodes, and
  where it does, by 11 % of the node's score on average.
- Following a clear majority without trying the other move would skip 5.0 % of all kernel searches at a share of
  0.9, 14.0 % at 0.75 and 19.2 % at 0.6. In those comparisons the less-voted move won 22 %, 28 % and 31 % of the
  time, and the sums given up are 0.09 %, 0.32 % and 0.57 % of the summed scores of all conflict nodes. These are counts along
  the tuned setting's own searches: a node decided otherwise changes the nodes below it, a skipped search is not an
  average search, and a node's score is not a game's, so they do not price the rule in score for CPU. Built
  (`recon_majority`, off by default) and not played; the levers above come first.
- A world's vote is a weak signal. Even with nine worlds in ten starting with one move, trying the other move wins
  one comparison in five. The kernel's line says what one search happened to find, not what is best; the next
  section measures that directly.
- Withdrawn: an earlier draft said that two candidates which are two orders of one plan are 0.9 % of decisions.
  That count compared moves as the engine names them, by position in the hand, and a position names another card
  once a card has left the hand. Section 6.5 counts by the cards' identity.

### 6.4 The kernel's luck (20 C1 deals, 136 ordinary decisions, each call repeated under four other search seeds)

`frontier/luck_audit.py`, `frontier/results/luck.txt`. The game's own seed reproduces each decision's sums in 136 of
136, so the repeated calls are the same computation with another seed.

| | sd, % of the decision's mean score |
|---|---|
| one move in one world, over search seeds (luck alone) | 8.0 |
| one move over worlds, at one seed (luck and the world) | 13.3 |
| the difference of the two candidates in one world, over seeds (luck alone) | 11.1 |
| the same difference over worlds, at one seed (everything) | 14.5 |

- **58 % of the variance of one world's difference between the two candidates is the kernel's own luck**
  [46, 68 by resampling the 20 deals] (47 to 73 % by pile size, 41 to 74 % by collection), not the hidden cards.
- The same holds for the comparison the decision actually makes, the mean difference over its 32 worlds, measured
  directly over the seeds: luck is 58 % [40, 70] of its variance, a standard deviation of 1.95 % of the mean score
  from luck alone against 2.56 % in all. The reconciling step does not tie the worlds' luck together: 32 times the
  luck variance of the mean is 0.99 [0.73, 1.22] of one world's.
- The two candidates' luck in the same world correlates at +0.07. The search seed is the same for both, but after
  different first moves the searches share nothing, so nothing cancels: the luck enters the difference twice.
- Another seed changes the decision's choice in 12 % of decisions (25 % of close calls, 3 % of clear ones).
- Limits: 136 decisions of 20 deals, ordinary path, two candidates. 62 searches under an offset seed failed and
  were repeated with the game's own seed (of about 35,000 first searches and as many repairs), which pulls the
  measured luck down a little.

What it means. Sampling more worlds is, for more than half of its effect, sampling more search seeds. Averaging
several seeds in one world can never beat new worlds (a new world renews both parts), so there is no rule to build
by repeating searches. The lever is a different one from "a stronger kernel": **make the two candidates' searches
in one world share their luck.** A projection, not a measurement: if their luck correlated at 0.5 the variance of
a comparison would fall by 29 %, which is what 1.4 times the worlds would give (about +1.2 % of score if the
emulated value of more worlds holds, section 5); at 0.8, 46 % (1.9 times the worlds). Ways to get there (the first
and third on the kernel side, the known-deck kernel study's ground, where nothing was changed here; the second is
tried in section 6.5):
- hand the first candidate's line to the second candidate's search as a hint, alternating which candidate goes
  first by world so that neither is favoured (that study's solver already takes a reference line);
- after both searches, try each one's line under the other's first move where it is legal, and keep the better
  (two cheap playouts a world);
- judge a new kernel by the variance of the difference between candidates, not only by its score: the study's
  policy-sharing chain gained +6 % of route score but showed no gain at matched states, and wired into the frozen
  FanBudget its whole-game screen stands at +0.70 % [-2.16, +3.66] after 1,279 deals (that study's stage 1, a
  commit of that study; stage 2 was running when this was written). This audit suggests why that can happen: the chain
  shares what was learned between the searches under one candidate, so the score rises, but the two candidates'
  luck stays independent and the comparisons stay as noisy as before.

### 6.5 Sharing lines between the two candidates, and what the reconciling step needs

Two probes on tuned games. Neither changes a game: each repeats a decision's own search call under four search
seeds (the game's own and three others) and then treats the same first searches in several ways.

**Sharing lines** (`frontier/transplant_audit.py`, `frontier/results/transplant.txt`; 293 ordinary decisions of 40
C1 deals; the game's seed reproduces the decision's sums in 293 of 293). After both candidates' first searches in a
world, the line found under each candidate is replayed under the other, once as it is and once with the other
candidate's first move in front (cards by identity, moves that are not legal skipped, a greedy finish), and the
better line is kept before reconciling.

- Two orders of one plan are common, counted by the cards' identity: 33.9 % of the 73,088 lines found under one
  candidate play the other candidate later in the same turn, 27.1 % as their very next move.
- A replayed line beats the world's own line in 9.1 % of world-actions, by 6.3 % of the score where it does and
  1.0 % over all. Of a replayed line's moves 62 % could be played.
- The two candidates' luck in one world, uncorrelated today (+0.04), correlates at +0.31 after the exchange and at
  +0.21 after reconciling.
- **The decision's comparison gets less noisy, by less than hoped.** The luck variance of the mean difference
  between the candidates falls to 0.767 [0.663, 0.877] of today's, all of its variance (luck and worlds) to 0.832
  [0.755, 0.911]: as sharp as 1.2 times the worlds, not the 1.4 times that a correlation of 0.5 would have given.
  Another seed changes the choice in 13.6 % of decisions against 14.4 %.
- **Whether the choices get better, the probe cannot say.** The two pipelines choose differently at the same seed
  in 8.6 % of decisions. Judged by the other seeds' sums under today's pipeline, the exchange loses 0.284 % of
  score a decision against today's 0.181 % (difference +0.102 [-0.004, +0.242]); judged by the other seeds' sums
  under the exchange, it loses 0.142 % against 0.205 % (difference -0.063 [-0.116, -0.020]). Each looks better by
  its own yardstick, so the exchange changes what is estimated (lines 1 % better, more so where a plan can be
  reordered) and not only its noise.
- Cost as written, in Python: replays are 0.16 CPU-seconds a decision against 0.45 for the first searches, about
  15 % of a call. A native replay would cost close to nothing (a replay is tens of transitions, a search 10,000).

Standing: a small lever. 1.2 times the worlds is worth about +0.6 % of score by the emulated value of worlds, and
15 % more CPU buys about that much from plain worlds already; so as written it sits on the frontier, not above
it, and it moves the frontier only with a native replay, and only if the changed estimate does no harm. An arm
exists (`tp-tuned`), unplayed: one arm of 4,185 deals cannot resolve +0.6 % (se 0.78 %). The larger version of the
idea stays on the kernel's side (a search that is handed the other candidate's line, section 6.4).

**What the reconciling step buys** (`frontier/recon_bench.py`, `frontier/recon_read.py`,
`frontier/results/recon.txt`; 117 ordinary two-candidate decisions of 15 C1 deals, four seeds each; stopped by hand
at 15 of the 40 deals planned, for compute; the first searches and the frozen step's reconciled sums equal the
line-sharing probe's in 117 of 117). The same first searches were reconciled nine ways. On the tuned setting the
step makes 58 repair searches a decision beside 64 first searches and takes 59.5 % of a call's CPU. "Lost" is the
score a decision gives up against the best candidate, judged by the other three seeds' sums; it is shown as the
variant's loss minus the frozen step's, under the frozen step's yardstick and under the variant's own.

| variant | call CPU x | same pick as the frozen step | loss minus the frozen step's, frozen yardstick | the same, its own yardstick |
|---|---|---|---|---|
| no reconciling (each world keeps its own line) | 0.41 | 0.86 | +0.048 % [-0.032, +0.161] | -0.110 % [-0.220, -0.008] |
| repairs at 5,000 transitions | 0.82 | 0.92 | +0.007 % [-0.046, +0.063] | -0.110 % [-0.206, -0.044] |
| repairs at 2,500 | 0.71 | 0.88 | +0.078 % [-0.032, +0.208] | -0.211 % [-0.469, -0.027] |
| repairs at 1,000 | 0.65 | 0.85 | +0.184 % [-0.013, +0.516] | -0.498 % [-0.936, -0.166] |
| replayed lines instead of repairs | 0.78 | 0.75 | +0.450 % [+0.147, +0.890] | -1.132 % [-1.821, -0.512] |
| replayed lines decide first, if one leads clearly | 0.98 | 0.89 | +0.238 % [+0.039, +0.565] | |
| the same at a wider margin | 1.00 | 0.90 | +0.218 % [+0.037, +0.533] | |
| follow a 75 % majority without the comparison | 0.90 | 0.97 | +0.038 % [-0.001, +0.115] | +0.037 % [-0.003, +0.113] |

Three readings. Each yardstick favours its own pipeline, so the bench cannot rank a pipeline that changes what is
estimated: the step exists to stop a world from playing with knowledge of its own draws, and a judge built from the
same kind of searches cannot price that. Cheaper repairs lose in proportion to what they cut, and lines replayed in
place of repairs lose most; only repairs at half the budget look neutral, for 18 % of a call's CPU, a saving no arm
of 4,185 deals can resolve. Dropping the step changes 14 % of picks and costs about 0.05 % of score a decision by
the frozen yardstick; at about 24 ordinary decisions a game that is about -1.2 %, uncertain in both size and sign,
for 0.41 times the call's CPU. That is close enough to the frontier's chord to need games (PILOT.md addendum 5: arms
N1 `norecon-tuned` and N2 `turnrecon-tuned`, the step kept only while every unfinished world still shows one
screen).

**Where a decision's CPU goes** (`frontier/profile_decide.py`, `out/frontier/profile.log`; ten tuned games, 312
CPU-seconds, timers around each stage): the native kernel 79.9 % of wall time (30,411 searches of 8.6 ms); the
reconciling step, its repair searches and their projections included, 55.5 %; the projection of worlds to public screens
11.1 % (41,959 projections of 0.87 ms); the proposal net 2.3 %; stepping and cloning sessions 2.0 %; the prior's
tables 0.5 %. The projection is the one engineering lever that changes no move: a projection ten times cheaper
gives back about 10 % of CPU at every setting, which moves the whole frontier left without touching a score.

**What the games said** (section 6.1). The bench's guess held for the tuned setting and in A's race, and not quite
in B's: dropping the step costs -0.41 % [-1.72, +0.94] on the tuned setting (N1), -1.19 % [-2.47, +0.15] in A's
race (N3 against A) and -1.68 % [-2.98, -0.43] in B's (N4 against B), all on the same 4,185 deals, while it removes
42 to 48 % of the kernel searches and every repair. The step is worth more in the races than in the tuned setting,
and in B's race its interval excludes zero; why was not tested. In every case it buys less score than its CPU buys
elsewhere: the races without it sit far above the chord, and N3 matches B and S1 at 0.70 and 0.77 of their CPU.

## 7. The designs, cheapest first

CPU is a multiple of the tuned setting's on the same deals. "Measured" is a same-machine timing sample (one thread
a game, arms interleaved by deal, 100 deals for the control, A and B and 60 for the later arms; 95 % interval by
resampling deals; samples 1 to 5 on the Mac, sample 6, N5's, on the workstation's P-cores). "Emulated" prices every world-action at its stored state's own cost and is a prediction.
"Predicted" score is the registered prediction, or for designs not played the emulated judged gain a decision turned
into game score by the two calibrations of section 3.

| design | CPU x tuned | against the tuned setting, predicted | in games (reads of section 6.1) |
|---|---|---|---|
| N4 `norecon-race3-8x3` (B without the reconciling step) | 0.33 [0.31, 0.36] measured | at least -1.0 % | **+1.85 % [+0.26, +3.53]**, final |
| N1 `norecon-tuned` (no reconciling step) | 0.45 [0.42, 0.48] measured | at least -1.5 % | -0.41 % [-1.72, +0.94], final |
| S2 `reuse-race3q-8x3` (B, reuse, two moves after the first look, half-deviation stop) | 0.46 [0.43, 0.48] measured | at least -1.5 % | **+2.16 % [+0.49, +3.96]**, final |
| N3 `norecon-race3-16x2` (A without the reconciling step) | 0.47 [0.45, 0.50] measured | at least +1.0 % | **+3.63 % [+1.92, +5.50]**, final |
| the control (frozen FanBudget) | 0.48 [0.46, 0.49] measured | | -2.4 % (the confirmation, reversed) |
| S1 `reuse-race3-8x3` (B with reuse) | 0.61 [0.57, 0.65] measured (projected before: 0.5 to 0.55) | at least -1.0 % | **+3.63 % [+1.96, +5.44]**, final |
| the tuned setting with reuse (`reuse-tuned`) | 0.63 [0.60, 0.67] measured | -0.5 to +1.5 % | +1.12 % [-0.61, +2.83], final |
| arm B (`race3-8x3`) | 0.67 [0.64, 0.70] measured | +2.3 to +3.5 % | **+3.59 % [+1.81, +5.58]**, final |
| the tuned setting with selective reuse (`reusesel-tuned`) | 0.72 [0.68, 0.76] measured | 0 to +1 % | +1.59 % [-0.11, +3.21], final (P-R3 fails on searches, 0.737 x against 0.73) |
| N2 `turnrecon-tuned` (reconciling while all unfinished worlds share one screen) | 0.73 [0.70, 0.77] measured | at least -0.5 % | -1.91 % [-3.66, -0.11], its read (rr < 418) |
| arm A with reuse (`reuse-race3-16x2`) | 0.81 [0.75, 0.86] measured | +2 to +3.6 % | **+4.13 % [+2.32, +6.03]**, final |
| N5 `norecon-race3-32x2` (A's race on 32 worlds, no reconciling step) | 0.85 [0.81, 0.89] measured | at least +4.0 % and 0 against A | **+4.71 % [+3.05, +6.49]**, final (P-N5 fails: -0.16 % against A) |
| four candidates, 8/16/24/32 (not played) | 1.00 emulated | emulated +0.27 judged: +3 to +5 % | |
| **the tuned setting** | 1 | 0 | 0 |
| arm A (`race3-16x2`) | 1.05 [1.01, 1.09] measured | +2.8 to +4.7 % | **+4.88 % [+3.25, +6.57]**, final |
| four candidates, 16/32 (not played) | 1.36 emulated | emulated +0.30: +3.5 to +6 % | |
| two candidates on 64 worlds (more of the same; not played) | 1.96 emulated | emulated +0.07: +1.3 to +1.7 % | |
| four candidates, 16/32/64 (not played) | 1.95 emulated | emulated +0.38: +4.5 to +7.5 % | |

"Final" reads are on all 4,185 deals, "interim" on the first 2,090 (C1 rr < 418), where the tuned setting itself is
+3.48 % over the control against +2.50 % on all of them.

Kernel searches against the tuned setting's, exact, in the timing samples: A 1.01, B 0.63, `reuse-tuned` 0.64,
`reusesel-tuned` 0.73, `reuse-race3-16x2` 0.75, N1 0.53, N2 0.76, S1 0.55, S2 0.42, N3 0.54, N4 0.36, N5 1.03.

Possibly on top of any row, at no CPU, but measured on none of the new ones: UINet 2.2 (+1.25 % measured on C1 with
the tuned setting alone; its overlap with a third candidate not measured), and whatever sharing of the kernel's luck can be had (sections 4.7 and 6.5).

Reading the table before the games (kept as written; a projection, which the games' column replaces): if the registered predictions hold even at their lower ends, the frontier
moves by more than the whole tuning study moved it, and at both ends: the tuned setting's score for about half its
CPU (B with reuse, which is a projection with no game registered or played), or about 3 % more score at the same
CPU (A), where doubling the worlds again is emulated to buy about 1.5 %.

**The worst step.** The tuning study's classes required a worst step under 8 s in its two-thread timing run and
tail panel (the tuned setting: 6.5 s, no step over 8 s in 2,363). That protocol was not repeated for the new arms,
so their class is open. What was observed here is the process CPU of single decisions at one thread a game, on a
machine that carried other jobs, in the timing samples:

| | decisions | mean, CPU-s | 99th percentile (linear interpolation) | slowest | over 8 CPU-s | over 10 CPU-s | most world-actions in a decision |
|---|---|---|---|---|---|---|---|
| the control | 2,681 | 0.46 | 2.5 | 5.1 | 0 | 0 | 96 |
| the tuned setting | 2,705 | 0.97 | 5.0 | 8.6 | 4 | 0 | 192 |
| arm A | 2,718 | 1.01 | 6.5 | 13.4 | 14 | 7 | 96 |
| arm B | 2,727 | 0.64 | 4.4 | 10.8 | 2 | 1 | 72 |
| the tuned setting (sample 2) | 1,606 | 1.01 | 5.3 | 10.1 | 4 | 1 | 192 |
| `reuse-tuned` | 1,592 | 0.64 | 4.7 | 10.0 | 3 | 0 | 192 |
| `reusesel-tuned` | 1,601 | 0.72 | 4.7 | 10.1 | 5 | 1 | 192 |
| `reuse-race3-16x2` | 1,599 | 0.81 | 6.0 | 15.2 | 12 | 7 | 96 |
| the tuned setting (sample 3) | 1,606 | 1.09 | 5.7 | 10.1 | 4 | 1 | 192 |
| N1 `norecon-tuned` | 1,602 | 0.49 | 2.1 | 2.5 | 0 | 0 | 192 |
| N2 `turnrecon-tuned` | 1,611 | 0.79 | 4.4 | 9.1 | 2 | 0 | 192 |
| the tuned setting (sample 4) | 1,606 | 1.06 | 5.7 | 10.5 | 4 | 2 | 192 |
| S1 `reuse-race3-8x3` | 1,602 | 0.65 | 4.6 | 13.0 | 3 | 2 | 72 |
| S2 `reuse-race3q-8x3` | 1,604 | 0.48 | 3.5 | 9.5 | 2 | 0 | 56 |
| the tuned setting (sample 5) | 1,606 | 1.08 | 5.6 | 10.7 | 4 | 3 | 192 |
| N3 `norecon-race3-16x2` | 1,589 | 0.52 | 2.2 | 3.6 | 0 | 0 | 96 |
| N4 `norecon-race3-8x3` | 1,598 | 0.36 | 1.6 | 2.9 | 0 | 0 | 72 |
| the tuned setting (sample 6, the workstation's P-cores) | 1,606 | 0.80 | 4.4 | 7.5 | 0 | 0 | 192 |
| N5 `norecon-race3-32x2` | 1,584 | 0.69 | 3.3 | 5.2 | 0 | 0 | 192 |

On this clock the tuned setting itself has steps over 8 s, which it did not have in the study's protocol, so these
figures are comparisons between arms, not class verdicts. The arms without the reconciling step stand apart: N1's
slowest of 1,602 decisions took 2.5 CPU-seconds, a quarter of the tuned setting's, and the races without it (N3, N4)
stay under 4 s although A's race with it reaches 13.4; N5, on twice A's worlds, stays under 5.2 s (sample 6, on another machine's faster cores, where the tuned setting's slowest was 7.5). With first searches alone a
decision's cost is fixed by its world-actions; it is the repairs, whose number depends on how the worlds disagree,
that make the slow decisions slow. The slowest steps are early ordinary decisions, where a
world-action costs about ten times what it costs late in a game: the tuned setting's slowest are 64 world-actions a
quarter of the way into a game, and its rich decisions (up to 192 world-actions) come later and peak at 4.1 s. A's
slowest are 96 world-actions (three candidates through both blocks) in a game's first tenth: 1.5 times the tuned
setting's largest early decision and 1.6 times its slowest step. So A as built would probably fall outside the
8-second class, with B near its edge, and reuse does not help (a turn's first decision is searched as before). The
remedy is a race that keeps at most two candidates after the first block (the leader and the best of the others by
posterior mean, among those the stop has not dropped). Emulated, the cap alone, at a one-deviation stop on both sides
(`frontier/run8.py`, `frontier/results/run8.txt`; the emulation puts A at 1.09 x and B at 0.71 x, a little above
their measured cost):

| race | CPU x tuned, emulated | judged gain a decision | most world-actions in a decision | largest state-mean CPU x the tuned setting's largest |
|---|---|---|---|---|
| A's blocks (16, 32), three candidates throughout | 1.09 | +0.239 [+0.128, +0.378] | 96 | 1.22 |
| the same, two candidates after the first block | 1.03 | +0.233 [+0.126, +0.370] | 80 | 1.06 |
| B's blocks (8, 16, 24), three candidates throughout | 0.71 | +0.180 [+0.067, +0.321] | 72 | 0.79 |
| the same, two candidates after the first block | 0.65 | +0.164 [+0.052, +0.304] | 56 | 0.68 |

So the cap costs a tenth of the race's emulated gain at B's end and almost none at A's, saves 6 % of CPU, and brings
the worst step back to about the tuned setting's own. Not played alone: S2 plays the cap together with a half-deviation
stop (and reuse, as S1 does), so S2 against S1, -1.42 % [-2.42, -0.42], prices the cap and the stop together. The cap
alone is the form to build if a race is kept.

## 8. What could make this wrong

- **The judge.** Emulated gains are scored by the same kernel on other worlds. On 12-02 that kind of gain kept a
  third of its size under the fair judge (0.65 card for card, 0.19 where a drink or the end of the turn was
  involved). The race's emulated gain is two thirds card for card. Only games settle it; that is what the pilot is
  for.
- **One collection.** idolroad (8 questions in the bank) carries more than half of every menu rule's pooled gain.
  The registered statistic weighs the five collections equally, which is why the predictions use the
  collection-equal figures; a site round weighs questions its own way.
- **Borrowed states.** The bank's states come from the headroom study's games, played by its oracle-guided arms. A
  rule that changes moves early meets other states later. The pilot's mechanism checks (how often the third move is picked, how many calls a
  decision takes) agree with the emulation on the player's own states.
- **The anchor.** 24.8 % of game score for one judged % a decision comes from one contrast with a wide interval
  (10 to 40), between two-candidate rules.
- **The reuse emulation is kind.** Its votes come from a full evaluation of every move in every world, the
  player's from one line a world. The shadow probe replaces it as evidence (section 6.2).
- **CPU.** Measured ratios are from same-machine timing samples of 60 to 100 deals (intervals of 3 to 7 % either
  way), one thread a game, on an M3 Max with other jobs beside them (samples 1 to 5) and on the workstation's
  P-cores (sample 6, N5's and its own tuned reference); the logical counters (kernel searches,
  world-actions) are exact and are given with them; emulated CPU is a prediction. The site's two-thread limit and
  the study's worst-step classes were not re-measured for the new arms (section 7).
- **Proposer.** Everything here uses UINet 2.1. The prior's constants were fitted with 2.1's probabilities.
- **What the pilot's sample is.** Five registered arms and seven more in stage 2 (addenda 4 to 7), all on the
  confirmation's C1 deals, and six of them again on C2 (addendum 8), each compared with the tuned setting's stored rows (played earlier, on other
  machines), so every contrast shares one reference arm's luck. One interim look an arm; nominal 95 % intervals,
  with no allowance for the number of arms or for the look. Among eighteen reads one interval in twenty missing its
  truth is expected; the arms whose intervals only just clear zero on C1 (S2's +0.49 and N4's +0.26) are the ones
  that allowance would remove. What was fixed before each result (PILOT.md, RUNS.md): A and B, R1 and R2 had
  their settings, bounds and predictions before their scored stages, with C1's anchor already known; addendum 3
  fixed how reads are made and that a cost bound is read at the point during play, after the timing and before any
  pilot score, and R1's cost pass depends on that reading (0.631, upper end 0.669, bound 0.65). Addendum 4 fixed S1
  and S2 before the read that chose between them (B's interim +2.91 % against R1's +1.06 % chose B's race with plain
  reuse). N1 and N2 were specified before any pilot score, after five cost-only smoke deals each. N3 and N4 were
  registered at 15:32, after the race and reuse interims and before their own games or N1's read; N5 at 16:22, after
  N1's 16:20 interim, and it was played because N3's interim against A (-1.43 %) met addendum 7's -1.5 % rule; N5's
  final C1 result also rests on addendum 8's rule to continue after its own interim. C2's six arms and N3's place as
  the one confirmatory arm were fixed after C1's reads chose them and before any of their C2 games. So every arm's
  bound came before its own score, but which arms were played was chosen from earlier scores; that is why the later
  arms are labelled exploratory and why item 1 of section 9 asks for new seeds. Addendum 8's budget rule asked for a
  logged tally at every read; tallies were logged at 19:46, 20:11, 21:44, 22:41, 23:08 and 23:28 (every one with its
  queues' end at or below 789.5), but not at N2's read, R3's interim, N3's and N4's final reads or the first four C2
  reads, which fall between them. C1 is not
  untouched. Its tuned-against-control gain set the anchor of the predicted sizes. CPU and the picks' ranks of the
  race arms were seen on its first 100 deals before the stage ran. The shadow runs, the vote log, the luck audit
  and the probe of 6.5 ran on its first 40 to 100 deals, with the tuned setting's own games. The first shadow
  figures were known when addendum 1 registered P-R0, and the selective rule was chosen from the shadow probe on
  those 100 deals, which is why its arm is also read without them. What C1 did not touch: the race's prior and
  every emulated figure come from the bank, whose deals are not C1's. The interim half is also the half where the
  stored tuned rows did better against the control (+3.48 % against +1.52 % on the second half), so an arm compared
  with them there starts behind. C2 was the first check on other questions (addendum 8): no arm was held or reversed there, the race's C1 gain did
  not appear, and the two arms without the reconciling step on their race's own worlds fell below the tuned setting. A repeat on unused seeds of
  both kinds of question, then (on the user's word) the hosted HIF core, would be the confirmation.
- **CPU on C2.** The CPU ratios beside the C2 scores are C1's timing samples; C2 games are longer (32 decisions
  against 28) and were not timed apart. The exact kernel searches on C2 track C1's within about 0.06 x for every arm
  read but N5 (0.91 x against 1.03 x), so its CPU on C2 is probably a little below its C1 ratio.

## 9. What to measure next, in order

1. **A confirmation on new seeds, on both kinds of question.** C1 has now carried the tuning study's confirmation,
   twelve pilot arms and the shadow runs; C2 carried six arms. S2 is the low-cost candidate to take forward: register
   the score loss it may have against the tuned setting (for example 1.5 points, its C1 bar) and a sample sized from
   C2's own spread by question and by deal so the interval can resolve it (C2's 774 deals give about 3.4 points
   either side). B and N5 are comparators (by points both are beaten on C2 by S2 at less CPU). To test the
   reconciling step, pair N3 with A, the one arm that differs from it only by the step. With the tuned setting as
   reference, on new seeds of C1's questions and of the HIF core's: per 1,000 deals the tuned setting costs about 10
   workstation-equivalent CPU-hours on C1's questions and 13 on the HIF core's (this study's h), each arm its CPU
   ratio times that, so S2, B, N5, N3, A and the reference cost about 105 for 1,000 deals of each kind, and more at
   the size the tolerance needs. That is past the 10.9 hours left under the 800 the user allowed: it needs the
   user's word on a new allowance. After that, and only on the user's word, the hosted HIF core.
2. **Where on C2 the step is worth its CPU.** The step's value in A's race was 1.19 % on C1 and 2.64 % on C2 (in
   B's, 1.68 % and 1.20 %), and N5, on twice the worlds without it, has a point within 0.3 of A's on both sets. A
   split of the stored C2 games by family and by the kind of decision (card, drink, end of turn) needs no new
   game; it is exploratory, and its only use is to say which questions a cheaper step must keep reconciling.
3. **The step limited to where it matters.** If item 2 names the decisions, the step kept only there (a
   generalisation of N2's rule, which reconciles only while all unfinished worlds share one screen and lost -1.91 %
   [-3.66, -0.11] on C1's first 2,090 deals) could keep N3's CPU with A's score on both sets.
   `turnrecon` is the code to start from; `policy.check_params` forbids the step's removal together with reuse,
   which S2 would need.
4. **Sharing the kernel's luck** (section 4.7): unchanged; the probe on more deals, then a native call that scores a
   given line in a given world.
5. **A cap on the race's largest decision** (section 7) for A and B, which keep the step; then the two-thread timing
   and tail panel the tuning study used, before any race arm is called a candidate for the site. Without the step
   the slowest decision is already under 4 CPU-seconds (N3, N4).
6. **Votes in the menu** (section 4.3), **timing handicaps from fair labels** (section 4.6) and **UINet 2.2 under the
   race** (section 4.8): as before, each now measured against both sets, not C1 alone.

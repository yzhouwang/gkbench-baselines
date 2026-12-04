You are reviewing, read-only, an exploratory follow-up to a hyperparameter-tuning study you reviewed twice (your
reviews and our answers are in reviews/). The files in this directory are a redacted copy: placeholders in angle
brackets stand for private names, paths and machines; treat them as opaque and do not ask about them.

Context. FanBudget is a screen-only player of a card game's exams: a neural net proposes moves, a native search
(the "kernel") scores the top two on sampled decks ("worlds"), and a reconciling step makes worlds that show the
same public screen play the same next move. The tuning study (REPORT.md) chose constants. FRONTIER.md (a draft)
asks what changes to the algorithm would move the score-for-CPU frontier beyond the tuned setting, and PILOT.md
registers a pilot in real games: a race over the proposer's first three moves under a prior fitted on stored
decisions (arms race3-16x2 and race3-8x3), turn-plan reuse (addendum 1: reuse-tuned, reuse-race3-16x2) and
selective reuse (addendum 2: reusesel-tuned), each with predictions written before its games, one interim read at
rr < 418 and a final read at rr < 837 on the confirmation deals C1, against the tuned setting's and the control's
stored rows. RUNS.md (section "Frontier pilot") is the log.

State of the work: THE ARMS' GAMES ARE STILL RUNNING AND NO SCORE OF ANY PILOT ARM HAS BEEN READ. This pass is the
check before the reads: the registration, the player's new code, the readers that will make the reads, and the
measurements made beside the arms. Lines marked PENDING in FRONTIER.md wait for the reads.

Please answer, citing file:line:
1. Registration (PILOT.md and its two addenda): is every verdict decidable from what is written (statistic, bounds,
   interim and final reads, cost bounds)? Is anything left to a choice after seeing scores? Does
   frontier/pilot_read2.py implement the registered statistic and verdict lines (compare fbtune/stats.py and the
   confirmation's use of it)? Note any mismatch between a prediction's text and the reader's test.
2. Leakage and multiplicity: the prior's constants were fitted on the decision bank (stored games of another study;
   frontier/mixfit.py, prior_fit.py); the selective rule was read off 100 C1 deals (rr < 20) that are also in that
   arm's sample; five arms and one interim look share one sample and one stored comparison arm. Is each disclosed
   where it matters, and is anything else from C1 able to reach an arm's design?
3. The player's code. (a) Reuse: does reuse="plan" (fbtune/policy.py, fbtune/plan.py) play a recorded move only
   when the screen, the pile and legality say this is the predicted decision? Can a recorded step be stale, belong
   to another branch, or survive a cutoff? Does PlanSearch.collect differ from the frozen reconciliation
   (frozen/…/perworld.py if present, else as quoted in plan.py's docstring) in anything but the record and the
   optional majority rule? (b) The race: is policy.race_look and its caller the rule frontier/sim.py::mrace
   emulates (frontier/test_race.py claims equality on random states)? (c) Selective reuse: is the "sel" test the
   rule addendum 2 states? (d) fbtune/transplant.py (off by default, no game played with it): can a replayed line
   be credited with a score the world does not reach from that state, or leave a line whose path does not end the
   game?
4. Costs: frontier/timing_read.py and the cost statements in FRONTIER.md sections 1, 4 and 7: are logical counts
   and CPU kept apart, and is the worst-step statement in section 7 supported by what was measured?
5. The measurements beside the arms: sections 6.2 (shadow probe), 6.3 (vote log), 6.4 (luck audit) against
   frontier/results/shadowx8.txt, shadowv.txt and luck.txt, and the scripts that made them. Does each number
   follow from its file, and is any conclusion stronger than its sample allows (for instance the selective rule
   from 109 and 82 probes, or "58 % of the variance is the kernel's luck" from 136 decisions of 20 deals)?
6. FRONTIER.md as a whole: any claim the files do not support, any number that differs from its source, any place
   where an emulated (search-judged) gain is presented as a gain in play.

Format: "### P0 — would make a read or verdict wrong", "### P1 — should fix before the reads or in the memo",
"### P2 — minor", each finding with the file and line and a concrete fix. Be specific and brief; do not restate
the memo.

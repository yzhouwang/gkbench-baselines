You are reviewing, read-only, an exploratory follow-up to a hyperparameter-tuning study you reviewed twice (your
reviews and our answers are in reviews/). The files in this directory are a redacted copy: placeholders in angle
brackets stand for private names, paths and machines; treat them as opaque and do not ask about them.

Context. FanBudget is a screen-only player of a card game's exams: a neural net proposes moves, a native search
(the "kernel") scores the top two on sampled decks ("worlds"), and a reconciling step makes worlds that show the
same public screen play the same next move. The tuning study (REPORT.md) chose constants. FRONTIER.md asks what
changes to the algorithm would move the score-for-CPU frontier beyond the tuned setting, and PILOT.md registers a
pilot in real games: a race over the proposer's first three moves under a prior fitted on stored decisions (arms
race3-16x2 and race3-8x3), turn-plan reuse (addendum 1: reuse-tuned, reuse-race3-16x2) and selective reuse
(addendum 2: reusesel-tuned), each with predictions written before its games, one interim read at rr < 418 and a
final read at rr < 837 on the confirmation deals C1, against the tuned setting's and the control's stored rows.
RUNS.md (section "Frontier pilot") is the log. frontier/ holds the decision bank's emulator (sim.py), its runs,
the readers and the shadow probes; fbtune/policy.py, plan.py, play.py and settings.py hold the player's new paths.

Please answer, citing file:line or the JSON key:
1. Registration: were the arms, the statistic (fbtune/stats.py, as in the confirmation) and the predictions fixed
   before each arm's games, and are the verdicts in FRONTIER.md section 6.1 what PILOT.md's rules give on the read
   files (out/frontier/pilot-read-*.json)? Name any verdict that leans on a choice made after seeing scores.
2. Leakage: the prior's constants were fitted on the decision bank (stored games of another study); the selective
   rule was read off 100 C1 deals (rr < 20) that are also in the arm's sample. Is each disclosed where its result is
   reported, and does anything else from C1 reach the arms' design?
3. The player's code: does reuse="plan" (policy.py, plan.py) play a recorded move only when the screen, the pile
   and the legality checks say it is the predicted decision? Can a recorded step be stale or belong to another
   branch? Does PlanSearch.collect differ from the frozen reconciliation in anything but the record? Is the race
   (policy.race_look and its caller) the rule the emulator plays (sim.mrace)?
4. Costs: are the CPU ratios in FRONTIER.md the timing samples' (frontier/timing_read.py), and are logical counts
   and CPU kept apart? Is the worst-step statement in section 7 supported?
5. The measurements made beside the arms (shadow probe, vote log, luck audit, transplant probe): does each number
   in sections 6.2 to 6.5 follow from its results file, and is any conclusion stronger than its sample allows?
6. FRONTIER.md as a whole: any claim the files do not support, any number that differs from its source, any place
   where an emulated (search-judged) gain is presented as a gain in play.

Format: "### P0 — wrong result or verdict", "### P1 — should fix in the memo", "### P2 — minor", each finding with
the file and line (or JSON key) and a concrete fix. Be specific and brief; do not restate the memo.

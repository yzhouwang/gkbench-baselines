You are reviewing, read-only, an exploratory follow-up to a hyperparameter-tuning study. You reviewed the study
twice and this follow-up once before its reads (reviews/frontier-review-pass1-astra.md, answered in
reviews/frontier-review-pass1-answers.md). The files in this directory are a redacted copy: placeholders in angle
brackets stand for private names, paths and machines; treat them as opaque and do not ask about them.

Context. FanBudget is a screen-only player of a card game's exams: a neural net proposes moves, a native search
(the "kernel") scores the top two on sampled decks ("worlds"), and a reconciling step makes worlds that show the
same public screen play the same next move. FRONTIER.md asks what changes to the algorithm move the
score-for-CPU frontier beyond the tuned setting; PILOT.md registers the pilot in real games on the confirmation deals
C1, read against the tuned setting's and the control's stored rows (one interim read at rr < 418, a final read at
rr < 837). Since your first pass the pilot has been read, and a second stage was registered in addenda 4 to 7:
reuse stacked on arm B's race (S1 reuse-race3-8x3, S2 reuse-race3q-8x3; addendum 4 picks plain or selective reuse
from the reuse arms' interim), the reconciling step dropped or limited to the turn (N1 norecon-tuned, N2
turnrecon-tuned; fbtune/norecon.py), the races without it (N3 norecon-race3-16x2, N4 norecon-race3-8x3), and a
conditional arm N5 norecon-race3-32x2 whose play addendum 7's rule decides at N3's interim read. RUNS.md (section
"Frontier pilot") is the log, including what was not played for the CPU budget. frontier/pilot_read2.py is the
reader; out/frontier/read-*.txt and pilot-read-*.json are its outputs; frontier/results/reads.log lists every read.
Addendum 8 then took the frontier's designs to C2, the confirmation's held-out HIF core families (the tuned
setting's and the control's stored C2 rows, the arms' new games), in steps under a CPU budget, with
frontier/c2_read.py as its reader (out/frontier/c2-read-*.json and c2read-*.txt); you reviewed it before its games
(reviews/addendum8-review-astra.md, answered in reviews/addendum8-review-answers.md). All four of its steps were
played; the budget tallies are out/lanes/now-*/tally.txt (frontier/cpu_tally.py). The chart is
frontier/results/frontier.html (frontier/frontier_chart.py; C1 above, C2 below). The timing samples' rows are given as
text extracts, out/frontier/timing-extract/timing*.jsonl (the fields setting, unit, rr, cpu, cache_hits,
native_searches, world_actions, dcpu, dwa and dkind of out/pilot/timing*.jsonl.gz, unchanged).

Please answer, citing file:line or the JSON key:
1. Registration: for each arm, were the setting, the read bounds and the prediction fixed before its games, and
   before any score that could have chosen it was read (compare each addendum's time with reads.log and RUNS.md)?
   Are the verdicts in FRONTIER.md section 6.1 and the table of section 7 what PILOT.md's rules give on the read
   files? Were the rules of addenda 4, 7 and 8 (its steps, conditions and CPU budget) applied as written? Name any verdict that leans on a choice made
   after seeing scores, and any arm or read that was dropped without the log saying why.
2. The new code: does recon="none" score each candidate by each world's own first search and nothing else, and
   recon="turn" reconcile only while every world of the call shows one screen (fbtune/norecon.py and its caller in
   policy.py)? Does either change the cache's key or namespace, or the frozen path when recon is the default? Is
   race_keep / race_z in the stack arms the rule section 7's emulation (frontier/run8.py) describes?
3. Costs: are the CPU ratios in FRONTIER.md the timing samples' (frontier/timing_read.py, out/pilot/timing*.jsonl.gz
   as summarised in RUNS.md), and are logical counts and CPU kept apart? Is the worst-step table in section 7
   reproduced by the timing rows' dcpu and dwa fields?
4. FRONTIER.md as a whole, now that the reads exist: the Summary, section 1 and section 9 against section 6.1; any
   claim the files do not support, any number that differs from its source, any interim figure presented as final,
   any place where an emulated (search-judged) gain is presented as a gain in play, and any comparison between arms
   read on different deal sets (interim against final) made without saying so. Section 4.4 cites two papers from
   memory as context; say if the description of them is wrong.
5. The frontier itself: given the C1 reads and the C2 reads, which designs are on the measured frontier, what
   C2 adds or takes away, and is the memo's recommendation (section 9) the one the evidence supports? In
   particular: is "the frontier move that survives both sets is on the CPU axis" (Summary) what the C1 and C2 reads
   support, given that every C2 verdict is inconclusive?

Format: "### P0 — wrong result or verdict", "### P1 — should fix in the memo", "### P2 — minor", each finding with
the file and line (or JSON key) and a concrete fix. Be specific and brief; do not restate the memo.

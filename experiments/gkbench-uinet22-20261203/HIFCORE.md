# A small local round on GKBench's HIF core (2026-12-03, fixed before any game)

The user, after the report: "test out how does it score on its own and how much better to use for fan budget. using
gkbench", then "try it locally here, don't submit first", then "do a small benchmark round split the labor between
this laptop and workstation". Nothing is created or submitted on gakumas.wiki.

- **Questions:** the board's 120 HIF core questions (`gkbench-six-20261201/hosted/hif-core.json`, sha256 97acb9b2…),
  the site's ranking scope. Their 89 families were excluded from every label, validation and evaluation split, so
  2.2 never trained or was chosen on them.
- **Deals:** practice deals, never the site's hidden ones. Key "uinet22:hifcore:<question>:<k>", seed from its
  sha256 (`pipeline/make_hifcore_units.py`, `units/hifcore.json`, 8 a question). This round plays k = 0–3: 480 deals
  (`--rr-max 480`). k = 4–7 extend it to the site's 960-slot shape with the same rule.
- **Arms on every deal** (`pipeline/play_eval.py`, as E2): frozen FanBudget with 2.1 and with 2.2, and each network
  alone (greedy). One thread, no deadline, bank reset per game; arm order counterbalanced by key hash.
- **Machines:** the workstation forward (24 threads, nice 10, watchdog and throttle), the Mac in reverse (14 workers),
  claims shared by `env/peer_sync.sh`; merged by `pipeline/merge_e2.py` (workstation row kept for a deal both play).
- **Analysis** (`eval/hifcore_stats.py`, tested on synthetic data with planted effects):
  - 2.2 alone vs 2.1 alone;
  - FanBudget(2.2) vs FanBudget(2.1);
  - FanBudget(2.2) vs 2.2 alone, and FanBudget(2.1) vs 2.1 alone (what the search adds).
  - Each comparison is family-equal (as E2) and deal-equal (the site's weighting), with 95 % bootstrap intervals.
  - Projection to the site's share of the upper bound: 0.438 (UINet 2.1 alone) and 0.516 (FanBudget(2.1)) times
    the deal-equal ratio. A projection only: practice deals, not the hidden ones.
- **No bars:** descriptive. 480 deals on one collection are less than half of E2's HIF share, so a FanBudget
  difference of about 1 % will not be separated from zero; the greedy and search-over-greedy differences should be.

## Result (14:36–14:50, read once by `eval/hifcore_stats.py`; `results/hifcore-stats.json`)

- **Run:** 480 deals (120 questions × 4 practice deals, 89 families), 0 refused. The workstation played 318 deals
  and the Mac 191. The 29 deals played on both machines agree in every score and move. FanBudget's CPU ratio
  (2.2 / 2.1) was 1.004.

| comparison | deal-equal (site weighting) [95 %] | family-equal [95 %] | wins / ties / losses |
|---|---|---|---|
| 2.2 alone vs 2.1 alone | −0.74 % [−4.70, +3.45] | −1.69 % [−7.78, +4.20] | 220 / 37 / 223 |
| FanBudget(2.2) vs FanBudget(2.1) | +0.71 % [−2.20, +3.65] | +0.71 % [−3.60, +4.85] | 180 / 127 / 173 |
| FanBudget(2.2) vs 2.2 alone | +15.40 % [+10.85, +20.41] | +14.80 % [+6.96, +23.92] | 305 / 1 / 174 |
| FanBudget(2.1) vs 2.1 alone | +13.75 % [+9.41, +18.48] | +12.06 % [+5.72, +19.57] | 292 / 3 / 185 |

**Projected site share** (the 12-02 shares × the deal-equal ratio; practice deals, a projection only):

| | 2.1 on the site | 2.2, projected |
|---|---|---|
| network alone | 0.438 | 0.435 [0.417, 0.453] |
| FanBudget | 0.516 | 0.520 [0.505, 0.535] |

- **Mean raw scores:** greedy 2.1 602,635 and 2.2 602,169; FanBudget(2.1) 704,937 and FanBudget(2.2) 735,172. The
  arithmetic means are pulled by a few large scores; the geometric comparisons above are the ones to read.
- **On the HIF core, 2.2 is no measurable upgrade, alone or inside FanBudget.** Both intervals include zero and
  about ±3–4 %.
- **Inside FanBudget**, the point (+0.7 %) is in line with E2's HIF evaluation families (+1.0 % [−2.0, +4.0]).
- **On its own**, 2.2 shows none of its E3 gain (+6.1 % overall, +4.7 % [+0.9, +8.6] on HIF evaluation families).
  This round's interval reaches +3.5 %, so a small gain is not excluded, but the large one does not carry over to
  the HIF core questions.
- **FanBudget's search** adds 14–15 % over each network alone, as on the site (0.516 against 0.438, +18 %).

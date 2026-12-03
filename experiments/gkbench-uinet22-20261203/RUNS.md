# Runs log (operations; no scores)

Times are HKT, 2026-12-03.

## Labels (`pipeline/gen_r.py`, PLAN.md §2–3, §8)

Both machines share one unit list: val, eval-R, then train (3,533 units). The workstation (`ws`) runs it forward on 24
threads (CPUs 0,2,…,14,16–31, nice 10). The Mac runs it in reverse with 8 workers (the user, in this session:
run on the Mac and the workstation at once). Rows are merged by key afterwards.

| Time | Machine | Event |
|---|---|---|
| 03:36 | Mac | Started (8 workers, reverse, expiring claims; an earlier 10-unit start is kept apart in `out/labels-mac-v1-unmerged`, not merged). |
| 03:42 | ws | Started (24 workers). |
| 04:43 | Mac | **Hung.** A worker raised the native kernel's refusal; its exception class is in the engine's package, which the main process does not import, so unpickling the result killed the pool's result thread. The run kept its 167 rows and stopped making progress. Not seen until 05:01 (the error watch had lapsed between 04:43 and 04:45). |
| 04:45 | ws | Memory watchdog (`env/supervise.sh`, floor 12,000 MiB) put on the running job: 24 workers held 35 GiB, 20 GiB left, falling. |
| 05:01 | ws | Watchdog restart 1 (11.8 GiB left). Resumed from its 512 rows. |
| 05:03 | Mac | The eight in-flight units replayed one per process: train `AS-CSV8PC9J:17` fails about 60 s in, every time. In one of its label worlds the continuation plays a card whose enchant fires on a switch to the full-power stance; the kernel does not support that effect (`lesson_add` 30). |
| 05:07 | both | Restarted under commit 6b53708 (`--amend-code`; old code hashes and 525 / 167 rows recorded in each manifest's `code_history`): a unit that raises is logged (`UNIT ERROR`, `OUT.failed`) and skipped; workers recycled every 8 units. The test unit `ZAC8DF5R:49` gives the same row as before, bit for bit. |
| 05:08 | Mac | `AS-CSV8PC9J:17` logged as failed, run continued. |
| 05:33 | ws | Watchdog restart (11.0 GiB left). This second watchdog's count restarted at 1, so it moved the live log over `labels.log.1`, the 03:42–05:01 progress log, which is lost (progress lines only; rows unaffected). Rotated logs now carry a time stamp (5cbf037). |
| 05:38 | ws | Watchdog floor lowered to 5,000 MiB. Samples after a restart: a fresh worker holds 0.95 GiB and reaches 1.5–2.5 GiB within minutes, so 24 workers settle near 12 GiB available, the old floor. That floor would have restarted the run every few minutes and starved long units. `oom_score_adj` 800 on every process of the run and on the watchdog, so an out-of-memory kill would take one of ours, not the TTS. |
| 05:40 | ws | A Mac test of one unit, plain and with `gc.collect()` after every decision: 1.2 GiB peak both ways, 193 garbage objects, the same row. Not uncollected cycles. Workstation workers doing the same work reach ~4 GiB. |
| 05:44 | ws | `GLIBC_TUNABLES=glibc.malloc.mmap_threshold=262144` in `env/ws.sh` (487a856), for the next start. |
| 05:46 | ws | Restarting by hand to apply it: a `ps \| grep` for the watchdog also matched the ssh shell's own command line, and `kill` took that shell with the watchdog, so the run ran unsupervised for two minutes (6 GiB available). |
| 05:48 | ws | Run and watchdog restarted from a script on stdin (`bash -s`). 709 rows. The fixed threshold slowed the growth (24 workers: ~2.5 → ~1.5 GiB a minute after a start) but did not stop it. The largest worker after 8 min: 1.6 GiB brk heap, 1.25 GiB in a few large live blocks. |
| 05:56 | ws | Second refused unit, `AS-FQ4W53WN:14` (idolroad, another family), same effect; logged and skipped. |
| 05:57 | both | Three units the workstation labelled under the fixed threshold, replayed on the Mac: the same final score, decision count and q hash for all three. |
| 05:58 | ws | The system's `tcmalloc_minimal` preloaded in `env/ws.sh` (5b3e633), from the watchdog's next restart. |
| 06:00 | Mac | Restarted with 11 workers (was 8): load 12 on 14 cores, 62 % of memory free. 286 rows. |
| 06:10 | ws | Watchdog restart (4.0 GiB available, the check is every 30 s), now with tcmalloc: about 4 GiB a minute for 24 workers after the start, worse than glibc with the fixed threshold. Dropped again (2b059e4). |
| 06:14 | ws | Restarted by hand under bba8ef4 (`--amend-code`; 802 rows under the old code): glibc's `malloc_trim(0)` after each labelled decision and each unit, a no-op off Linux. A watchdog left from 05:48 was still running (its arguments show the script by absolute path, so the 06:14 lookup missed it), watching the stopped run; it would have started a second run at its next memory trigger. Stopped by pid at 06:15. One watchdog and one run since. |
| 06:19 | ws | With the heap trim memory still fell ~4 GiB a minute after the start, like the 05:33 and 06:10 starts (05:48 was the gentle one): the allocator is not what drives it. The units in flight are interleaved across collections, but the same early units kept returning. |
| 06:20 | ws | Restarted by hand with 16 workers (was 24); 805 rows. Memory still fell ~3.5 GiB a minute: each worker grows ~0.2 GiB a minute while it plays one of the long backlog units, and none of them finished in 4.5 min. |
| 06:25 | ws | **Livelock found.** The 20 units in flight had been started 4–6 times each. A restart replays the units in flight, which are length-biased (long, memory-heavy), all at once; the next restart kills them again. Swap (2 GiB) full. |
| 06:27 | ws | `env/throttle.sh` (5166300): every 20 s, below 14,000 MiB available it pauses (SIGSTOP) the running worker with the least memory, keeping at least 4 running; above 20,000 MiB it resumes (SIGCONT) the paused worker with the most. Nothing is killed. The watchdog's kill floor is now 3,000 MiB, a last resort. |
| 06:32 | ws | The throttle paused 7 of 16 workers and memory still fell (9.7 GiB available, 17 units done since 06:20): a worker that finishes a unit keeps its memory; only its exit frees it. |
| 06:33 | ws | Restarted by hand under 6812fe5 with `--recycle 1` (a worker is replaced after each unit) and the first pass skipping units the peer has done; 826 rows. The throttle and the 3,000 MiB watchdog stay. |
| 06:33–06:53 | ws | With `--recycle 1`: available memory fell to 26 GiB, then rose to 35–40 GiB as the backlog units finished and their workers exited; no pause; 53 units in 20 min (the backlog of long units). |
| 06:54 | ws | Back to 24 workers (`--recycle 1`, throttle, watchdog at 3,000 MiB); 885 rows. |

Dropped units (the engine refuses a step; no label exists for them under these rules):

| Unit | Split | Where it fails |
|---|---|---|
| `uinet22:train:AS-CSV8PC9J:17` | train (idolroad) | a label world, continuation's play: unsupported enchant on the full-power stance switch |
| `uinet22:train:AS-FQ4W53WN:14` | train (idolroad) | the same effect |
| `uinet22:train:AS-283S67SS:10` | train | Mac, 07:54: a different unsupported step (kernel line 187), not reported by the error watch at the time |
| `uinet22:train:AS-CSV8PC9J:3` | train (idolroad) | workstation, 08:45: the full-power stance enchant again |
| `uinet22:train:AS-CSV8PC9J:10` | train (idolroad) | Mac, 11:44: the same enchant |
| `uinet22:train:AS-DKZPWSS9:5` | train (idolroad) | workstation, 10:40: the same enchant |
| `uinet22:train:AS-DKZPWSS9:14` | train (idolroad) | workstation, 11:27: the same enchant |

## Dry runs of the steps after the labels (07:10–07:25, on a copy of the rows so far)

- Split (no unit check) of the two files so far: val 293 units (all), eval-R 310 (all), train 867; one refused unit.
- `to_zst` on 40 train units, then one fine-tuning epoch of member 0 at Z = 1 on MPS: 413 decisions in 7 s.
- `train/choose.py` with 2.1's own members standing in for all 24 candidate files: every candidate ties 2.1, and the
  rule answers "stop" as it should. This printed 2.1's validation recall2 (0.7663), a validation number the choice
  step computes anyway; no evaluation number was read. 11 min on the loaded Mac.
- `train/build.py` with the smoke member 0 and 2.1's members 1–2, T = 1.25, 60 screens: export check passed
  (worst |Δp| 0.00097, argmax, top two and neff band 60/60).
- `play_eval.py` on one E2 unit with that ONNX: the row has every field; its scores were not read.
- `env/after_labels.sh` (07:27) chains the rest: wait for both DONE lines, fetch, split with the unit check, the
  training files (all and half), parity on every validation screen, A1 and A2 on the workstation (12 threads each,
  watchdog and throttle), then the six training runs on the Mac.

## All jobs to the workstation (08:45–09:07)

- The user, 08:45: leaving soon, move all jobs to the workstation.
- 08:45: the Mac's label run stopped (TaskStop) with 778 rows; its peer-sync loop and the Mac chain
  (`env/after_labels.sh`, still waiting) stopped too. The workstation's peer file was replaced by the Mac's 778 done keys
  with no claims, so the Mac's unfinished units go to the workstation's sweep at once, not after the 45-minute expiry.
  The Mac's rows, refused-unit file and manifest were copied to the workstation's `out/labels-mac/` (sha256
  636040f1…, the same on both).
- Asked whether to install onnx on the workstation (none of its venvs has it), the user chose no install, stop before export. So the workstation runs the labels, the split, parity, A1/A2, the six training runs and the choice;
  the ONNX export, E1–E4 and the half-data recall wait for the Mac.
- Training environment (`env/ws_train.sh`): an existing venv's torch 2.14.1+cu130 (read-only), zstandard from the
  group venv through a symlink directory, the group tree's uinet package (same sha256 per file as the Mac's). On the
  GPU beside the TTS: `train/cuda_cap.py` caps this process's CUDA memory at 2.5 GiB (a smoke epoch peaked the card
  at 31.2 of 32.6 GB with the TTS resident; the TTS was not stopped). The 40-unit smoke epoch gives the same losses as
  on the Mac's MPS (train_pol 1.0697, gate share 0.2567). Parity on 213 screens through this environment: worst |Δp|
  5.4e-7, argmax 213/213. `train/train_all.sh` takes the device, trainer and models by environment variable; the Mac
  defaults are unchanged.
- 09:05: `env/after_labels_ws.sh` started on the workstation (pid 1288271): wait for DONE, split, training files,
  parity (the chain stops on a failure), A1 (12 threads) and A2 (11) under watchdog and throttle, the six runs on CPU 20
  and the GPU, `train/choose.py`, and, unless the choice is "stop", the chosen Z retrained on half the training units.

## The Mac back (09:53)

- The user, 09:53: back, the Mac online again Tailscale was stopped on the Mac, so the workstation
  is reached on the LAN (<workstation LAN address>, same host key). The workstation chain was still waiting for the label run
  (2,605 of 3,533 units done: workstation 1,827, Mac 778; four refused).
- `env/peer_sync.sh` now also copies the Mac's rows and refused units to the workstation's `out/labels-mac/` each cycle,
  after reading the Mac's keys and before sending them: every unit the workstation counts as the Mac's has its row
  there, so the waiting chain can split as soon as the workstation's run ends. Not sent if the copy fails.
- 09:56: the Mac's run restarted (11 workers, reverse) under the current code (`--amend-code`; 778 rows under the old).
- The user, ~09:58, asked whether to use Colab CPU runtimes and to drop the VRAM cap (as fast as possible):
  answered no Colab (the group's engine stays on the two machines) and to free the GPU for training.
- 10:02: the waiting chain (`env/after_labels_ws.sh`, pid 1288271, still in its wait loop, nothing done) stopped; its
  replacement `env/after_labels_ws2.sh` (pid 1296887) started. Differences: the split is retried for up to 15 min;
  parity on 12 threads; A1 and A2 at 6 workers each; the TTS is stopped with `<its stop command>` right before
  training (only after parity passes); the six full-data runs train at once on the GPU (`train/train_par.sh`, no
  memory cap, same arguments and seeds); then the choice runs while the six half-data runs train (both Z, every
  epoch kept); the log then says the GPU is free and the user restarts the TTS
  (`<its start command>`).
- 11:18, the user: use the efficiency cores on both machines too. The workstation (i9-14900KF:
  8 performance cores = CPUs 0–15 with their hyperthreads, 16 efficiency cores = CPUs 16–31) already runs on all 16
  efficiency cores and one thread of each performance core; the eight idle threads are the performance cores'
  second hyperthreads (odd CPUs 1–15), kept free by the 24-thread cap. The Mac (M3 Max, 10 + 4 cores) runs 11 label
  workers; its run is not restarted for 14 (about 40 minutes of labels left: the in-flight units a restart would lose
  cost about what three more workers would add). Its E2 run will use 14 workers.
- 11:45: a refused unit now counts as done in the claims each machine sends the other (`pipeline/done_keys.py` reads
  OUT.failed too). Before, the Mac's refused `AS-CSV8PC9J:10` would have held the workstation's closing sweep for up to
  45 minutes until the claim expired, only to be refused there as well. The split still lists every refused unit from
  both failed files.

## Labels done (12:16)

- The workstation's run ended at 12:16 (its last unit, `AS-2AXJNW8X:0`, ran 11:54–12:16); the Mac's at 12:01.
- Split (`out/labels-final/labels-split.json` on the workstation): val 293 units / 3,710 decisions, eval-R 310 / 3,993,
  train 2,923 / 39,236; 2 units played on both machines (the workstation's row kept); 7 train units refused, all
  idolroad, from 3 families (AS-66R4NQP2, AS-8HDJD8WS, AS-25XDKMS6). Half file: 1,486 units / 19,572 decisions.
- sha256: labels-train 9c039785…, labels-val 66d12f6c…, labels-eval c0f73f52…, train.jsonl.zst 346c1efd…,
  train-half.jsonl.zst 0861eb61….
- Parity on every validation screen: 3,710 screens, worst |Δp| 9.5e-7, argmax 3,710/3,710.
- CPU of the rows kept: 234.4 thread-hours (18.0 CPU-s a labelled decision; the plan estimated 132 thread-hours at
  10.9 s). Work lost to restarts and the Mac's stop is not counted. Under the 500 thread-hour stop rule.
- 12:16:58 A1 and A2 started (6 workers each). 12:17:04 TTS stopped (`<its stop command>`: "stopped matching owned
  session"); GPU 27,787 → 316 MiB. The six full-data runs started at once.

## Training, choice, export (12:17–12:27)

- 12:17:04–12:20:32: the six full-data runs (Z ∈ {1, 2} × members G3a, G3b, G2; 4 epochs each, every epoch kept) trained
  at once on the 5090 (`train/train_par.sh`, CPUs 20–25, one thread each; same arguments and seeds as the plan; 47–54 s
  an epoch). Gate share: 0.254 at Z = 1, 0.128 at Z = 2. Checkpoints: `~/ghl/uinet22-models/v22-ckpt` on the workstation.
- 12:20:32–12:22:25: the six half-data runs (learning-curve check, §9; diagnostic only) trained beside the choice.
- 12:26:25: the choice (`train/choose.py`, validation recall2 of each candidate ensemble; 2.1 = 0.7663):

  | candidate | e1 | e2 | e3 | e4 |
  |---|---|---|---|---|
  | Z = 1 | **0.7860** | 0.7847 | 0.7832 | 0.7819 |
  | Z = 2 | 0.7824 | 0.7795 | 0.7824 | 0.7832 |

  Chosen: **z1-e1** (+1.97 points over 2.1; every collection above 2.1). T = 0.6857: the fine-tuned ensemble is flatter
  than 2.1 (mean entropy 1.024 vs 0.876), so T < 1 sharpens it back to 2.1's entropy; share of screens with neff (exp of the entropy) below 1.25:
  2.1 0.085, chosen at T = 1 0.049, at T 0.097. Record: `results/choose.json`.
- 12:26:25: "DONE after_labels_ws2"; the GPU is free (316 MiB). The TTS stays stopped until the user restarts it.
- 12:27: export on the Mac (`train/build.py`: three members to ONNX, float16 ensemble × 1/T): 500 validation screens,
  worst |Δp| 2.6e-4, argmax 500/500, top-2 0.996, band 1.0: passed. `uinet22.onnx` sha256 935c7bae…
  (`results/build.json`). Member checkpoints' sha256: 5eb8b044…, b7974538…, b5519255….
  `env/e2_start.sh` read build.py's stdout as its record (empty: the stdout carries other lines); it now copies
  build.py's own `uinet22.build.json` and checks `passed` and the sha. The steps after the export were run by hand
  with the same commands.

## E2/E3 (from 12:27)

- Workstation: `play_eval.py units/e2.json` under the watchdog (pgid 1325964, 3,000 MiB) and the throttle, 24 workers
  on CPUs 0,2,…,14,16–31, `--recycle 4`, forward. The audit A1 (6 workers) still runs on CPUs 0–10 even: those six
  CPUs carry two processes until A1 ends. A2 ended 12:26 (0 refused).
- Mac: 14 workers (10 performance + 4 efficiency cores), `--recycle 25`, `--reverse`, claims shared by
  `env/peer_sync.sh` (first keys sent 12:29:14, once the Mac had rows to copy).
- N = 1,024 deals a collection (5,120 deals, each played with 2.2 and with 2.1 inside FanBudget, and greedy). Progress
  lines carry no scores; the scores are read once, by `eval/stats.py` and `eval/verdict.py`, after both runs end.
- 12:30: E1 (`pipeline/recall.py` on the eval-R labels, 2.1 = the release ONNX 5895807a…, 2.2 = 935c7bae…, one
  thread on the Mac). The first start wrote to a relative path after the engine had changed the working directory and
  failed at the write, before printing anything; rerun at 12:32 with absolute paths.
- 12:31: `env/after_a1_ws.sh` started on the workstation (pid 1327453): once A1 ends, the audit summary (one thread)
  and the half-data learning-curve check (`train/choose.py` on `v22-half-ckpt`, 6 threads on the CPUs A1 frees).
- E2 merge: `pipeline/merge_e2.py` (9a30929) joins the two runs by key, the workstation's row kept for a deal both
  played; the runs' manifests must match (checked at 12:31: identical) and every deal must be present or refused. It
  prints counts only.
- 12:38: E1 done (eval-R labels sha c0f73f52…, 3,993 decisions, none skipped): `results/e1.json`.
- 12:58: A1 done (96 decisions, 0 refused); A2 had ended 12:26 (256 switches, 0 refused). Audit summary:
  `results/audit-summary.json`. Its first version averaged the gate's z, which the trainer floors at SE 1e-9, so 23
  zero-SE switches (corrected from 22, 14:40) (all 16 differences equal) made the mean ~1e12; the summary now gives the median z and the share
  of zero-SE switches instead (rerun 13:00, same rows).
- 14:11–14:13: E2 done on both machines. Mac: 1,919 deals written, 0 refused (DONE 14:11:32). Workstation: 3,219
  written, 1,901 skipped as the Mac's, 0 refused (DONE 14:13). 18 deals were played on both (merge keeps the
  workstation's row). Progress lines only so far; no score read.
- 14:14: the half-data learning-curve check done (`results/choose-half.json`); `DONE after_a1_ws`.

## E2 read, E4 (14:13–14:14)

- `env/after_e2.sh` (Mac): merge at 14:13 (`results/e2-merge.json`): 5,120 deals, 5,120 rows, 1,024 a collection,
  18 duplicates (workstation's row kept), 0 refused; the two manifests identical.
- E4 at ~14:14 on the Mac, after both E2 runs had ended (Mac 14:11:32, workstation 14:13) and nothing of this job ran:
  `results/e4-latency.json`. The chain's log (`out/e2-final/after.log`) came out empty (0 bytes; the outputs are
  all present, with their times), so the load average it was to record before and after E4 is not available.
- `eval/stats.py` and `eval/verdict.py` at 14:14: `results/e2-stats.json`, `results/verdict.json`. Read once.
- FanBudget's allocations by arm summed from the merged rows: `results/e2-allocations.json`.
- 14:15: watch loops left on the workstation by expired monitors (remote `tail -F` and memory loops, one from the
  power pilot) stopped. Nothing of this job runs on the workstation; the GPU holds 316 MiB (TTS still stopped).

## Results review (14:17–)

- 14:17: the Astra review of the results (`codex exec -m gpt-6.2-astra`, high, read-only, on the redacted bundle
  `reviews/make_bundle.py`: REPORT, PLAN, RUNS, results, the eval and pipeline code and the per-deal E2 file; CLAIMS.md
  left out because it names a group document the redactor does not cover) did not run: the Codex quota is out until
  Dec 9, 13:10. Asked, the user chose Fable 5.2 high now; started on the same bundle and the same five questions.
- Self-check meanwhile: the E2 and E3 points, every collection's point and the CPU ratio recomputed from the per-deal
  file by a separate script (not `eval/stats.py`): identical (E2 +1.487 %, E3 +6.088 %, S3 1.0016).
- 14:25–14:33: the Fable 5.2 high review (subagent, read-only, the same bundle and questions): the verdict stands, no
  P0; four P1 and seventeen P2 findings on wording, caveats and traceability (REPORT.md §9). Its text:
  `reviews/results-review-fable.md`.
- Answered at 14:40 (REPORT.md and this log):
  - Traceability: `eval/stats.py`, `eval/verdict.py` and `train/choose.py` are as of ab513fc (03:27, before the label
    runs), unchanged at the read (sha256 e6629fae…, fd4fd6a1…); the read's input is `out/e2-final/e2.jsonl.gz`
    (228f0aa3…). `pipeline/e2_tables.py` remakes `results/e2-allocations.json` (identical) and the per-deal CSV given
    to the reviewers (c37049c3…, identical).
  - Determinism: the 18 E2 deals played on both machines agree in all four scores, both move lists, the first
    difference and the arm order; their allocations differ only in the float sum of neff (≤ 6e-6).
  - The E2 watchdog never restarted the run (its log: started 12:27:20, "DONE seen" 14:13:51); both manifests have an
    empty code history.

## Local HIF core round (14:36–14:50; HIFCORE.md)

- Design committed before any game (c47dc4b); 120 HIF core question files copied to the workstation's mirror (missing
  files only; all 120 checked identical by sha256).
- Workstation (pgid 1353922, 24 workers, watchdog never restarted) 318 deals, Mac (14 workers, reverse) 191, 29 on
  both (identical in every score and move), 0 refused. `env/after_hifcore.sh` merged and read once at 14:50.
  Nothing was sent to gakumas.wiki.

## Archive of 2.2 (15:00)

- On the user's word (commit and push 2.2 to the earlier GKBench fork, which the user then named): a redacted snapshot of 30055d2 as `experiments/gkbench-uinet22-20261203/` in the public gkbench-baselines
  repo, branch `research/rules67-post-fanbudget` (the FanBudget studies' branch), commit 51c2339. Left out: the
  starting note, CLAIMS.md and claims/, reviews/make_bundle.py, weights, labels; machine paths, addresses, key names
  and group note IDs became placeholders; the evidence archive holds the merged E2 and HIF core ledgers. The archive's
  verifier passes (9 studies) and the HIF core statistics recompute from the archived ledger.

## Size pilot (from 15:05; PILOT.md)

- Design, generator and units committed before any label (81c5ace); converter, trainer, chooser, export, greedy runner
  and analysis before any score (76c59c8, 2eb39dd). Amendments before any data: PILOT.md §8.
- 15:12–15:20, before the full labels: a smoke test of the chooser on 18 early validation decisions of the pilot's own
  labels (a smoke network, one epoch on 65 training decisions, linked as every arm); it showed the temperature bracket
  was too narrow (PILOT.md §8). Before 15:25: the speed test, one epoch of S and of M on the complete validation
  labels (16,407 decisions), timing only.
- Labels 15:08–17:41: workstation (LAN <workstation LAN address>: Tailscale did not answer) 24 workers forward under the watchdog
  (never restarted) and the throttle; Mac 14 workers reverse; `env/peer_sync.sh` with the Mac's rows copied over.
  - 16:41–17:07: the Mac lost its link to the workstation (the workstation kept running, uptime 10 days; a VPN client
    runs on the Mac). The sync's SSH hung for 25 min with no keep-alive; killed at 17:07, then the sync was restarted
    with keep-alives (d542e62). Twelve units were played on both machines in that window; the workstation's row is
    kept.
  - Result: 10,986 training units (316,375 decisions) and 600 validation units (16,407 decisions); 14 units refused by
    the engine (NativeUnsupported, one card enchant, families AS-DKZPWSS9 and AS-FQ4W53WN), dropped. 80.6 CPU
    thread-hours (estimate 54; stop line 150).
- 17:41 `env/after_dcopy_mac.sh` copied the Mac's rows (sha256 cb8eb2b0…) and wrote FINAL; 17:42 the workstation's
  chain converted (train.jsonl.zst, val.jsonl.zst) and started the nine runs (`train/train_d.sh`).
- 17:44: CUDA out of memory with nine runs at once (M0-f50 died at epoch 1; M ~12 GB, S ~6 GB a run). My first stop
  command (`pkill -f` with the chain's name) matched its own shell and killed only itself, so `env/after_train_ws.sh`
  started on top of the old runs, in the same folder, for ~30 s. 17:46: every training process stopped (patterns that
  cannot match their own shell), the folder moved to `pilot-ckpt-aborted-1746`, and the lanes restarted from scratch.
- 17:46–19:02: the nine runs in lanes (none failed; every arm wrote all its epochs). 19:02–19:10 `train/choose_d.py`
  on the validation decisions (no game score): pick S21 (epoch 2), T 2.32 (out/dcopy-final/choose.json).
- 19:10–21:55: the Mac's chain (`env/after_choose_mac.sh`, started 15:26 with WS_HOST=<workstation LAN address>) kept waiting:
  the Mac had left the office LAN (now <workstation LAN address>), so that address timed out. Nothing ran in that window. 21:55:
  the chain, still at its first wait, was stopped and restarted with the Tailscale address (<workstation>, reachable
  again).
- 21:55–21:57: choose.json and the chosen checkpoints fetched; `train/build_d.py` exported the five full-data arms
  (T 1) and the pick (S21 at T 2.32); parity on 500 validation screens, worst |dp| ≤ 7.1e-4, argmax 100 %.
- 21:57–22:09 G on the workstation (24 workers; 2,560 written, 0 failed); 21:57–22:02 H on the Mac (14 workers; 480,
  0 failed); 22:09–22:32 F on both (workstation forward, Mac reverse, peer files): 1,280 deals, 11 played on both
  machines, identical in every score and move list.
- 22:32 merges (no refusal); 22:33 latency on the Mac (S ×0.39, M ×1.28 of 2.1's median); 22:34 `eval/pilot_stats.py`,
  run once: every replay check passes. Results: PILOT_REPORT.md.
- 22:34: the analysis read once (PILOT_REPORT.md). 22:38–22:52: review by Fable 5.2 high on a redacted bundle
  (`reviews/make_bundle.py`, now also redacting LAN addresses; per-deal CSVs by `eval/pilot_deals_csv.py`): no P0,
  every number reproduced; its findings and my answers are in `reviews/pilot-review-fable.md`.
- 22:54: after the read, the 8 zero-score games replayed on the Mac (`pipeline/zero_check_d.py`,
  `out/pilot-zero/zero.json`): all 0 again, real final scores (the scratch S network burns stamina or never scores).
  The report was revised: the size effect is unresolved (about +3 % to +4 %), not absent; robustness views added.

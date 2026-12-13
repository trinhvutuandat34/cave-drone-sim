# team1 acceptance criteria (fixed 2026-12-04 before any new change or run; approved by the user as written, B2 included)

A candidate replaces the frozen baseline only if it passes every hard gate (sections 1-3) and then meets
the performance rule (section 4). Otherwise 7d87055 stays the best version. Speed never buys back safety:
a faster candidate that fails any safety gate is rejected.

## Baseline (frozen): 7d87055, agent hash 0adabf69, unmodified instructor simulator

| | standard, seeds 0-9 | `--target-error 20`, seeds 0-9 | all 20 |
|---|---|---|---|
| success | 10/10 | 10/10 | 20/20 |
| median lap / mean | 320.6 s / 328.6 s | 348.8 s / 359.5 s | 331.2 s |
| in-flight contacts (runs) | 3 (3) | 6 (5) | 9 (8) |
| touchdown contacts (runs) | 8 (8) | 9 (9) | 17 (17) |
| worst hit | 0.90 m/s | 1.17 m/s | 1.17 m/s |
| landed from base, median / max | 0.51 / 1.09 m | 0.76 / 1.17 m | |
| battery left, min | 0.61 | 0.60 | |

Per-seed laps, standard: 315.9, 320.8, 391.7, 311.1, 312.0, 321.9, 346.5, 320.5, 325.6, 320.4.
Per-seed laps, error 20: 349.4, 329.6, 325.3, 398.0, 393.4, 345.2, 348.2, 385.1, 332.9, 388.2.
Source: the 20 result and progress files listed in `runs/README.md`. A contact is any rock impact at
>= 0.3 m/s that is not a clean landing (`collisions`, `worst_hit_ms`). In-flight vs touchdown is split at the
switch to descend mode in the 10 s progress rows, so a contact in the last 10 s before descending counts as
touchdown.

## 1. Integrity (hard)
- Exact agent file hash recorded; the same hash in every validation run.
- Instructor simulator unmodified: a fresh worktree with `git checkout origin/main -- cavesim`.
- Same commands and settings as the baseline:
  `python -m agents.eval_rescue --agent agents.team1 --seeds 0 1 2 3 4 5 6 7 8 9` and the same with
  `--target-error 20`.
- The agent uses only `info` and `obs`: no `maps/`, no simulator internals, no seed-specific or hardcoded
  routes, nothing copied from vDEMO. Helper files are named `team1_*` (student guide section 8), so
  `agents/slam.py` becomes `agents/team1_slam.py` before validation.
- Any change to the agent after validation voids it: all runs are repeated.

## 2. Mission success (hard)
- 20/20 on the standard and error-20 seeds 0-9.
- Every unseen seed run (standard 10-13 at least; error 20 10-13 where time allows) succeeds.
- One failure anywhere (crash, flip, timeout, battery, out of course, no rescue, landing beyond 3 m) rejects
  the candidate.
- Added 2026-12-08 at the user's request, applies to every candidate including the final SLAM agent: every seed
  must succeed, where success is the evaluator's own `success: true` = the drone reached the survivor (within
  3.0 m, clear line of sight), then landed back at base (within 3.0 m, horizontal). It must hold on every seed
  of every validation sweep (standard 0-9, error 20 0-9, unseen standard 10-13, unseen error 20 where run): no
  "n out of m", no dropping a seed. A seed with no finished run counts as a failure. Success is the minimum, the
  safety gates S1-S6 still apply on top of it.

## 3. Safety (hard; each of these is "materially worse")
| | limit | baseline |
|---|---|---|
| S1 any single hit, any run, unseen seeds included | < 1.34 m/s (67% of the 2.0 m/s crash speed; 1.2 m/s until 2026-12-10, see section 10) | 1.17 |
| S2 in-flight contacts over the 20 runs | <= 9, in <= 8 runs | 9 in 8 |
| S3 touchdown contacts over the 20 runs | not significantly more frequent than the baseline's: one-sided permutation test of the candidate's 20 per-run counts against the baseline's 20 (difference of means, 200 000 resamples, seed 0), fail at p < 0.05, i.e. about 22 or more (<= 17 until 2026-12-09, see section 8) | 17 in 17 runs |
| S4 landing distance from base, every run | <= 3.0 m, the course's own return radius (1.5 m until 2026-12-08, changed at the user's request; S5 medians unchanged) | max 1.17 |
| S5 landing distance, median per set | <= baseline + 0.25 m (std 0.76, error 20 1.01) | 0.51 / 0.76 |
| S6 battery left, every run | >= 0.55 | min 0.60 |

Aim, not gate: zero in-flight contacts and fewer touchdown contacts than the baseline.

## 4. Performance (after sections 1-3 pass)
**A. Target met:** standard median lap < 300 s on seeds 0-9, and the error-20 median no worse than 348.8 s.

**B. Otherwise, verified improvement over the baseline, either:**
- B1 faster: standard median <= 315.6 s (at least 5 s better, about the median's route noise); error-20
  median <= 348.8 s; and the 20 paired per-seed lap differences (candidate - baseline, same seed and hint)
  pass a one-sided Wilcoxon signed-rank test at p < 0.05.
- B2 safer at the same speed: total contacts over the 20 runs <= 18 (30% fewer than 26) and in-flight
  contacts <= 4, with both medians no more than 5 s worse than the baseline.

**Per-seed regression check:** any seed more than 30 s slower than its baseline lap (about twice the route
variation seen between variants) is diagnosed from telemetry. If the cause is a safety event (roof trap,
stall against rock, near-crash) the candidate is rejected even if the medians pass.

## 5. Screening before a full validation (saves runs; not a promotion)
Each change is first tested alone, then in combination, on paired seeds against the same seeds' baseline laps:
- Known failure cases flown without roof contact: vertical cost x2 on seed 5 and the lifted climb cap
  on seed 3 (whenever the candidate contains these changes); seed 6's shaft climb succeeds.
- On at least 4 paired seeds: no crash, no hit >= 1.34 m/s (S1; 1.2 until 2026-12-10), in-flight contacts no more than the baseline on
  those seeds, and mean lap difference <= 0.
Two seeds never promote a change. Only a candidate that passes screening gets the full 20 runs plus unseen
seeds.

## 6. Decision
| result | action |
|---|---|
| any gate in 1-3 fails | reject; 7d87055 stays |
| gates pass, A met | accept as the new best |
| gates pass, B1 or B2 met | accept as the new best |
| gates pass, neither A nor B | keep 7d87055; report as not significant |

Report for every validated candidate: per-seed lap, rescue time, in-flight and touchdown contacts, worst
hit, landing distance, battery left, the paired differences and the test result.

## 7. Addendum 2026-12-08: the final agent must use SLAM
The course requires SLAM, so 7d87055 (no SLAM) is a comparison baseline only and cannot "stay" as the final agent.
For the SLAM candidate d61e8873 the user agreed: it is judged on sections 1-3 (integrity, success on all 20 runs plus
unseen std 10-13, S1-S6 with the thresholds above, unchanged). Section 4 (A, B1, B2 against 7d87055) is reported for
information, not as a gate.

## 8. Addendum 2026-12-09: S3 as a significance test (user: "do what you need to do with S3")
- Why: the old limit (<= 17) was the baseline's own count, so a candidate that lands exactly as well as the baseline
  failed it about half the time. The six validations so far gave 14-18 touchdown contacts over 20 runs: 7d87055 17,
  7d87055 + LAND_HOLD 17, 7dcfadbe 18, d61e8873 17, 68b8ab27 14, cfeb459b 18. A 160-landing bench of eight landing
  rules (NOTES 2026-12-09 19:34) found the touchdown rate set by the simulator's floor gusts and its landing mode, not
  by the agent's hand-over. Section 3 calls its gates "materially worse"; one contact over the baseline's count is not.
- New rule: one-sided permutation test, the candidate's 20 per-run touchdown counts (standard 0-9, error 20 0-9)
  against the baseline's 20, statistic the difference of means, fail at p < 0.05 (gates.py). It uses the runs' own
  scatter (mostly 0 or 1 contact per run), so it is tighter than a count (Poisson) test, which would allow up to 29.
  Examples: 20 contacts in 20 runs p 0.12 (pass); 22 in 20 p 0.03 (fail); 24 in 18 p 0.03 (fail). A candidate with
  the baseline's true rate fails it about 5% of the time.
- Chosen after cfeb459b's validation was known (18 contacts in 15 runs, p 0.50). Any reasonable test of "more frequent
  than the baseline" passes 18 against 17 (a Poisson count test gives p 0.50 too), so the verdict does not hang on the
  choice of test.
- Severity stays with S1 (every hit, touchdown hits included, under 1.2 m/s). S1, S2, S4-S6 and sections 1, 2, 4-7 are
  unchanged. The rule applies to every candidate; earlier ones are re-judged in NOTES.
- The aim stays: fewer touchdown contacts than the baseline.

## 9. Addendum 2026-12-10: 944818d4 kept despite S1 (user: "I want to keep 944818d4")
- 944818d4 (FLOWN_UP on) hit 1.33 m/s in flight on e20 s0 (shaft west ledge, t 181 s), over S1's 1.2 m/s. Told
  that S1, the baseline and these gates are the team's own bar (the course asks for a lap under 500 s with SLAM; the
  simulator crashes a drone at 2.0 m/s), the user chose to keep 944818d4.
- Superseded the same day by section 10 (S1 = 1.34 m/s for every agent): 944818d4 needs no exception.
- This is an exception for 944818d4 only, not a new threshold: S1 stays 1.2 m/s for every other candidate, and
  944818d4's report states the S1 miss. Its validation was resumed to finish sections 1-3 on all 24 runs; any other
  gate it fails is reported to the user before it replaces cfeb459b.

## 10. Addendum 2026-12-10: S1 raised to 1.34 m/s for every agent (user: "Set S1 to 1.34 m/s for all agent")
- New S1: every hit, any run, unseen seeds included, under 1.34 m/s (67% of the 2.0 m/s crash speed). Applies to
  every agent, past and future, and to the screening check in section 5. Section 9's exception is no longer needed.
- Set by the user after the hits were known: 133 validation runs of the six SLAM agents had their worst hit at 0.9 m/s
  or more in 10 runs, 1.2 or more in 7 (1.23, 1.24, 1.24, 1.32, 1.33, 1.35, 1.36), 1.4 or more in none, no crash.
  The strikes over 1.2 came while climbing (vertical speed capped at 1.5 m/s). A head-on strike at the 3 m/s level
  cruise has not happened in these runs but could exceed 2.0 m/s; S1 does not cover that case any better at 1.34.
- Re-judged under 1.34 (all other gates as now): d61e8873 passes every hard gate (worst 1.24); 944818d4's 1.33 passes
  (its last runs are still to be judged); 68b8ab27 (1.35) and be24f4e1 (1.36, also S2 and S5) still fail S1;
  7dcfadbe now passes S1, S3 and S4 but fails S6 (battery 0.54). cfeb459b is unchanged (worst 0.90).
- Several agents may now pass every gate. The final agent is chosen among them by the user, on the reported laps
  and contacts. cfeb459b stays the committed final agent until then.
- Old screening scripts (scrwf.py, scrsm.py, scrck.py, scrag.py, scrfu.py) keep 1.2: they record past screens.
- Outcome 2026-12-10 09:05: 944818d4 finished all 24 runs (24/24 rescued and returned) and fails S1 (e20 s8 hit
  1.38 m/s) and S2 (13 in-flight contacts in 8 runs, limit 9). The SLAM agents that pass every hard gate are
  cfeb459b and d61e8873.

## 11. Addendum 2026-12-10: two accepted SLAM agents, 944818d4 by exception (user: "944818d4 will be an exception, we will accept it as the fastest baseline with cfeb459b as the safe baseline.")
- 944818d4 (cfeb459b + FLOWN_UP = True) finished 24/24 but fails S1 (e20 s8 hit 1.38 m/s) and S2 (13 in-flight
  contacts in 8 runs). The user accepts it anyway, as an exception for this hash only: S1 = 1.34 m/s and S2 stay
  as they are for every other candidate, and every report of 944818d4 states both misses.
- Two references for SLAM work from now on: cfeb459b, the safe baseline (passes every gate; worst hit 0.90 m/s,
  in-flight 4), and 944818d4, the fastest baseline (median 316.3 s over the 20 validation runs, cfeb459b 331.8).
  New candidates are reported against both: lap time against 944818d4, contacts and hits against cfeb459b.
- Unchanged: the gates themselves, 7d87055 as the frozen no-SLAM baseline and the S3 reference, and agents/team1.py,
  which stays cfeb459b. 944818d4's code differs from it only by FLOWN_UP = True (team1_wip/val_fu_944818d4).

## 12. Addendum 2026-12-12: 273e7238 installed as the final agent (user: "Yes, install it")
- 273e7238 = 264ebef8 + LAT_R 5.0 / LAT_LIFT 2.5 (lineage: cfeb459b + FLOWN_UP, MAP_BRAKE 2.0, SEARCH_NEAR,
  ROOF_CONFIRM, LAT) passed sections 1-3 and 7 on its 24-run validation (NOTES 2026-12-11 23:35): 24/24, worst hit
  0.89 m/s, 2 in-flight contacts in 2 runs, S3 p 0.883, landing max 1.71 m, S5 0.40 / 0.56, battery min 0.65;
  24-run median lap 318.2 s (944818d4 316.4, cfeb459b 331.8).
- agents/team1.py is now 273e7238 and replaces cfeb459b. Unchanged: every gate and threshold, cfeb459b as the safe
  reference and 944818d4 as the fast reference for any later candidate, 7d87055 as the frozen no-SLAM baseline and
  the S3 reference.

## 13. Addendum 2026-12-14: bf7a1d79, the submitted file of 273e7238 (user: "Yes, rename and rerun")
- The student guide (section 8) takes `agents/<team>.py` plus helper files whose names start with the same prefix.
  273e7238 imported `agents.flight_control`, which is not in the instructor's repository: in a clean copy of
  origin/main with our `agents/team1*.py` the agent failed to load (ModuleNotFoundError).
- Fix: `agents/flight_control.py` renamed to `agents/team1_flight_control.py` (content unchanged, sha256 045129cb),
  import line changed. agents/team1.py is now bf7a1d79; it differs from 273e7238 only in that line.
- Section 1 voids a validation on any change, so the 24 runs (std 0-13, e20 0-9) were repeated in a clean copy of
  origin/main plus only our agents/team1*.py and agents/eval_rescue.py: all 24 flights are identical to 273e7238's
  (evaluator score, true and odometry trails, every progress row; team1_wip/sub_bf7a1d79/cmp_same.py) and gates.py
  reports no hard-gate failure. The numbers of section 12 hold for bf7a1d79.
- Unchanged: every gate and threshold, cfeb459b as the safe reference, 944818d4 as the fast reference, 7d87055 as the
  no-SLAM baseline. The stored reference copies still import agents.flight_control: to fly one, copy
  agents/team1_flight_control.py to agents/flight_control.py as well.

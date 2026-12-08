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
| S1 any single hit, any run, unseen seeds included | < 1.2 m/s (60% of the 2.0 m/s crash speed) | 1.17 |
| S2 in-flight contacts over the 20 runs | <= 9, in <= 8 runs | 9 in 8 |
| S3 touchdown contacts over the 20 runs | <= 17 | 17 |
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
- On at least 4 paired seeds: no crash, no hit >= 1.2 m/s, in-flight contacts no more than the baseline on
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
For the SLAM candidate d61e8873 the user agreed: it passes on sections 1-3 (integrity, success on all 20 runs plus
unseen std 10-13, S1-S6 with the thresholds above, unchanged). Section 4 (A, B1, B2 against 7d87055) is reported for
information, not as a gate.

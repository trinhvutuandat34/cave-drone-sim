# team1 lap-time push: results (2026-12-04, second brief 2026-12-05)

Goal: median `rescue_easy` lap under 300 s without losing reliability.
Outcome: no tested change beat the validated agent safely. The best validated version is unchanged.

## Best validated agent and fallback

| | commit | team1.py hash | standard (10) | `--target-error 20` (10) |
|---|---|---|---|---|
| best | 7d87055 | 0adabf69 | 10/10, median 320.6 s (311.1-391.7) | 10/10, median 348.8 s (325.3-398.0) |
| fallback | f91c059 (tag `team1-fallback-f91c059`) | | validated earlier | |

All 20 runs: no crash, worst hit 1.17 m/s (frame breaks at 2.0), landed 0.14-1.21 m from base (limit 3 m).

Reproduce (instructor's simulator): `git worktree add --detach <dir> 7d87055`, then in `<dir>`
`git checkout origin/main -- cavesim` and

```
python -m agents.eval_rescue --agent agents.team1 --seeds 0 1 2 3 4 5 6 7 8 9
python -m agents.eval_rescue --agent agents.team1 --target-error 20 --seeds 0 1 2 3 4 5 6 7 8 9
```

## Where the time goes (validated agent, harness-side truth)

Typical lap (seed 3, 311 s): approach 5 s, outbound 172 s / 417 m, search 2 s, return 126 s / 359 m, landing 7 s.

- The return is the same 126-128 s / 359-367 m on every seed (2.86 m/s against the 3.0 m/s airframe limit).
- Outbound vs the same route at return speed: +46 s on seed 3, about 20 s from 16% more distance and 26 s from
  lower speed (2.42 vs 2.86 m/s).
- The extra distance is not dead ends: the outbound runs parallel 3.5 m sideways / 2 m up or down from the later
  return line (off it 96-150 s) and travels 71-102 m vertically against 41-48 m on the way back.
  Loitering (<2 m net progress in 5 s) is only 0-4 s a lap.
- Outbound speed loss (seed 3, 34 s below 3 m/s): climbs and near-vertical aims 15 s (1.5 m/s vertical limit and
  the blind-climb cap), aim swings after replans 7 s, side cap 5 s, turns and re-acceleration 5 s, short aim 1 s.
- Frontier goals change ~45 times per outbound but never back to the goal just left: the frontier recedes as the
  LiDAR sees further, not indecision.
- Outer PID: no overshoot past a still aim (0-0.22/min), steady vz error ~0 (autopilot feeds gravity forward and
  integrates), D on measured velocity (0.03 m/s noise). Weaving follows replans that swing the aim.

## Changes tested (each alone, identical seeds, against the baseline)

| change | seeds | lap change vs baseline | safety | verdict |
|---|---|---|---|---|
| speed-scaled lookahead + bend speed cap (A_TURN 4) | 3, 7, 0, 0 err20 | +17.5, +14.9, +24.2, +18.3 | clearance better | rejected |
| outer-loop KP 2.0 | 3, 7 | +18.8, +11.9 | 2.4-2.9 s under 0.3 m | rejected |
| lookahead + KP 2.0 (interaction) | 3, 7 | +52.8, +64.5 | 3 in-flight hits to 1.44 | rejected |
| A: vertical metre costs 2x in the planner | 3, 7, 0, 5 | -14.0, -1.3, -10.3, +31.0 | seed 5: 6 hits to 1.36 | rejected |
| B: frontier commitment 10 pts within 5 m | 3, 7 | +16.3, +2.5 | ok | rejected |
| C: speed caps per axis (3 across, 1.5 vertical) | 3, 7 | +75.7, -7.0 | seed 3: 3 hits to 1.29 | rejected |
| D: blind-climb cap lifted over mapped free air | 3, 7 | +19.7, -12.4 | seed 3: 2 hits to 1.24 | rejected |
| E: roof guard after suction (with A s5 / D s3) | 5, 3 | +28.2, +93.2 | A s5 clean; D s3 5 hits to 1.40 | rejected |
| SLAM base + roof package R (ROOF_MEM 10, ASSUME_TRIM, ROOF_BLOCK) | 2, 3, 6, 7, e20 0, +Z_COST s5, +BLIND_MAP s3 | 1 of 7 succeeded (s2 -42.1) | blocks the shaft climb to the survivor (22-24 m up); 3 out of course, hits to 1.49 | rejected (NOTES 17:53) |
| SLAM only, every trial switch off (team1 ad981424) | 2, 3, 5, 6, 7, e20 0 | 6/6, see NOTES 22:15 | s2 shaft hit 1.32 under a false roof; landings 1.87 / 1.62 m | failed screening |
| SLAM + ROOF_MEM 10 alone (to 270 s) | 6, 2 | no rescue | holds false shaft roofs, climb cap 0 | rejected |
| SLAM + ASSUME_TRIM alone / ROOF_BLOCK alone (to 270 s) | 6, 2 | rescue 174-192 s | shaft passed; 1 in-flight 0.55 (ASSUME_TRIM s2) | not run to full missions |
| SLAM + ROOF_SEEN (roof patch ignored when the map column up to it is seen free; team1 be24f4e1) | screening 6 seeds, then all 24 validation runs | screening mean -13.6; validation std median 324.9, e20 331.4, 20-pair mean -12.4, Wilcoxon p 0.115 | validation: hits 1.36 / 1.32 / 1.23, 13 in-flight contacts, landings 1.69 / 2.28 m | **failed validation** (below) |
| 7d87055 + LAND_HOLD=0.5 (team1 c4abd417) | all 24 validation runs | std median 323.1, e20 350.4, 20-pair mean +0.3, p 0.43 | hard gates pass; contacts unchanged; landing medians 0.56 / 0.48 m | no performance gate: kept off |
| SLAM + ROOF_BLOCK alone, full missions (ad981424 + switch) | 0, 2, 3, 5, 6, 7, e20 0, 2, 5 | mean -9.9, median -6.5 (s2 -79.3, s0 +41.7) | 9/9; 1 in-flight 0.57 (7d87055 3); 3 firings on real pocket roofs, 12 on false shaft roofs (s0 shaft 76 s) | passed screening; validation with LAND_HOLD (team1 d61e8873) stopped by the user after 3 of 24 runs (std s0 +43.6, s1 -4.4, s2 -80.4): no verdict (NOTES 2026-12-07 07:36) |
| SLAM + ASSUME_TRIM alone, full missions | same 9 | 8 others mean -12.4 | e20 s5 crashed (1.38 m/s, shaft wall) | rejected |
| SAFE_CLIMB: lag-aware roof braking + close roof held through dropouts (team1 056414a1), alone and with A / D | alone 3, 7; A 0, 3, 5, 7; D 3, 7 | vs 7d87055 mean +28.4 (alone +58.0, +10.9; D s7 +140.1); slower than A / D without it on all 6 seeds they survived | no hit >= 1.2; 2 in-flight contacts (1); holds all on false roofs; A s5 / D s3 never reached the old capture spots | rejected (NOTES 2026-12-07 03:05) |

Two seeds cannot separate an effect from route chaos: every route-changing variant flew a different outbound.
Lap claims above are per seed; none is significant on its own.

## Hidden failure mode found

In a tall chamber early in the outbound (t 30-50 s, 8-11 m above the floor) the frontier goal can sit 1.3-4.4 m up
under a roof the LiDAR cannot see (props hide everything above 33 deg). The drone climbs at 1-1.5 m/s, sees the roof
at ~0.4 m hull clearance, commands full descent too late, and the ceiling suction pins it (rising against -1.5 to
-3 m/s commands, hits 1.24-1.44 m/s). The validated agent never routes there on its 20 seeds; A, D and the
lookahead+KP variant did. Escaping after capture does not work (E); only prevention would, e.g. not targeting
frontiers under an unseen roof or climbing slowly toward one. That is the blocker for the route-level speedups
(A and D saved 10-14 s on three of six runs).

## Second brief (2026-12-04/05): SLAM, roof protection, landing

- **SLAM alone** gives a better return (corrected end error 0.01-0.06 m, return 130-136 s) but failed screening:
  a 1.32 m/s shaft hit under a false roof (shaft side walls 1-2 m away, tilted 40-50 deg, read as a roof 0.3-1 m up),
  the same estimator the validated agent uses. Pose corrections were ruled out (no jumps, map/frontier/target/return
  consistent).
- **ROOF_SEEN** fixed the shaft (capped shaft ticks 14% -> 4-6%, seed 6 shaft 63 -> 33 s) and passed six-seed
  screening, but failed the 24-run validation. Tick telemetry with the switch on reproduces every validation contact;
  with it off the same seeds have none. It drops real ceilings too: outside the shaft 445 of 4793 dropped patches had
  the true roof within 0.5 m of the patch (inside the shaft 2 of 931). At 0.5 m voxels the map marks cells by a
  sloping ceiling free, so a seen-free column does not prove there is no rock within ~1 m, and no patch feature
  (distance, offset, normal, count, free-column length) separates shaft walls from close real ceilings. The dropped
  ceilings send the drone into the early-outbound pockets of the failure mode below (std s0, e20 s2, e20 s5).
  Same lesson as change D: lifting the roof cap on mapped free air is unsafe.
- **Landing**: the S4 failures (std s1 1.69 m, s4 2.28 m) start within 0.16 m of base at ~1 m up and slide in the last
  0.3 m during the hand-over (ground effect + floor gusts), in landing code shared with the validated agent.
  LAND_HOLD=0.5 (between 1.0 and 0.3 m floor gap, pull back to the spot at <= 0.25 m/s on top of the drift brake),
  same flights up to the descend: landed 0.28 / 0.48 / 0.41 m (were 1.69 / 2.28 / 1.49) on std s1 / s4 / s5,
  touchdown contacts 1 instead of 2, laps 2.8-5.0 s shorter. Three worst-case seeds only.
- **7d87055 + LAND_HOLD validation** (team1 c4abd417, 24 runs, 2026-12-07): all hard gates pass, no performance gate.
  Same flights up to the last descend. Laps std median 323.1 / e20 350.4 (20-pair mean +0.3 s, p 0.43), contacts
  9 in-flight in 8 runs + 17 touchdown (unchanged), landing medians 0.56 / 0.48 m (were 0.49 / 0.72), worst 0.99 m
  (was 1.21), p 0.70. No measurable effect on 7d87055, whose landings do not slide; kept off. Unseen std seed 13
  showed 4 in-flight contacts up to 1.15 m/s on the incumbent's own flight (NOTES 2026-12-07 01:15).
- **SLAM + ROOF_BLOCK + LAND_HOLD validation** (team1 d61e8873, 2026-12-07): stopped by the user after 3 of 24 runs.
  std s0 359.5 s (+43.6, the false-shaft-roof stall), s1 316.4 (-4.4), s2 311.3 (-80.4); no in-flight contacts,
  landings 0.35-0.60 m. No verdict. Code and finished runs in `team1_wip/val_rb_d61e8873/`; the 21 missing jobs are
  listed for a resume (NOTES 2026-12-07 07:36).
- Official landing limit is 3 m; S4 (1.5 m per run) and S5 (median) are stricter internal gates from ACCEPTANCE.md.

## Remaining weaknesses of the validated agent

- Median 320.6 s; the sub-300 s target is not met.
- Drift-limited seeds: seed 2 searched 44 s (9.6 m drift at the rescue). The unvalidated pose-graph SLAM
  (`agents/team1_slam.py`) cuts that to ~1.4 m in replay; live seed 2 309 s, seed 7 350 s (unexplained), not validated.
- Touchdown contacts 0.36-0.96 m/s: hand-over to the sim's landing while still sinking or drifting.
- The roof-suction trap above, latent behind route choice.

## Files

`team1_wip/`: `gates.py` (ACCEPTANCE §2-§4 from evaluator runs: `python gates.py <runs> <team1 hash prefix>`), `compare.py` (paired telem vs 7d87055), `telem.py` (per-tick telemetry), `ctrlstats.py` (metrics), `valcmp.py` (per-seed comparison with the
validated laps), `team1_trials.py` (all trial switches, defaults = validated behaviour: LOOK_ADAPT, Z_COST,
HOLD_BONUS/HOLD_R, AXIS_CAP, BLIND_MAP, ROOF_GUARD), `team1_lookadapt.py`, `tel_*.npz` logs, `NOTES.md` (full log).
Rerun a trial: `python telem.py <repo with team1_trials.py as agents/team1.py> <seed> out.npz Z_COST=2.0`,
then `python ctrlstats.py out.npz`.

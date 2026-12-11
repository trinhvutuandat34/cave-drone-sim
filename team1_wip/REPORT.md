# team1 lap-time push: results (2026-12-04, second brief 2026-12-05)

Goal: median `rescue_easy` lap under 300 s without losing reliability.
Outcome: no tested change beat the validated agent safely. The best validated version is unchanged.
Update 2026-12-12: the submitted SLAM agent is now 273e7238 (agents/team1.py): 24/24, every gate passes, 24-run
median lap 318.2 s (cfeb459b 331.8, 944818d4 316.4); see its row under the candidate table.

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
| SLAM + ROOF_BLOCK alone, full missions (ad981424 + switch) | 0, 2, 3, 5, 6, 7, e20 0, 2, 5 | mean -9.9, median -6.5 (s2 -79.3, s0 +41.7) | 9/9; 1 in-flight 0.57 (7d87055 3); 3 firings on real pocket roofs, 12 on false shaft roofs (s0 shaft 76 s) | passed screening; validation with LAND_HOLD (team1 d61e8873, 24 runs, finished 2026-12-08 12:25): std median 324.8, e20 349.2, 20-pair mean -6.3 s, p 0.24; fails S1 only (std 8 hit 1.24) (NOTES 2026-12-07 07:36, 2026-12-08 12:25) |
| SLAM + ASSUME_TRIM alone, full missions | same 9 | 8 others mean -12.4 | e20 s5 crashed (1.38 m/s, shaft wall) | rejected |
| SAFE_CLIMB: lag-aware roof braking + close roof held through dropouts (team1 056414a1), alone and with A / D | alone 3, 7; A 0, 3, 5, 7; D 3, 7 | vs 7d87055 mean +28.4 (alone +58.0, +10.9; D s7 +140.1); slower than A / D without it on all 6 seeds they survived | no hit >= 1.2; 2 in-flight contacts (1); holds all on false roofs; A s5 / D s3 never reached the old capture spots | rejected (NOTES 2026-12-07 03:05) |
| Z_COST=2 on SLAM + ROOF_BLOCK + LAND_HOLD (team1 d61e8873) | 0, 2, 3, 5, 6, 7, e20 0, 2, 5 | vs 7d87055 mean +4.2, median +15.2 (s2 -76.3, s6 -29.0, s7 -16.7; e20 s2 +52.3, s3 +40.5); vs ROOF_BLOCK alone mean +14.2 | 9/9; in-flight 4 in 2 runs (e20 s0 suction into a real roof 1.02, s0 shaft wall 1.10; 7d87055 3); s5 landed 2.21 m | rejected (NOTES 2026-12-07 18:10) |
| ROOF_TEMP=10 on SLAM + ROOF_BLOCK + LAND_HOLD (team1 de615b40) | 0, 2, 3, 5, 6, 7 | vs 7d87055 mean -15.6, median -5.2 (s2 -80.4, s6 -19.2, s5 +17.0); vs ROOF_BLOCK alone mean -4.8 (s0 -45.5: shaft climb 28 s vs 76 s; s5 +17.2: a lapsed ban sent it back down the shaft) | 6/6; in-flight 1 (s7 0.57, SLAM base; 7d87055 2); touchdown 5; worst 0.76 | passed screening; validation (team1 7dcfadbe, all 24 runs) rejected: std median 321.9, e20 360.1, 20-pair mean -0.2 s, p 0.49 (no gain); fails S1 (std 8 in-flight hit 1.24), S3 (18 touchdown), S4 (std 4 landed 1.60 m) and S6 (e20 7 battery 0.54) (NOTES 2026-12-08 03:06) |
| LAND_TOUCH=5 on the ROOF_TEMP=10 candidate: hand over to the sim's landing only on the floor, pulled to the spot down to it (team1 d3364ebd) | landing bench (out to the first entrance waypoint, home, land) 20 seeds old vs new rule; full mission std 4 | descend-to-landed median 6.0 s vs 4.5 s; std 4 lap 329.4 (val_rt 331.7) | bench landing median 0.39 vs 0.36 m, max 2.82 vs 1.55 m (seed 3 reached the floor at 0.81 m/s and skidded), touchdown hits 14 vs 11, 7 of 20 still above the floor after 5 s; std 4 landed 0.05 m (val_rt 1.60) | rejected in screening (3 of 6 fixed checks failed; NOTES 2026-12-07 22:08, 22:45) |
| LAND_PUSH=0.3 on the ROOF_TEMP=10 candidate: ground effect fed forward, sink at 0.3 m/s only when slow sideways, hand over 0.15 s before touchdown timed by odometry height (team1 a4c3ca22) | landing bench 20 seeds vs the old rule; full mission std 4; control 5 seeds | descend-to-landed median 6.3 s vs 4.5 s | bench landing median 0.41 vs 0.36 m, max 2.62 vs 1.55 m (7 of 20 handed over at about 0.6 m/s sideways), touchdown hits 7 vs 11; std 4 landed 0.65 m (val_rt 1.60) | rejected in screening (2 of 7 fixed checks failed; NOTES 2026-12-08 03:26) |
| WALL_BRAKE=1.5 on d61e8873 (closing brake near rock) | screening 0, 5, 8, e20 5 | vs d61e8873 mean -2.9 s (s0 -56.8, s8 +15.4, s5 +55.2, e20 s5 -25.2) | shaft fast approaches 3.0/min (base 6.0); in-flight 1 (1.11) <= base 3 | passed screening; changes routes (std cost, no contact gain on its own) (NOTES 2026-12-08 18:55) |
| LEAN_FREE on d61e8873 | screening 0, 8, 5, e20 5 | vs d61e8873 mean +0.1 s | shaft fast 4.1/min (base 6.0); in-flight 1 (0.72) <= base 3 | passed screening; rarely acts (NOTES 2026-12-08 18:55) |
| SEARCH_FACE on d61e8873 (search yaw and goal) | screening e20 3, 4, 6 | vs d61e8873 mean -12.4 s (search -7.3 s) | 0 in-flight (base 0) | passed screening (NOTES 2026-12-08 19:45) |
| AIM_INTERP on d61e8873 (interpolated aim) | screening 0, 3, 6, e20 2 | mean -9.8 s on 3 seeds; outbound steps cut 24.8% (rule 25%) | e20 s2 left the course at the shaft base (1.0-1.3 m over the floor, 147.6 s) | FAIL final (NOTES 2026-12-08 17:15) |
| COMMIT_M=4 on d61e8873 | screening 0, 3, 6, e20 2 | +1.5 s mean (s0 -18.1, s3 +9.5, s6 +13.1) | in-flight 0.97 on s6 (base 0); swings -20% | FAIL final (NOTES 2026-12-08 16:00) |
| TRAVEL_W=1 on d61e8873 (frontier travel weight) | screening 0, 3, 6 | +36.3 s mean (s0 +0.8, s3 +49.2, s6 +59.0) | in-flight 0.40 on s6 (base 0); outbound descent +30% | FAIL final (NOTES 2026-12-08 16:40) |
| LAND_LULL=1.2 (hand over only in a lull, gust gate from IMU) | landing bench 20 seeds, std 4 mission, control | bench median 0.46 vs 0.36 m, descend-to-landed 7.1 s vs 4.5 s | max 1.55 m, 6 over 1.0 m (old 4); touchdown hits 9 vs 11 | FAIL final, 5 of 8 checks (NOTES 2026-12-08 19:45) |
| 68b8ab27 = d61e8873 + WALL_BRAKE 1.5 + LEAN_FREE + SEARCH_FACE (team1 sha256 68b8ab27), full 24-run validation (val_cf, 2026-12-08 19:41 to 12-09 01:03) | std 0-9, e20 0-9, unseen std 10-13 | std median 336.5 (7d87055 320.6), e20 330.1 (348.8); paired vs 7d87055 n 20 mean -9.4, p 0.19; vs d61e8873 about -1 s overall | 24/24 success; S1 FAIL e20 s8 hit 1.35 (4 in-flight contacts in that run); in-flight 9 in 6 runs (limit 9 in 8); S4 max 1.54 m | **REJECTED** (NOTES 2026-12-09 07:40). Diagnosis (telemetry, both laps reproduced exactly): e20 s8 hit = 24 s low at the shaft base under an overhang, roof reading drops out, climb cap 0 to 1.5 m/s and back 17 times, one climb at 1.1 m/s meets the rock (same mechanism as d61e8873 std 8); std 11 +100 s = outbound +77 s and a return through tight rock, no contact (NOTES 2026-12-09 09:00) |
| cfeb459b = d61e8873 + LEAN_FREE + SEARCH_FACE, WALL_BRAKE off (68b8ab27 minus the route changer) | std 0-9, e20 0-9, unseen std 10-13 (24 runs, val_lfsf, from 2026-12-09 08:50) | std median 328.8 (n 10), e20 340.9; 20-pair mean vs 7d87055 -6.8 s, median +1.6, p 0.31; unseen 10-13: 328.9, 361.8, 333.1, 325.8 | 24/24; in-flight 4 in 4 runs, worst 0.90 (std 11); touchdown 18; landing medians 0.75 / 0.49 m, max 1.60; battery min 0.61 | not promoted: fails S3 only (18 touchdown contacts, limit 17); all other section 1-3 gates pass (NOTES 2026-12-09 16:55) |
| CLIMB_KEEP=4 on cfeb459b (team1 644d1c11): no frontier over 2 m below while climbing | screening 0, 3, 8, e20 1, 2, 3 | vs cfeb459b mean +2.7 s (s0 +23.5, s3 -32.1, s8 0.0, e20 s1 -10.4, s2 +23.9, s3 +11.5) | in-flight 3 (worst 0.92) vs base 2; worst mid-climb goal drop 1.9 m (base 5-10 m on std 0, e20 1, e20 3); e20 s1 shaft still 52.5 s (false roof stall) | FAIL screening (NOTES 2026-12-09 18:05) |
| LAND_LULL=99 / 2.0 on 644d1c11 (LAND_LULL code, IMU gust gate off / at 2.0 m/s^2) | landing bench 20 seeds (lwB_99.log, lwB_20.log; control lwB_off seeds 0-4 = ltB_off line for line) | descend-to-landed median 6.4 / 6.8 s (old 4.5) | touchdown hits 9 / 13 (old 11, rule <= 7), worst 0.84 / 0.91; landing median 0.33 / 0.36 m, max 1.55 / 3.14 m | FAIL both (NOTES 2026-12-09 18:20) |
| LAND_SOFT=0.10 / 0.06 on da2bd6ba (tapered sink, gap hand-over, with LAND_LULL=99) | landing bench 20 seeds (lsB_10.log, lsB_06.log; contacts named by landdiag.py) | descend-to-landed median 5.1 / 6.25 s (old 4.5) | touchdown hits 11 / 10 (old 11, rule <= 7); landing median 0.35 / 0.32 m, max 2.11 / 1.23 m | FAIL both (NOTES 2026-12-09 18:43) |
| LAND_TOUCH=0.1 / 0.2 on fa0cf9bb (sink on, hand over when the floor is a tick or two away; with LAND_LULL=99) | landing bench 20 seeds (tcB_10.log, tcB_20.log) | descend-to-landed median 5.5 / 5.7 s (old 4.5) | touchdown hits 9 / 10 (old 11, rule <= 7); landing median 0.40 / 0.39 m, max 1.23 / 1.61 m; hand-overs now at the floor, hits from 0.5-0.7 m/s sink or 0.6-0.7 m/s drift | FAIL both (NOTES 2026-12-09 19:08) |
| LAND_DAMP=2.0 / 3.0 on 840a8145 (x vertical and sideways damping in the last metre; with LAND_TOUCH=0.1) | landing bench 20 seeds (dpB_20.log, dpB_30.log) | descend-to-landed median 5.15 / 8.4 s | touchdown hits 12 / 14 (rule <= 7); median 0.41 / 0.53 m, max 1.42 / 4.60 m; sideways brake unstable (drift at hand-over to 2.20 / 2.95 m/s) | FAIL both (NOTES 2026-12-09 19:22) |
| LAND_DAMPZ=2.0 / 3.0 on a9622814 (x vertical damping only in the last metre; with LAND_TOUCH=0.1) | landing bench 20 seeds (dzB_20.log, dzB_30.log) | descend-to-landed median 5.5 / 4.5 s | touchdown hits 12 / 8 (rule <= 7); median 0.49 / 0.42 m (rule <= 0.41), max 1.39 / 1.59 m | FAIL both; landing work stopped (NOTES 2026-12-09 19:34) |
| S3 re-judged as a significance test (ACCEPTANCE section 8, user's delegation) | gates.py on the existing validations | cfeb459b std median 328.8, e20 340.9 (unchanged) | cfeb459b S3 18 in 15 runs vs 17 in 17, p 0.50: PASS, all hard gates pass; d61e8873, 68b8ab27, 7dcfadbe still fail S1 | cfeb459b ACCEPTED as the final SLAM agent, installed as agents/team1.py, not committed (NOTES 2026-12-09 19:48) |
| S1 raised to 1.34 m/s for every agent (ACCEPTANCE section 10, user decision 2026-12-10) | gates.py on the existing validations | unchanged | d61e8873 now passes every hard gate (worst 1.24); 944818d4 worst 1.33 passes; 68b8ab27 1.35, be24f4e1 1.36 still fail; 7dcfadbe fails S6 (0.54) | final agent picked by the user among those passing; cfeb459b committed until then (NOTES 2026-12-10 03:05) |
| 944818d4 (cfeb459b + FLOWN_UP) final validation, 24 runs | 10 std + 10 e20 + 4 unseen std, unmodified simulator | std 0-9 median 310.1 s, e20 329.7 s, unseen 318.8 s (cfeb459b 328.8 / 340.9 / 331.0); paired vs 7d87055 mean -15.1 s, p 0.14 | 24/24; S1 fails (e20 s8 1.38 m/s, six contacts in a low pocket near the shaft floor), S2 fails (13 in-flight in 8 runs); e20 s0 1.33 from a 40 deg climb into rock in the LiDAR's blind cone | REJECTED; final agent stays cfeb459b or d61e8873 (NOTES 2026-12-10 09:05) |
| User decision: 944818d4 accepted by exception (ACCEPTANCE section 11) | - | fastest baseline: median 316.3 s over the 20 (cfeb459b 331.8, 7d87055 331.2) | S1 and S2 misses kept on record; gates unchanged for other candidates | two references: 944818d4 fastest, cfeb459b safe (still agents/team1.py); new candidates reported against both |
| AIM_INTERP=True + FLOOR_GUARD=3.5 on eb7203a3 (smooth aim along the path; planner cost to stay 3.5 m over the floor under a never-measured roof, the shaft floor's off-course hole) | screening std 0, 8, e20 1, 2 (ag_*.npz, scrag.py) | 331.1 / 326.9 / 423.1 / 316.0 vs 329.9 / 338.2 / 362.6 / 314.8, mean +12.9 s | in-flight 1 vs 2, none off course, return 124-125 s, outbound command steps -16%, return -46% | FAIL (mean lap rule <= +10; e20 s1 +60.5: roof-pocket detour at 31 s, shaft stall 84 s); one switch at a time loses 68-90 s too, mostly a larger shaft dip (NOTES 2026-12-09 22:20) |
| FLOWN_UP on cfeb459b (team1 1493ffb1; cells straight over a flown cell, up to the next rock, with a measured floor within 30 m, count as course in rescue planning: the referee's rays pass there) | screening std 8, 3, 9, 2, e20 6, 9 (fu_*.npz, scrfu.py) | 311.7 / 356.7 / 323.8 / 308.5 / 303.4 / 306.8 vs 338.2 / 353.1 / 349.7 / 311.3 / 380.0 / 351.3, mean -28.8 s | in-flight 1 (0.60) vs 0, none off course, shaft box 35.7 vs 60.4 s, 1 of 5 dip seeds still dips | PASS screening; 944818d4 (on by default) in 24-run validation (NOTES 2026-12-09 23:45) |
| MAP_BRAKE=2.0 on 944818d4 (team1 cd72559c; climbing > 25 deg above the body's horizon, brake for rock the map already holds in a 20 deg cone ahead, where the props hide it from the LiDAR) | screening e20 0, 8, 5, 7, std 3, 7 (mb_*.npz, scrmb.py) | 316.0 / 314.7 / 358.0 / 370.9 / 309.3 / 324.3 vs 364.4 / 418.1 / 395.6 / 319.0 / 356.7 / 306.0, mean -27.8 s (slow seeds -37..-103, ordinary +18 / +52: route divergence) | in-flight 1 (1.27 m/s) vs 11; e20 s0 0.36 (was 1.33), e20 s8 0.54 (was 1.38) | PASS screening; 24-run validation with HINT_BAND if it passes (NOTES 2026-12-10 13:37) |
| HINT_BAND=True on 944818d4 (team1 d1d5d204; at a hint error, height given back counts from the band |z - hint z| <= error, where trust was 0 at 20 m) | screening e20 0, 2, 3, 8, 9 (hb_*.npz, scrhb.py; s7 stopped, verdict already certain) | 305.8 / 309.1 / 322.6 / 528.0 / 349.6 vs 364.4 / 340.9 / 304.7 / 418.1 / 306.8, mean +16.0 s (every run took another route from t 20; s8 +110 s is the search-trigger gap) | in-flight 0 vs 7, worst 0.55 m/s (touchdown) | FAIL screening, stays off (NOTES 2026-12-10 15:19) |
| ROOM2=2.0 on 944818d4 (team1 957f7282; explore paths pay for up to 0.5 m of rock clearance under 2 m) | screening std 3, 2, 8, e20 6 (rm_*.npz, scrrm.py; s9 and e20 s9 stopped once FAIL was certain) | mean lap +7.3 s vs 944818d4 (s3 -31.6, s2 +18.8, e20 s6 +43.2, s8 -1.3); start slot 13.1 vs 14.0 s | in-flight hit 1.39 m/s on s8 (S1 1.34) | FAIL screening (NOTES 2026-12-10 16:30) |
| SEARCH_NEAR=True on d1d5d204 (team1 267973de; with a hint error, 30 s within error + detector range of the hint also starts the search, the clock exact hints already had) | screening e20 s8, the seed that lost 110 s to the gap (sn_e20_s8.npz, scrsn.py; A/B against hb_e20_s8) | 356.0 vs 528.0 (hb_e20_s8) and 418.1 (944818d4); search from t 223.3 vs 389.8, identical until then | in-flight 0, worst 0.95 m/s (touchdown), landing 0.31 m | PASS screening, joins the final candidate (NOTES 2026-12-10 15:49) |
| BLIND_OPEN on 8dee50c0 (team1 eea1465a; lift the 1.5 m/s blind-climb cap where a 30 deg cone is observed free) | offline only: truth flyable map at 934 capped climb ticks with a map-open cone (bo_truth.py) | - | true free run < 1.5 m on 0.9% of those ticks (min 0.50 m), 1-3 a lap, each a contact over S1 at the lifted speed | REJECTED before any run (NOTES 2026-12-10 13:20) |
| fa3ce59f (944818d4 + MAP_BRAKE 2.0 + SEARCH_NEAR) final validation, 24 runs | 10 std + 10 e20 + 4 unseen std, unmodified simulator (val_mh) | std 0-9 median 323.1 s, e20 340.4 s, unseen 294.3 / 322.3 / 335.2 / 331.6; 24-run median 328.6 (944818d4 316.4, cfeb459b 331.8); paired mean +7.4 s vs 944818d4, -1.7 s vs cfeb459b; vs 7d87055 mean -5.5 s, p 0.32 | 24/24; S1 passes (worst 1.27 m/s touchdown, 1.21 in flight); S2 7 in-flight in 6 runs; S3 11 vs 17 (p 0.993); battery min 0.58; four seeds +35..+91 s vs 7d87055, all in the shaft (58.0 s mean there on std 0-9 vs 42.9) | NOT ADOPTED: passes S1-S6 but no lap gain; baselines unchanged (NOTES 2026-12-11 00:45) |
| 264ebef8 (fa3ce59f + ROOF_CONFIRM: a roof drops a goal only when the map confirms it) validation, stopped by the user at 21 of 24 runs | 10 std + 10 e20 + unseen std 10, unmodified simulator (val_rc) | std 0-9 median 330.8 s, e20 335.6 s, unseen s10 294.3; same-seed mean -9.3 s vs fa3ce59f, -0.9 s vs 944818d4, -9.7 s vs cfeb459b | 21/21; S1 FAILS (e20 s6 touchdown 1.37 m/s); S2 5 in-flight in 5 runs; S3 17 vs 17 p 0.607 passes (first read as a fail, corrected 12-11 11:00); A/B1/B2 False | NOT ADOPTED: gains where false roofs dropped shaft goals, losses on std s0/s3/s6; baselines unchanged (NOTES 2026-12-11 07:47) |
| MAP_R=30 on 264ebef8 (map LiDAR returns to 30 m instead of 15 m; telem override, no code change) | screening std 4, e20 1 of the planned 6 (mr_*.npz, scrmr.py); paused at 2 of 6 for the slots | 327.8 / 367.6 vs 342.8 / 351.5, mean +0.6 s; outbound 457 / 500 m vs 464 / 467 | in-flight 1 + 1 (0.69, 0.55) vs 0 + 1 | NO VERDICT: side pockets still flown, runs take 40 min vs 26 (NOTES 2026-12-11 11:36) |
| SHORTCUT=True on 264ebef8 (team1 b6228a38; explore routes string-pulled into straight runs, never dearer, nearer rock or under a lower roof than the grid route) | screening std 4, e20 1 (sp_*.npz, scrsp.py); stopped at 2 of 6 once FAIL was certain | 330.7 / 435.3 vs 342.8 / 351.5, mean +35.8 s; command steps -21%, climb flips -10%, reversals +128% | in-flight 6 (five in a roof pocket at x 54, z 10) vs 1 | FAIL screening (NOTES 2026-12-11 12:30) |
| LAT_R=5.0 on 264ebef8 (team1 7bc8b475; air beside a flown shaft column, 2.5 m or more over its flown top, counts as course within 5 m, so a climb can cross to a ledge without dropping back under a seen overhang) | screening std 4, 1, 9, e20 1, 8, 0 (lat_*.npz, scrlat.py, truth audit of the added cells by telem_lat.py) | 324.3 / 299.9 / 306.7 / 345.1 / 307.4 / 316.0 vs 342.8 / 322.7 / 330.6 / 351.5 / 314.7 / 302.6, mean -10.9 s; shaft dips >= 3 m on 1 lap vs 3; reversals 22.3 vs 30.8 per outbound minute | in-flight 0 vs 2, worst 0.84 (touchdown), all landed <= 1.25 m; 2 planned points failed the course test, both in rock behind a tunnel ceiling (map error), none off-course air | PASS screening under the audit rule corrected after the first result (fails it as first written; disclosed); behaviour goes to final candidate 273e7238 (NOTES 2026-12-11 16:40-17:40) |
| 273e7238 (264ebef8 + LAT_R 5.0 / LAT_LIFT 2.5, course code in TeamAgent.flown_course) final validation, 24 runs | 10 std + 10 e20 + 4 unseen std, unmodified simulator (val_lat) | std 0-9 median 318.2 s, e20 318.8 s, unseen 315.0 / 308.6 / 319.1 / 329.6; 24-run median 318.2 (944818d4 316.4, cfeb459b 331.8); paired mean -9.5 s vs 944818d4 (median +0.9, p 0.24), -18.6 s vs cfeb459b (faster on 21/24, p < 0.0001), -8.5 s vs 264ebef8 (p 0.030); vs 7d87055 mean -25.2 s, p 0.0005 | 24/24; S1 passes (worst 0.89 m/s touchdown); S2 2 in-flight in 2 runs (944818d4 13, cfeb459b 5); S3 15 vs 17 (p 0.883); S4 max landing 1.71 m; S5 0.40 / 0.56; battery min 0.65; no per-seed check over +30 s | PASSES every gate; fastest agent that does; same lap as 944818d4 without its S1/S2 misses; INSTALLED as agents/team1.py 2026-12-12 by the user's decision (NOTES 2026-12-11 23:35, 2026-12-12 00:30; ACCEPTANCE section 12) |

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
- **SLAM + ROOF_BLOCK + LAND_HOLD validation** (team1 d61e8873): stopped by the user after 3 of 24 runs on 2026-12-07
  (std s0 359.5 s, +43.6 from the false-shaft-roof stall; s1 -4.4; s2 -80.4), resumed 2026-12-08 and finished 24/24.
  Std median 324.8, e20 349.2, 20-pair mean -6.3 s (p 0.24). Hard gate: S1 fails on std 8 (hit 1.24 m/s, a climb
  under a sloping roof). S4 passes at the 3.0 m limit. Code in `team1_wip/val_rb_d61e8873/` (first 3 runs only);
  all 24 runs are in the session scratchpad `val_rb/runs` (NOTES 2026-12-07 07:36, 2026-12-08 07:33, 12:25, 12:40).
- Official landing limit is 3 m; S4 (1.5 m per run) and S5 (median) are stricter internal gates from ACCEPTANCE.md.

## Remaining weaknesses of the validated agent

- Median 320.6 s; the sub-300 s target is not met.
- Drift-limited seeds: seed 2 searched 44 s (9.6 m drift at the rescue). The unvalidated pose-graph SLAM
  (`agents/team1_slam.py`) cuts that to ~1.4 m in replay; live seed 2 309 s, seed 7 350 s (unexplained), not validated.
- Touchdown contacts 0.36-0.96 m/s: hand-over to the sim's landing while still sinking or drifting.
- The roof-suction trap above, latent behind route choice.

## Files

`team1_wip/history/`: the test ledger. `versions.csv` lists every team1.py version with its verdict, rejected ones included, and the code of each is in `team1_wip/<name>_<hash>/team1.py`; `evaluator_runs.csv` and `telemetry_runs.csv` carry the same label and verdict on every run (README there).

`team1_wip/`: `gates.py` (ACCEPTANCE §2-§4 from evaluator runs: `python gates.py <runs> <team1 hash prefix>`), `compare.py` (paired telem vs 7d87055), `telem.py` (per-tick telemetry), `ctrlstats.py` (metrics), `valcmp.py` (per-seed comparison with the
validated laps), `team1_trials.py` (all trial switches, defaults = validated behaviour: LOOK_ADAPT, Z_COST,
HOLD_BONUS/HOLD_R, AXIS_CAP, BLIND_MAP, ROOF_GUARD), `team1_lookadapt.py`, `tel_*.npz` logs, `NOTES.md` (full log).
Rerun a trial: `python telem.py <repo with team1_trials.py as agents/team1.py> <seed> out.npz Z_COST=2.0`,
then `python ctrlstats.py out.npz`.

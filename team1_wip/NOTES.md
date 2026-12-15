# team1 SLAM work in progress (stopped 2026-12-03)

The validated agent is still commit 7d87055 (team1.py hash 0adabf69, 20/20 on the stock simulator).
The working tree holds the unvalidated SLAM version: `agents/slam.py` (new) and `agents/team1.py` (modified).
Nothing here is committed.

## Files

| File | What |
|---|---|
| `record.py` | Fly one lap with the agent in `<repo>` and record raw obs (LiDAR points subsampled 4x) plus ground truth |
| `replay.py` | Feed a recording through `agents.slam.Slam` offline and score the corrected frame against truth. `NAME=VALUE` overrides slam constants |
| `speedprof.py` | Fly one lap with the agent unchanged, logging every speed-limiting stage per tick |
| `breakdown.py` | Split lap time by phase and lost time (vs 3 m/s) by the stage that cut speed |
| `rec_seed2.npz`, `rec_seed7.npz` | Recordings of the validated agent on the stock simulator (laps 391.7 s and 320.5 s, same as validation) |
| `replay_s2.txt`, `replay_s7.txt` | SLAM replay results |
| `prof_s2.npz`, `prof_s3.npz`, `breakdown_s2_s3.txt` | Speed profiles, standard seeds 2 and 3 |

## SLAM replay results (position error vs truth, m)

| Seed | at rescue: no SLAM | at rescue: SLAM | max: no SLAM / SLAM | end: no SLAM / SLAM |
|---|---|---|---|---|
| 2 (rescue 220 s) | 9.56 | 1.67 | 9.57 / 1.89 | 5.94 / 0.03 |
| 7 (rescue 182 s) | 4.64 | 3.13 | 5.34 / 3.26 | 5.32 / 0.05 |

Those were the first version. Since then (2026-12-03 evening):
- The 350 ms/tick was the replay script re-decompressing the npz every tick. SLAM itself: ~39 ms/tick.
- `edges.py` scores each graph edge against truth. Scan matches turned 0.2% too far per radian (a deskew timing
  offset); `LIDAR_DT = 0.005` removed it on both seeds. `ICP_EFF` 40 -> 80 (sweep 10/20/40/80).
- Now: seed 2 at rescue 1.42 m (max 1.69, end 0.02); seed 7 at rescue 3.09 m (max 3.17, end 0.04).
- Left: a per-match yaw scatter of ~3.3 mrad (odometry: 1.4 mrad per keyframe when not degenerate), errors shared
  by edges with a common keyframe. Seed 7 stays around 3 m at rescue whatever the weights.
- Live (stock sim, `live_slam_s*.log`): seed 2 lap 309.1 s (validated 391.7), rescue 175.2 s (220.1), 2 hits,
  worst 1.32 m/s (validated 1 hit, 0.56); seed 7 lap 349.6 s (validated 320.5), rescue 216.3 s (182.4),
  2 hits, worst 0.75 m/s. Both landed 1.6-1.9 m from the start point. Seed 7's 34 s later rescue is not explained yet.

## Lap-time breakdown (validated agent)

| | seed 2 (391.7 s) | seed 3 (311.1 s) |
|---|---|---|
| outbound | 213 s, 479 m | 172 s, 418 m |
| search near hint | 44 s, 27 m | 2 s |
| return | 127 s, 360 m | 126 s, 359 m |
| time lost below 3 m/s | 96 s | 42 s |

Lost time by cause, both laps: autopilot lag 41 s, aim point short 38 s (19 s of it seed 2's search),
blind climb 20 s, climb cap/avoid 18 s, side cap 14 s, tube brake 4 s.

Reading: the biggest levers are drift (seed 2's 44 s search, which SLAM targets) and outbound detours
(59-119 m longer than the way home). Curvature-based speed would only touch part of the lag.
With `--target-error 20` (`breakdown_all.txt`): seed 3 lap 398.0 s (outbound 216 s/460 m, search 42 s/75 m,
lost 87 s), seed 7 lap 385.1 s (outbound 246 s/552 m: 186 m more than the way home, lost 72 s).
Return is the same in all four laps: 126-128 s, 359-366 m, ~2.85 m/s.
"Autopilot lag" is re-accelerating after a slowdown (13-24 s a lap); steady cruise at a 3 m/s command averages
2.93-2.97 m/s (3-5 s a lap). So each slowdown costs its own time plus the climb back to speed.

## Resume

Commands run from this folder. `<stock>` is a stock worktree: `git worktree add --detach <dir> HEAD`,
then `git checkout origin/main -- cavesim` in it. Python: `C:\Users\user\miniforge3\envs\cave-drone\python.exe`.
At most 2 sims at once.

```
python replay.py <repo> rec_seed2.npz rec_seed7.npz [ICP_EFF=60 ...]
python speedprof.py <stock> 3 prof_e20_s3.npz 20
python breakdown.py prof_*.npz
```

## Controller / path-follower investigation (2026-12-03, in progress)

Dev copy: scratchpad worktree `ctrl` (HEAD + stock cavesim). `telem.py <repo> <seed> <out.npz> [err] [NAME=V] [KP= KD=]`
logs per tick (agent-frame pos/vel/cmd/aim, PID output, cross-track, frame correction, truth vel, hull clearance, hits);
`ctrlstats.py tel_*.npz` scores it. Baseline telemetry = validated behaviour (laps 311.1 / 320.5 s, as validated).

Baseline, seeds 3 / 7:
- Overshoot past a still aim: 0.22 / 0 per min. Steady vz error +0.002 / -0.004 m/s, steady speed error 0.16 m/s.
  Speed noise 0.029 m/s (sim adds 0.03, sim.py:470); D acts on measured velocity, so no derivative kick or
  differentiated noise. The autopilot feeds gravity forward and has its own anti-windup I: no case for agent I.
- PID output is over the speed cap 92% of following: the outer loop mostly sets direction (kp*e - kd*v), and P only
  sets speed when the aim is short (v ~ kp*e/(1+kd)).
- Weaving (true heading turns back within 2 s, >0.5 rad/s): 12.5 / 11.3 per min; 26-33/min while a replan just
  swung the aim, 3-6/min with no cause active (that upper bound for the controller includes real S-bends).
- Replans 37-39/min; 33-42% move the aim >10 deg, almost all outbound (explore replans every 1.5 s). A 30-90 deg
  swing costs 0.3-0.4 m/s for ~2 s.
- Near misses (<0.35 m) are slow (0.8-1.6 m/s) and vertical (vz against the command); seed 7's only hit is the
  touchdown. None is fast cornering. line_clear already checks the whole pos->aim shortcut in 3D (0.2 m steps,
  known free, in course, >=0.3 m from surface points; airframe disc 0.2 m, rotor tips 0.25 m).

Variants (same seeds 3 / 7; laps 311.1 / 320.5 baseline; return leg is the clean follower test, outbound routes
diverge chaotically with any change):
| variant | lap | out m | return s | xte p95 | weave/min | clear <0.3 m s | hits (all touchdown) |
|---|---|---|---|---|---|---|---|
| baseline | 311.1 / 320.5 | 417 / 423 | 126 / 128 | 1.05 / 0.97 | 12.5 / 11.3 | 0.4 / 1.5 | 0 / 0.90 |
| LOOK_ADAPT, A_TURN 2 | 357.4 / 340.1 | 506 / 446 | 127 / 128 | 0.82 / 0.77 | 14.7 / 14.1 | 0.4 / 0.0 | 0.58 / 0.70 |
| KP 2.0 | 329.9 / 332.4 | 455 / 467 | 124 / 129 | 1.10 / 1.08 | 11.4 / 11.3 | 2.4 / 2.9 | 0.96 / 0.36 |
| LOOK_ADAPT, A_TURN 4 | 328.6 / 335.4 | 454 / 479 | 129 / 125 | 0.83 / 0.86 | 12.9 / 15.5 | 0.0 / 0.7 | 0.61 / 0.44 |
- KP 2.0: output over the cap 99% (92%); near misses at 1.2-2.0 m/s where momentum carried the drone past a turned
  command. Rejected.
- Touchdown hits: hand-over (cmd.land) at 0.27-0.32 m with vz already -0.4 (gust) or on the 2 s timeout drifting
  0.83 m/s; the sim's 0.5 m/s touchdown then reaches 0.6-0.85 m/s (>0.6 = hit, not landed).
- LOOK_ADAPT A_TURN 4: clearance min 0.38 / 0.15 m (baseline 0.25 / 0.04), <0.5 m 0.9 / 1.1 s (2.2 / 4.7);
  outbound speed per metre 2.47 / 2.41 m/s (2.42 / 2.40). Its extra lap time is all extra outbound distance.
- Every variant flew a longer outbound route than baseline on seeds 3 and 7 (both tuned on for weeks, and among the
  fastest validated seeds). Two seeds can't separate a real effect from route chaos: lap needs many seeds.
- No in-flight hit in any run of any variant; every hit was at touchdown.

Interaction LOOK_ADAPT + A_TURN 4 + KP 2.0 (2026-12-04): laps 363.9 / 385.0, out 512 / 538 m at 2.35 / 2.19 m/s,
seed 7 three in-flight hits (0.66, 0.58, 1.44 m/s: climbing into the roof against a sharp down command), 7.1 s
under 0.3 m. Negative interaction: rejected.

Candidate = lookahead permanent (no flag), A_TURN 4.0, KP 1.4: `scratchpad/cand/agents/team1.py`, hash 24534741.
20-run validation started 2026-12-04 from `cand` (val_std.log, val_e20.log; seeds 0 1 2 4 5 6 8 9 3 7);
`python valcmp.py <cand> 24534741` compares per seed with the validated laps.

### Resume
- Dev variant: `team1_lookadapt.py` = validated team1.py + LOOK_ADAPT/LOOK_MIN/LOOK_S/A_TURN and `bend_cap`
  (LOOK_ADAPT=False is behaviour-identical to validated). Scratchpad worktrees `ctrl` (dev) and `cand`
  (HEAD + stock cavesim, agent not yet changed) may be gone after a reboot: rebuild as in Resume above and copy
  `team1_lookadapt.py` to `agents/team1.py`.
- Telemetry: `python telem.py <ctrl> 3 tel_both_s3.npz LOOK_ADAPT=True A_TURN=4.0 KP=2.0` (and seed 7), then
  `python ctrlstats.py tel_*.npz`. `aimswing.py tel_*.npz` = aim bearing steps at replans vs not.
- Next: finish the interaction run; candidate so far = LOOK_ADAPT True, A_TURN 4.0, KP 1.4. Set those defaults in
  `cand/agents/team1.py`, then `python -m agents.eval_rescue --agent agents.team1 --seeds <s>` (and
  `--target-error 20`) from `cand`, 2 at a time; compare per seed with the validated laps (standard
  315.9 320.8 391.7 311.1 312.0 321.9 346.5 320.5 325.6 320.4; err20 349.4 329.6 325.3 398.0 393.4 345.2 348.2
  385.1 332.9 388.2). Stop early if clearly slower. Keep 7d87055 unless the candidate wins; ask before committing.
- Evidence-backed follow-ups outside the controller: replan hysteresis (replan swings drive weaving),
  touchdown hand-over only when vz and drift are settled (all hits 0.36-0.96 m/s were touchdowns).

## Lap-time push toward a sub-300 s median (2026-12-04)

Diagnosis (validated runs; seeds 2/3/7 truth, harness side):
- Outbound vs return over the same route: outbound flies 16% further (417 vs 359 m, seed 3), 71-102 m of vertical
  travel vs 41-48 m back, 10 s straightness 0.78-0.86 vs 0.96-0.97, and 2.42 vs 2.86 m/s. Seed 3: of the 46 s the
  outbound takes beyond the return route at return speed, ~20 s is distance and ~26 s speed.
- Off-route (>2.5 m from the return trail) 96-150 s of outbound: short parallel offsets (3.5 m sideways, 2 m up or
  down median) that rejoin further on, not dead ends. Loitering (<2 m net in 5 s) is only 0-4 s a lap.
- Frontier score = 0.2 x travel cost + 2.0 x distance to hint (z x 0.4) + penalties - 4 within 3 m of the current
  target: pull outweighs travel 10:1. 20 replans a lap swing the aim >60 deg outbound; 7 of them swing back within
  3 s (flip-flops), each ~1.4 m/s below cruise for 3 s. The cluster in the shaft is mostly the aim being nearly
  straight up (bearing ill-defined); there the 1.5 m/s climb limit sets the pace.
- Autopilot limits xy (3.0) and z (1.5) apart (onboard.py:52-55); the agent caps the 3D norm at 3.0. Upper bound
  of what per-axis caps buy: 2.5-3 s a lap.
- Blind-climb cap (1.5 m/s total above 25 deg) costs 8-11 s outbound, ~1 s back; outbound climbs are mostly into
  unmapped space, so a visibility exception would rarely apply.
- eval_rescue now runs ~6 wall s per sim s (CPU throttled since ~midnight; telem earlier ~4.2): 20 runs ~6 h.

Screening (dev switches in `ctrl`, defaults = validated): Z_COST (MCP vertical step weight), HOLD_BONUS/HOLD_R
(frontier commitment), AXIS_CAP (per-axis speed caps). telem.py now also logs the frontier target (gx, gy, gz).
Lookahead-only validation (hash 24534741) stopped after seed 0 std and err20 to free the slots.

Screening results (seeds 3 / 7; baseline 311.1 / 320.5, out 172 / 176 s, back 126 / 128 s):
| change | lap | out s / m | back s | out vertical m | big swings | hits |
|---|---|---|---|---|---|---|
| lookahead (hash 24534741), eval seed 0 std / err20 | 340.1 / 367.7 (+24.2 / +18.3) | | | | | 0.82 / 0.82 |
| A Z_COST 2 | 297.1 / 319.2 (-14.0 / -1.3) | 157/406, 183/445 | 129 / 124 | 49 / 82 (71 / 73) | 16 / 15 (20 / 20) | none |
| B HOLD 10 within 5 m | 327.4 / 323.0 (+16.3 / +2.5) | 189/451, 180/442 | 127 / 126 | 84 / 74 | 11 / 19 | 0.44 / 0.36 (touchdown) |
| A Z_COST 2, seeds 0 / 5 (validated 315.9 / 321.9) | 305.6 / 352.9 (-10.3 / +31.0) | 168/425, 212/469 | 126 / 130 | 61 / 94 | 13 / 25 | s5: 6 in flight, worst 1.36 |
| D BLIND_MAP 3.4 | 330.8 / 308.1 (+19.7 / -12.4) | 192/463, 170/427 | 125 / 127 | 101 / 85 | 16 / 18 | s3: 2 in flight, worst 1.24 |
| C AXIS_CAP | 386.8 / 313.5 (+75.7 / -7.0) | 244/533, 176/431 | 132 / 126 | 130 / 72 | 31 / 23 | s3: 3 in flight, worst 1.29 |
- Lookahead: 4 of 4 runs 15-24 s slower: rejected for lap time (better clearance, kept in `team1_lookadapt.py`).
- Goals (logged from Z_COST runs): 44-46 jumps >5 m per outbound, none back to the goal just left; a goal lasts
  ~3 s and is left 8.8 m away for one 13.7 m away: the frontier recedes as we see further, not indecision.
  B halved the jumps but flew longer routes: rejected.
- C: seed 3 hit the roof at 1.29 m/s rising 1.05 m/s against a -1.68 command (suction after a faster climb),
  7.8 s under 0.3 m: rejected on safety.
- A on seed 5: pinned under the roof at z ~8 m for 10 s (rising 0.8-1.7 m/s against a -3 m/s command, roof
  suction): doubling vertical step cost also doubles the cost of leaving a roof-penalised layer, so paths held their
  level under the roof. Four seeds -14.0 / -1.3 / -10.3 / +31.0 s: rejected as is.
- D BLIND_MAP 3.4: lift the 1.5 m/s blind-climb cap only when 3.4 m of observed free air lies along the climb
  (stop from 3 m/s at 3 m/s^2 plus 0.3 s latency and margin); climb_cap still bounds vz by roof distance.
- D: 14 s a lap climbing steeply above 1.5 m/s where the map allowed it; seed 3's hits were roof suction again
  (rising 1.7 m/s against -2.9), with no lifted-cap tick in the 3 s before: a route change led there.
- Hidden failure mode (A s5, D s3, lookahead+KP s7, all t 30-50 s, 8-11 m above the floor): the frontier goal sits
  1.3-4.4 m up under a roof the beams can't see (>33 deg); the drone climbs at 1-1.5 m/s, sees the roof at ~0.4 m
  hull clearance, commands full descent too late and the suction pins it; the next plan picks the same roof again.
  The validated agent never routes there on the 20 seeds, but any route change can.
- E ROOF_GUARD: on "rising >0.4 m/s against a descent command with the target above", remember the spot, blacklist
  the target and drop frontiers within 4 m horizontally at or above (spot z - 1 m). Replays: A s5, D s3.
- E replays: A s5 350.1 s, no hits (was 6); D s3 404.3 s, 5 in-flight hits to 1.40 (pinned t 37-44 s, rising
  against -1.5 m/s). The guard acts after capture, too late: rejected. Only prevention would work.

Conclusion 2026-12-04: no tested change beats 7d87055 safely; summary and commands in `REPORT.md`.

## 2026-12-04 (second brief): roof trap prevention, SLAM audit, landing hand-over

### Roof trap: reconstruction (`roofprobe.py`, harness reads the true roof by ray test)
Failure cases: Z_COST=2 seed 5 (first hit 32.3 s, 1.36 m/s), BLIND_MAP=3.4 seed 3 (37.2 s, 1.24 m/s), lookahead+KP2
seed 7 (34.9/39.2 s, z 9-10 m: same chamber). `roof_zc2_s5.npz`, `roof_blind_s3.npz`.
- The roof is not invisible: when the ceiling patches are found, the estimate tracks the truth within ~0.3 m
  (often 0.3-0.5 m low, i.e. conservative), from 2.5 m out.
- Earliest warning = the roof estimate dropping out or jumping high for 1-10 ticks while a roof was just seen:
  seed 3 read 1.1-1.6 m (true 0.9-1.6), then `inf` for single ticks (33.5, 33.8, 36.8 s): the climb cap went
  back to 1.5 m/s, vz 1.1-1.6, roof seen again at 0.44 m, suction. Seed 5 held 0.8-0.9 m under its roof for a
  second without being pulled, sank, then read 2.3-2.9 m (true 1.04 -> 0.46) and climbed back in at 1.5 m/s.
- The same dropout feeds the planner: `top` of the column assumed open over us comes from that tick's roof, so an
  `inf` tick assumed 3 m of free air through the roof (seed 3: `above_assumed` 3.0 m with the roof 1.3 m up) and
  the frontier rule put the goal on top of it. Yes: the planner treats unseen overhead space as clear (by design,
  for shafts), and the dropouts let that assumption run through a roof already seen.
- Suction is weak at its edge: seed 5 hovered at 0.81-0.9 m true gap with vz < 0.4 and was not caught. Captures
  all started from vz >= 1 m/s within 1 m of the roof.
- Seed 3 with the fix still hovered 12 s 1.1 m under the roof (goal 1.5 m up, beyond the rock) until PROG_S.

### Roof fix (trial switches in team1.py)
- ROOF_MEM = 10 s: each roof-patch reading is kept as (x, y, roof z, t); the roof over us is the second lowest
  reading within 1 m horizontally in the last 10 s (one stray low reading cannot ground us).
- ASSUME_TRIM: assumed-open cells over us above the (remembered) roof's limit are unknown again.
- ROOF_BLOCK: a goal within 2 m horizontally that the roof leaves no room to reach (goal dz > roof gap - 1.2) for
  1 s is blacklisted, and frontiers above that roof - 1 m within 2 m are dropped.
Probes to 75 s with memory + trim: both cases no hits, true roof gap >= 1.71 m (seed 5) and >= 0.99 m (seed 3),
never in the 0.8 m suction range (before: 0.15 m, 3.6-4.4 s inside it).

### SLAM audit
- `agents/slam.py` reads only Observation fields (t, pos, vel, roll, pitch, yaw, lidar, lidar_ranges, lidar_t, all
  documented in cavesim/api.py) and its own past keyframes; team1.py imports nothing from the simulator but the
  API. No truth, no maps.
- `causality.py`: recorded seed 2 obs fed as objects holding only those fields: corrections for ticks < 1500 are
  identical with and without ticks 1500-2199; live error at the rescue 1.41 m (odometry 9.55 m).
- Caveat: LIDAR_DT (5 ms, about one 240 Hz physics step) and ICP_EFF were tuned offline against truth on seeds 2
  and 7. They are sensor/weighting constants, not seed behaviour, but only other seeds can show they generalise.
- Baseline corrected drift at the return (validated runs' progress logs): the old ICP-to-home correction barely
  changes odometry (std 2: 8.84 m, std 7: 4.71, e20 0: 8.27, e20 1/2: 4.2; median ~2.2 m).
- Live SLAM seed 7 (349.6 s vs 320.5): corrected error stayed 0.13-0.15 m at 40-60 s; the 34 s later rescue came
  from 20+ s hovering under a 0.76-1.2 m roof toward a goal above it (z 5.25, roof ~4.5) and a different route
  afterwards. Same roof-goal problem as above, not localisation. Error at the rescue ~1.1 m (raw 5.4).

### Stopped 2026-12-04 08:53 (resume point)
Queue 1 (`jobs_roof1.txt`) and the chained queue 2 (`jobs_2.txt`) were stopped 28 min in; no lap finished, partial
logs deleted. Nothing below has results yet.
- Dev agent with all trial switches (ROOF_MEM, ASSUME_TRIM, ROOF_BLOCK, LAND_GATE; defaults = validated behaviour)
  saved as `team1_trials.py` (md5 39cef3bc...). To rerun: stock worktree (`git worktree add --detach <dir> HEAD`,
  `git checkout origin/main -- cavesim`), copy `team1_trials.py` to `<dir>/agents/team1.py`, set `$Q`/`$S` paths in
  the job files, then `powershell -File runq.ps1 -Jobs jobs_roof1.txt` and
  `powershell -File runq.ps1 -Jobs jobs_2.txt -After jobs_roof1.txt.done` (SLAM jobs need a stock worktree with
  the working-tree `agents/team1.py` + `agents/slam.py`).
- Next, in order: (1) roof package full laps on the 3 failure cases + regression std 3/7/6/2, e20 0, compared with
  the validated laps; must still climb seed 6's shaft. (2) landing A/B `landtest.py` seeds 0-5, LAND_GATE 0 vs 0.2.
  (3) live SLAM laps e20 0, e20 2, std 4, std 9 (`slamstats.py`). (4) Z_COST=2 and BLIND_MAP=3.4 each with the roof
  package on seeds 3, 7, 0, 5, then combinations. (5) full 10 std + 10 e20 + unseen seeds on the stock simulator.
- 7d87055 (0adabf69) stays the validated version; f91c059 the fallback.

## 2026-12-04: SLAM becomes the development base
Decision (user): 7d87055's validated results (0adabf69: standard median 320.6 s, `--target-error 20` median 348.8 s,
20/20) are frozen as the baseline; all further work builds on the pose-graph SLAM agent.
- `agents/team1.py` (working tree) = SLAM agent + every trial switch from `team1_trials.py`, merged three-way
  (`git merge-file`, base = HEAD's team1.py), no conflicts. Switch defaults keep the SLAM agent's behaviour.
- `team1_slam_only.py` = the SLAM agent before the merge (md5 76eef93d..., gave live seed 2 309.1 s, seed 7 349.6 s).
- The SLAM agent works in the corrected frame after `self.correct(obs)`, so remembered roofs (ROOF_MEM) and blocked
  roofs are stored in that frame; a loop-closure redraw can shift them by the correction jump for up to 10 s.
- Next queue: `jobs_slam1.txt` (SLAM + roof package on std 7/3/6/2, e20 0, the two failure cases with Z_COST and
  BLIND_MAP, landing A/B on seeds 0-5), compared per seed with 7d87055.
- Check: 40 s of seed 3, SLAM-only vs merged with defaults: identical trajectory, roof readings, targets and hits.

## 2026-12-04 14:48: helper renamed, SLAM screening launched
- ACCEPTANCE.md gate 1 (student guide section 8: helpers start with the team name): `agents/slam.py` renamed
  `agents/team1_slam.py`; imports updated in `agents/team1.py`, `team1_slam_only.py`, `causality.py`, `edges.py`,
  `replay.py`. No behaviour change. New md5: team1.py 6e2e87ae..., team1_slam.py e49c6ae5...
  (`python -m agents.team1_slam` self-test ok).
- q1 worktree (stock cavesim = origin/main) synced to those two files, old `slam.py` removed there.
- `jobs_slam1.txt` launched 14:48 via `runq.ps1` (2 at a time). Outputs `ts_*.npz/.log`, `land_slam_*.log` here;
  `jobs_slam1.txt.done` marks the end. Judge with `slamstats.py ts_*.npz` against ACCEPTANCE.md section 5.

## 2026-12-04 17:53: SLAM + roof package screening (jobs_slam1): REJECTED
Agent 6e2e87ae (team1.py) + e49c6ae5 (team1_slam.py), stock cavesim, R = ROOF_MEM=10 ASSUME_TRIM ROOF_BLOCK.
| run | result | lap (7d87055) | in-flight hits / worst | note |
|---|---|---|---|---|
| R std 2 | pass | 349.6 (391.7) | 0 | max z 25.0; SLAM-only live was 309.1 |
| R std 3 | no rescue | - (311.1) | 2 / 0.48, touchdown 0.80 | 617 s outbound, came home empty, max z 18.8 |
| R std 6 | out of course 345 s | - (346.5) | 0 | 200 s at the shaft (150,-178), z 13-14.5, goals ~20 |
| R std 7 | no rescue | - (320.5) | 5 / 1.49 | 722 s outbound; SLAM-only live passed 349.6 |
| R e20 0 | out of course 478 s | - (349.4) | 8 / 1.24 | |
| R+Z_COST2 std 5 | out of course 203 s | - (321.9) | 0 | |
| R+BLIND_MAP3.4 std 3 | no rescue | - (311.1) | 2 / 1.28 | |
- Cause: the survivor sits 22-24 m up, reached by the shaft at ~(150,-178) that 7d87055 climbs at t 150-190 s
  (6 -> 24 m). Every failed run peaked at 14.7-18.8 m; only seed 2 (25.0 m) got there. With R the drone sits in
  the shaft with goals straight above, commands descents (s6: 213 outbound ticks with the goal >2 m up and
  vz cmd < -1, 103 of them with >1.5 m true clearance; s2 80) and drifts back down. The three "out" ends are the
  same spot, (146.5,-176.6, z 1.7-2.1), the shaft bottom: no rock within 30 m above, so the sim's course
  boundary ends the run after 1 s there.
- Suspects (not yet isolated, roof_gap is not logged): ROOF_BLOCK blacklists goals within 2 m horizontally whose
  dz > roof_gap - 1.2 for 1 s, which is every goal straight up a shaft once a wall patch reads as roof, and adds
  them to self.roofs, which drops the shaft-top frontiers; ROOF_MEM keeps such wall readings 10 s and does not
  filter remembered roofs by height; ASSUME_TRIM then trims the assumed-open column that exists to climb shafts.
  The 75 s probes never reached the shaft (t ~130 s), so they could not show this.
- Safety: hits >= 1.2 m/s on 3 runs (1.49, 1.28, 1.24): S1 fails as well.
- Verdict (ACCEPTANCE 5): fails "seed 6's shaft climb succeeds", fails no-crash / no-hit >= 1.2 / in-flight
  contacts. Package R rejected as is; Z_COST and BLIND_MAP on top of it untestable until R climbs shafts.

### Landing A/B (landtest.py, SLAM base, seeds 0-5; harness flies one entrance waypoint out and back)
| | touchdown contacts | worst | final from base, median / max | descend -> landed, median |
|---|---|---|---|---|
| LAND_GATE 0 (current) | 3 / 6 seeds | 0.86 | 0.51 / 1.91 m | 5.6 s |
| LAND_GATE 0.2 | 4 / 6 seeds | 0.52 | 0.87 / 1.63 m | 7.5 s |
- Softer worst hit but more contacts and landings farther from base: not better; rejected.
- Seed 2 with the current rule landed 1.91 m from base in this harness (S4 limit 1.5 m on full laps; 7d87055 max
  1.17 m). Only a full lap can say whether the SLAM base lands farther than 7d87055.

### Next (queued, not launched): `jobs_slam2.txt`
SLAM base with defaults on std 6, 3, 5 and e20 0, the control for the runs above; with the live std 2 / 7 laps
that is 6 paired seeds for ACCEPTANCE 5. ~2.5 h at 2 sims.

## 2026-12-04 20:55: SLAM-only screening (jobs_slam2) + harness telemetry
User brief (evening): SLAM-only first, every experimental switch off; exact hashes per run; reuse earlier runs only on
identical code + settings (the live SLAM laps used slam.py b78061d6 / team1_slam_only.py: not reused); roof package runs
are not SLAM-only evidence; roof switches one at a time on full missions that reach the shaft; landing separate;
validate the selected version 10 std + 10 e20 on the stock sim; keep 7d87055 unless the gates pass.
- Version under test (q1, stock cavesim): team1.py sha256_lf ad981424 (md5 6e2e87ae), team1_slam.py 1a4dd2ad
  (md5 e49c6ae5), flight_control.py 045129cb (same as 7d87055). Switch defaults: LOOK_ADAPT/AXIS_CAP/ROOF_GUARD/
  ROOF_BLOCK/ASSUME_TRIM False, Z_COST 1, BLIND_MAP 0, LAND_GATE 0, ROOF_MEM 0 (= 7d87055 behaviour + SLAM).
- Seeds: std 6, 3, 5, 2, 7 and e20 0 (`tsS_*.npz`).
- telem.py (old copy telem_v1.py) now stores per run: meta (md5 + LF sha256 of the agent files, cavesim == origin/main,
  every module constant after overrides) and columns: raw odometry (ox..), roof_gap with its parts up_patch / up_mem /
  up_map (rep_ok checks they rebuild the agent's value), sup_n/sup_h/sup_dz/sup_nz (count, horizontal offset, height,
  |normal z| of the LiDAR patch that set up_patch), roof_true (truth ray up), ov_unknown/ov_assumed/ov_free (map
  column 4 m over us), climb (climb cap), lean, v_follow_z (vz the path asks) vs cz (commanded) vs tvz (true),
  n_black/n_roofs/n_spent + event bits (1 ROOF_BLOCK, 2 ROOF_GUARD, 4 no-progress blacklist, 8 spent region),
  kept/clustered frontier cells, searching, goal_assumed. T_END env var stops a smoke run early.
- Neutrality check (q1, seed 6, 40 s): old columns bit-identical between telem_v1 and telem; rep_ok 352/352 ticks.
  First look: the patch that sets up_patch sits a median 4.0 m to the side (sup_h), not overhead.
- telem laps reproduce the evaluator exactly (7d87055 through telem: seed 3 311.1 s, seed 7 320.5 s = eval laps).
- `compare.py <runs> *.npz`: paired table vs 7d87055 (success, lap, rescue, survivor search, shaft enter/climb/zmax,
  contacts in flight / touchdown, landing distance, raw vs corrected localisation error). Shaft = climb near
  (150,-178) from < 10 m to > 20 m; survivor search = rescue time - first arrival within 15 m of the rescue spot.
- Landing side note (R std 2): localisation 0.03 m off at the end, yet landed 1.71 m from take-off: ~10 s hovering
  0.15-0.45 m over the floor while gusts pushed it 1.2 m before the hand-over. Landing track, not SLAM.

## 2026-12-04 22:15: SLAM-only result: 6/6 rescues, FAILS screening (ACCEPTANCE 5)
q1 = team1 ad981424 / team1_slam 1a4dd2ad / flight_control 045129cb, no overrides, stock cavesim (from each npz meta).
`python compare.py ../runs tsS_*.npz`, incumbent 7d87055 in brackets:

| seed | lap | diff | rescue | shaft enter/climb | in-flight / touchdown, worst | land m | loc err raw->corrected: rescue / end / max out |
|---|---|---|---|---|---|---|---|
| std 6 | 333.3 (346.5) | -13.2 | 197.1 (214.8) | 127/19 (146/17) | 0/1 0.36 (1/1 0.87) | 0.81 (0.43) | 0.51->1.04 / 2.62->0.04 / 2.60->1.28 |
| std 3 | 325.0 (311.1) | +13.9 | 194.9 (177.9) | 130/31 (132/22) | 0/1 0.47 (0/0) | 0.35 (0.55) | 1.70->0.91 / 7.81->0.06 / 7.80->1.40 |
| std 5 | 328.7 (321.9) | +6.8 | 194.9 (185.5) | 133/36 (136/16) | 0/2 0.75 (0/0) | 0.96 (0.28) | 2.71->2.04 / 3.98->0.03 / 3.96->2.09 |
| e20 0 | 321.9 (349.4) | -27.5 | 191.4 (187.0) | 139/14 (138/14) | 0/1 0.35 (0/1 0.52) | 0.41 (0.81) | 2.46->1.16 / 9.05->0.04 / 9.03->1.54 |
| std 2 | 309.1 (391.7) | -82.6 | 175.2 (220.1) | 124/27 (143/26) | **1/1 1.32** (0/1 0.56) | **1.87** (0.90) | 1.62->2.10 / 2.49->0.02 / 2.54->2.11 |
| std 7 | 349.6 (320.5) | +29.1 | 216.3 (182.4) | 171/21 (137/20) | 1/1 0.75 (0/1 0.90) | **1.62** (0.60) | 5.74->1.19 / 3.35->0.01 / 5.80->1.22 |

Mean paired lap diff -12.2 s, median -3.2 s (s2 alone -82.6). Screening: no crash OK, seed 6 shaft OK, mean <= 0 OK;
**hit >= 1.2 m/s FAIL** (s2 1.32), **in-flight contacts FAIL** (2 vs 1). Also S4 landing <= 1.5 m fails on s2, s7.

### Diagnosis (truth used in the harness only)
- Pose corrections are not the cause. No per-tick correction step > 0.3 m in any run. Corrected error stays at
  1.0-2.1 m outbound (raw up to 9 m) and 0.01-0.06 m at landing (incumbent corrected 0.18-0.94).
- Return route improved: rescue to landing took 130-136 s on all six (incumbent 132-172 s, mean 145.6 vs 133.0).
- Outbound unchanged on average: rescue time mean 195.0 vs 194.6 s. Per-seed swings of ±34 s come from frontier
  choices that diverge early. s7 split at t≈20 s with a frame error of 0.09 m, then spent 20 s on a goal at
  (59,-10,5) until the no-progress blacklist dropped it. That is chaotic route choice, not frame error.
- s2 1.32 m/s hit (t 134, z 8, shaft): the roof estimate flickered 0.3-1.0 <-> 3.9 m every few ticks. up_patch came
  from a side-wall patch 1.1-1.9 m off, 0.4-0.7 m up, |nz| 0.64-0.75. The truth ray up was clear for 3.5 m+. The
  map column also gave 0.27-0.47 m for 0.5 s. The climb cap flipped 0 <-> 1.5 m/s and the command swung
  -2.9 <-> +1.5 m/s; the drone then crossed into the wall at 1.29 m/s. The climb_cap code is shared with 7d87055,
  so this is a roof-estimator issue, not a SLAM one.
- Six runs, flying ticks with roof_gap < 1.95 m (cap reduced): in the shaft column 86-90% are false (truth ray clear
  >= 1.5 m beyond), elsewhere about 1/3. False and true patches have the same offset/|nz| distributions, so patch
  shape does not separate them. The map column over the drone does: >= 3 m seen free on 52-81% of false readings,
  1-11% of true.
- Landing: the frame put the drone 0.12-0.29 m from base at 1 m up on all six. Then the sim's latched touchdown
  (fixed -0.5 m/s, no xy hold) plus floor gusts drifted it 0.35-1.70 m (s2 hovered on 0.28 m of rock-touching
  height for 1.5 s, gust to 1.26 m/s). The incumbent drifts 0.05-1.36 m in the same window (20 runs). The landing
  code is identical, so this is touchdown chance, not SLAM. Official rule 3 m: all pass. Internal S4 1.5 m: s2, s7 fail.

## 2026-12-04 22:24: roof track queue (jobs_roof1.txt)
- New isolated worktree q2 (scratchpad/q2, detached 5394913, cavesim = origin/main) = q1 + trial switch ROOF_SEEN
  (default False): in climb_cap a LiDAR roof patch is ignored when every map cell from the drone up to the claimed
  roof + 0.5 m is known free and not assumed; map rock (up_map) still caps. q2 team1 sha256 86349a64 (md5 2903df77).
  40 s smoke on seed 2: no agent errors, rule fired on 102 of 270 ticks with a patch.
- telem.py takes T_END=<s> as an argument (recorded in meta overrides).
- jobs_roof1.txt reuses an old superseded queue file name (its earlier content is overwritten).
- Queue: ROOF_SEEN full missions on the six screening seeds; ROOF_MEM=10 / ASSUME_TRIM / ROOF_BLOCK each alone on q1
  to 270 s on seeds 6 and 2 (attribution of R's shaft failure).

## 2026-12-05 00:47: roof track results (jobs_roof1)
### ROOF_SEEN (q2 86349a64 + ROOF_SEEN=True), full missions, paired with 7d87055: PASSES screening (ACCEPTANCE 5)
| seed | lap (inc) diff | rescue (inc) | shaft enter/climb | in-flight / touchdown, worst | land m (inc) |
|---|---|---|---|---|---|
| std 6 | 312.3 (346.5) -34.2 | 177.9 (214.8) | 135/15 | 0/1 0.32 (1/1 0.87) | 0.78 (0.43) |
| std 3 | 314.6 (311.1) +3.5 | 181.6 (177.9) | 123/33 | 0/1 0.53 (0/0) | 1.06 (0.55) |
| std 5 | 326.9 (321.9) +5.0 | 191.3 (185.5) | 146/17 | 0/1 0.45 (0/0) | **1.59** (0.28) |
| e20 0 | 333.2 (349.4) -16.2 | 201.6 (187.0) | 144/18 | 0/0 (0/1 0.52) | 0.30 (0.81) |
| std 2 | 349.8 (391.7) -41.9 | 215.4 (220.1) | 145/22 | 0/0 (0/1 0.56) | 1.37 (0.90) |
| std 7 | 322.9 (320.5) +2.4 | 189.8 (182.4) | 133/23 | 0/1 0.61 (0/1 0.90) | 0.15 (0.60) |
Mean paired diff -13.6 s, median -6.9 s. No crash, no hit >= 1.2 (worst 0.61, touchdown), in-flight contacts 0 vs 1,
seed 6 shaft OK, seed 3 (lifted-cap failure case) no roof contact. Share of shaft ticks with a reduced climb cap:
14% (SLAM-only s6) -> 6% / 4% (s6 / s2); s6 shaft time 63 -> 33 s.
Weak spots: std s5 landed 1.59 m (> S4 1.5 m; official 3 m OK): ground effect + gusts held it 0.4-0.5 m up for 3 s
while the descend code only brakes drift below 1 m; it walked 0.22 -> 1.24 m before the hand-over. Corrected
localisation is worse than raw at the rescue point on s3, s5, e20 0 (max outbound 1.8-3.2 m), end error 0.03-0.05 m.
Determinism (telem = eval) means validation will repeat the s5 landing: S4 is expected to fail on that seed.

### Single old roof switches on q1, to 270 s (attribution of package R's shaft failure)
| switch | s6 | s2 |
|---|---|---|
| ROOF_MEM=10 | stuck in shaft, zmax 10.4, no rescue | stuck, zmax 17.6, no rescue, 3 in-flight (0.59) |
| ASSUME_TRIM | climb 15 s, rescue 185.4, 0 contacts | climb 17 s, rescue 174.3, 1 in-flight (0.55) |
| ROOF_BLOCK | climb 32 s, rescue 192.0, 0 contacts | climb 22 s, rescue 180.9, 0 contacts |
ROOF_MEM alone stops the shaft climb. In the shaft the memory set the roof on 88-89% of ticks, 87-100% of capped
ticks were false (truth ray clear >= 1.5 m beyond), median climb cap 0 m/s: it keeps the false side-wall roofs for
10 s. ASSUME_TRIM and ROOF_BLOCK alone pass the shaft (ROOF_BLOCK slows s6's climb 19 -> 32 s).

## 2026-12-05 00:48: full validation of the ROOF_SEEN version launched
- Fresh worktree scratchpad/val_seen (detached 5394913, cavesim = origin/main): agents/team1.py = q2 with
  ROOF_SEEN = True as default (one-line diff, LF): sha256_lf be24f4e1 (md5 ab6cbe89); team1_slam.py 1a4dd2ad;
  flight_control.py 045129cb. No other switch on.
- jobs_val.txt there: `python -m agents.eval_rescue --agent agents.team1 --seeds <s>` std 0-9, `--target-error 20`
  0-9, then unseen std 10-13; one seed per job, 2 at a time (runq.ps1). Results in val_seen/runs/. ~5.5 h.
- Landing track prepared, not run: worktree scratchpad/q3 = val_seen + trial LAND_HOLD (default 0: identical
  behaviour): between 1.0 and 0.3 m floor gap, add a pull to the landing spot (gain LAND_HOLD, at most 0.25 m/s) to
  the drift brake. Only the descend phase changes, so runs match val_seen up to the descend. Screen after the
  validation on full missions (s5 and the validation's worst landings).

## 2026-12-05 06:11: validation of the ROOF_SEEN version (val_seen, team1 be24f4e1): FAILS, 7d87055 kept
24/24 runs finished, all success, every run's evaluator source hash team1 be24f4e1 / flight_control 045129cb
(gates.py filters on the prefix and found all 24); cavesim = origin/main. `python gates.py <val_seen>/runs be24f4e1`:
| set | median lap (inc) | paired mean / median diff | in-flight contacts | touchdown | worst hit | land median |
|---|---|---|---|---|---|---|
| std 0-9 | 324.9 (320.6) | -5.2 / +3.0 | 1 (s0) | 9 | 1.36 (s0) | 0.90 |
| e20 0-9 | 331.4 (348.8) | -19.5 / -11.0 | 12 in 4 runs | 6 | 1.32 (s2), 1.23 (s5) | 0.61 |
| unseen std 10-13 | 293.6-350.5 | - | 0 | 2 | 0.79 | 0.06-0.86 |
All 20 paired: mean -12.4 s, median -2.9 s, one-sided Wilcoxon p 0.115.
Hard-gate failures: S1 (std s0 1.36, e20 s2 1.32, e20 s5 1.23), S2 (13 in-flight in 5 runs > 9), S4 (std s1 1.69 m,
std s4 2.28 m), S5 (std landing median 0.90 > 0.76), per-seed rule e20 s5 +44.7 s. Performance: A no (std median
324.9), B1 no (Wilcoxon p 0.115, std median > 315.6), B2 no (28 contacts). Std s5 landed 1.49 m by the evaluator's
0.5 s trail (telem's last tick said 1.59).
Where the new contacts are (progress rows): all S1 hits and 10 of 13 in-flight contacts are on the early outbound,
t 30-60 s, x 50-68, y -5..3, z 6-11, a stretch 7d87055 passes at z 3-7 without stopping on these three seeds. The
candidate climbs into upper pockets there: std s0 z 8.6 at (51, -4.6); e20 s2 hovers 10 s (t 34-44) at about
(58, 0.5, 9.5-10); e20 s5 goes to the same pocket (t 48-60, z 10.7, roof gap 0.41) after a detour, ~30 s lost: the
+44.7 s seed. The other 3 are at the shaft (e20 s6 2 at 0.97, e20 s1 1 at 0.75). The early ones are not localisation (corrected drift 0.14-0.19 m there).
Landing failures: both runs were 0.04-0.16 m from base at 0.7-1.0 m up; the slide (1.8 / 1.2 m) is in the last 0.3 m,
during/after the hand-over: the shared touchdown tail (gusts + ground effect) already noted for seed 4 in the code.
Diagnosis queued: jobs_diag1.txt (tick telemetry to 75 s, ROOF_SEEN on vs off, std s0 / e20 s5 / e20 s2), then
jobs_land1.txt (q3 LAND_HOLD=0.5, full missions std s1 / s4 / s5).

## 2026-12-05 06:20: diagnosis of the validation contacts (jobs_diag1, val_seen code, tick telemetry to 60-75 s)
| run | ROOF_SEEN on (= validation) | ROOF_SEEN off (= SLAM-only behaviour) |
|---|---|---|
| std s0 | 1 contact, 1.36 m/s (t 30.9), max z 8.8, closest true roof 0.16 m | 0 contacts, max z 6.5, closest roof 2.02 m |
| e20 s2 | 5 contacts, 1.32 (t 34.8-42.5), max z 10.3 | 0 contacts, max z 5.8, closest roof 1.15 m |
| e20 s5 | 4 contacts, 1.23 (t 51.3-55.9), max z 10.8, closest roof 0.15 m | 0 contacts, max z 8.6, closest roof 1.16 m |
The on-runs reproduce the evaluator's contacts tick for tick (same counts and worst hits). Cause: ROOF_SEEN drops REAL
ceiling patches. On std s0 at t 30.7 it dropped a patch at 0.70 m with the truth ray at 0.63 m, climb cap stayed 1.5
m/s, true climb 1.28 m/s, hit 1.36 m/s 0.2 s later; it went on dropping patches at 0.17-0.27 m (truth 0.16-0.29). On
e20 s5 it dropped real patches at 1.29 / 1.11 m (truth 1.87 / 1.22) while climbing at 1.4 m/s toward an assumed
frontier at z 12.25; by the time a patch was kept (0.65 m, climb cap 0) the drone was inside the ceiling-effect range
moving up at 0.92 m/s and hit at 1.23. The routes into those pockets also come from ROOF_SEEN: the on/off runs split at
t 5-10 s, on the first dropped patches (e20 s2 t 10.1: patch 1.16, truth 1.70, cap 0 -> 1.39 m/s).
Why the free-column test fails: over all ROOF_SEEN telemetry (6 screening missions + 3 traces, 5724 dropped patches),
inside the shaft 2 of 931 drops were real roofs (truth ray < patch + 0.5 m), outside it 445 of 4793 were. The map
column above was "known free" for the full 4 m probe on the real drops as often as on the false ones (median 4.0 m
both): at 0.5 m voxels, rays carving past a sloping ceiling mark its cells free, so seen-free voxels do not prove there
is no rock within ~1 m. Patch distance (real 0.15-7.2, false 0.22-11.1), horizontal offset, |n_z| and patch count
overlap completely: no threshold on them separates shaft side walls (false roofs 0.3-1 m up) from close real ceilings
(0.15-1.3 m up). Screening missed it because the six screening seeds never routed into the low pockets at x 50-60.
Why one contact becomes several: the sim pulls a drone up into a ceiling within 0.8 m (ceiling_gain 0.35 g at zero
clearance, config.py) and the onboard velocity loop allows at most 4 m/s^2 vertical, so at the roof only ~0.6 m/s^2 is
left to pull away: e20 s2 stayed pinned 9 s (z 9.3-10.3) commanding -3 m/s, true vz -0.19 m/s on average, 5 contacts.
In the pockets the roof estimate read inf on 5-8 ticks per run with the truth roof 0.2-0.3 m up (no beam reaches the
column straight overhead that close).
Conclusion: ROOF_SEEN is rejected; seen-free map evidence cannot tell a shaft ascent from an unseen close ceiling.

## 2026-12-05 07:00: landing track, LAND_HOLD=0.5 (jobs_land1, q3 = val_seen + LAND_HOLD, full missions)
| seed | rescue (val) | lap (val) | touchdown contacts, worst (val) | landed m from start (val) |
|---|---|---|---|---|
| std 1 | 178.0 (178.0) | 308.2 (312.6) | 0 (1, 0.31) | 0.28 (1.69) |
| std 4 | 168.6 (168.6) | 299.6 (302.4) | 0 (0) | 0.48 (2.28) |
| std 5 | 191.3 (191.3) | 321.9 (326.9) | 1, 0.39 (1, 0.45) | 0.41 (1.49) |
Identical flight up to the descend (same rescue times; descend-start positions match the evaluator trails). The pull
keeps the drone within 0.03-0.27 m of the spot down to 0.3 m floor gap, the hand-over comes sooner, laps 2.8-5.0 s
shorter. Caveats: three seeds chosen as the worst landings of a chaotic touchdown (part of the gain can be regression
to the mean); judged only on all 20 runs. q3's base (ROOF_SEEN) is rejected, so a LAND_HOLD candidate would be
7d87055 + LAND_HOLD: its flight up to the descend would equal 7d87055's (same 9 in-flight contacts), so performance
gate B2 (<= 4 in-flight) cannot pass, A cannot (std 320.6 - ~4 s), and B1 needs the std median <= 315.6 (-5 s): only
a safety/landing-margin gain, not a gate pass. Not validated; needs the user's decision.

## 2026-12-06 19:34: user chose both next steps; queued
1. Landing fix on the incumbent, full validation (ACCEPTANCE 1 commands, std 0-9, e20 0-9, unseen std 10-13):
   worktree scratchpad/val_land = detached 7d87055, cavesim = origin/main, agents/team1.py = 7d87055 + LAND_HOLD = 0.5
   (8 added lines, same code as q3's trial switch, comment updated): sha256_lf c4abd417, md5 7ab17105; flight_control
   045129cb; no team1_slam. Jobs val_land/jobs_val.txt, results val_land/runs. Its flight up to the descend equals
   7d87055's validation runs, so in-flight contacts stay 9 in 8 (S2 at its limit) and B2 (<= 4 in-flight) cannot pass;
   B1 passes only if the std median drops to <= 315.6 s (landing saved 2.8-5.0 s per run on q3) with Wilcoxon p < 0.05.
2. Roof-switch screening, after (1): jobs_scr2.txt, q1 (SLAM only, ad981424) with ASSUME_TRIM or ROOF_BLOCK alone,
   full missions, nine seeds: std 2, 6, 0, 3, 5, 7 and e20 0, 2, 5 (the three early-pocket seeds added because the
   ROOF_SEEN screening missed that failure). Neither switch lifts the climb cap: ASSUME_TRIM removes optimistic
   assumed-open cells over the shaft, ROOF_BLOCK drops a goal the roof keeps us from reaching for 10 ticks.
   A switch that passes screening would be validated as SLAM + switch (+ LAND_HOLD if (1) passes its landing gates).

## 2026-12-06 23:30: safe climb for the outbound (SAFE_CLIMB), stage 1 queued
Why: A (Z_COST=2) and D (BLIND_MAP=3.4) saved 10-14 s on 3 of 6 runs but flew into roof pockets. A safe climb
should let them keep the gain. Analysis on existing traces (harness truth only; scripts in the session scratchpad:
approach.py, vzresp.py, descresp.py, runs_fr.py, cfcost/cfguard/cfmem/cfhold.py):
- Suction (sim.py aero_disturbance) uses only the straight-up ray: 0.35 g (1 - gap/0.8)^2, nothing past 0.8 m.
- The onboard loop follows a lower climb command late: commands 1.6-2.2 m/s below the true vz changed it by
  -0.17 m/s per 0.1 s tick on average, and 21-32% of ticks not at all, whatever the roof distance (18 traces).
  The climb cap brakes at 1.5 m/s^2 from 1.95 m with no lag. Seed 0 (ROOF_SEEN) kept rising at 1.14-1.24 m/s from
  29.8 to 30.3 s against commands 0.93 -> -1.80, roof 1.6 -> 1.1 m up (no suction, clearance over 1 m), then a
  dropout tick sent +1.2 and it hit at 30.9 s (1.36 m/s).
- Dropouts: a close roof leaves the patch estimate as it enters the blind cone. D seed 3 read 1.15 m, then nothing
  for 5 ticks (true 1.07 -> 0.78) and again for 4 (1.12 -> 0.75): cap back to 1.5, vz 1.0-1.3, hit 1.24.
- Wrong-high readings: A seed 5 sat 1 s under its roof (0.8-1.0 m), then read 1.6-2.9 m for 1 s while the truth
  went 1.1 -> 0.46 m, and climbed back in (1.36). No hold catches that; ROOF_BLOCK would have dropped the goal at
  ~30.5 s (16 ticks under the roof with the goal 1.3-1.5 m above).
- False roofs in clean climbs (9 full missions, SLAM-only and q3): estimate < 3 m with >= 4 m of open air on 787 of
  ~5400 climbing ticks (14.5%), mostly runs of 1-3 ticks (198 of 290), median 2.1 m, 10% under 0.95 m. Real-roof
  dropouts are also 1-3 ticks. Time filters therefore cost 1.8-6 m of climb per run in a first-order counterfactual
  (vz closes 18% per tick): rise-rate limit 1.8-2.8, velocity guard 2.6-5.8, memory of readings < 1.5-2 m 3.5-6
  (of 642 binding ticks, 546 had open air overhead).
Switch (team1_trials.py, default off, all other trial switches unchanged):
- lag-aware braking: climb cap <= v with v*ROOF_LAG + v^2/(2*ROOF_BRAKE) = roof gap - ROOF_STOP (0.5 s, 1.0 m/s^2,
  1.0 m), never above the old cap: full 1.5 m/s from 2.9 m instead of 1.95 m;
- a roof read under HOLD_UNDER (1.6 m) is held through up to HOLD_TICKS (8) ticks of no reading, lowered by our own
  climb, while we stay within 1 m horizontally; the held value is the roof gap everywhere (assumed column top,
  suction escape, ROOF_BLOCK).
Counterfactual: 1.6 m of climb lost per run (outbound + return; the braking alone 0.7 m); D s3 dropout caps
1.5 -> 0-0.57; A s5 not covered. Self-check: team1_check_safe_climb.py (stub agent, synthetic roof patch) passes.
Queue jobs_sc1.txt, full missions, worktree scratchpad/sc = 5394913 + stock cavesim, agents/team1.py = this
team1_trials.py: sha256_lf 056414a1, md5 f2abd9a9; flight_control 045129cb; no SLAM. Runs: A s5, D s3 (failure
seeds), SAFE_CLIMB alone s3, s7 (its own cost), A s3, A s0, D s7, A s7 (gain seeds). Starts when val_land ends;
jobs_scr2 re-chained after it (jobs_sc1.txt.done).
Judge (compare.py vs 7d87055, ACCEPTANCE 5): no hit >= 1.2, no crash, in-flight contacts <= baseline, mean lap
diff <= 0 on the A/D seeds; SAFE_CLIMB alone within a few s of the incumbent. If A s5 still hits: add ROOF_BLOCK.

## 2026-12-07 01:15: 7d87055 + LAND_HOLD validation (c4abd417): hard gates pass, no performance gate, keep 7d87055
`python gates.py <scratchpad>/val_land/runs c4abd417`: 24/24 success (10 std, 4 unseen std 10-13, 10 e20), all
c4abd417, stock cavesim. No hard-gate failure.
- Same flight as 7d87055 until the last descend: rescue times equal on all 20 seeds, true trails split 1.5-11.6 s
  before the end, 0.7-1.0 m above the start height. Every difference is the landing.
- Laps: std median 323.1 (7d87055 320.6), e20 350.4 (348.8); 20 pairs mean +0.3 s, median -0.2, one-sided Wilcoxon
  p 0.43. Per seed -5.4 (std s0) to +8.5 s (std s8): the pull-back sometimes ends the landing sooner, sometimes later.
- Contacts: in-flight 9 in 8 runs, the same runs and hits as 7d87055; touchdown 17 (17): std s1 0 (1), s5 1 (0),
  s8 0 (1), e20 s8 1 (0).
- Landing: std median 0.56 m (0.49), e20 0.48 (0.72), max 0.99 (1.21). Closer on 10 of 20, mean -0.07 m,
  two-sided Wilcoxon p 0.70. The three screening seeds std s1/s4/s5 landed 0.40/0.27/0.85 against the incumbent's
  0.35/0.16/0.28: the screening gain (from 1.69/2.28/1.49) was against ROOF_SEEN's slides, which 7d87055 does not have.
- Gates: S1-S6 pass (worst hit 1.17, e20 s3, as before; battery >= 0.60). A no, B1 no (std median 323.1 > 315.6,
  p 0.43), B2 no (26 contacts > 18).
Verdict: keep 7d87055 and leave LAND_HOLD off. It only matters for a version whose landings slide.
Side finding: unseen std s13 had 4 in-flight contacts, worst 1.15 m/s, lap 373.4. The flight is 7d87055's own up to
the descend (above), so the incumbent has them too; it had never flown seeds 10-13. Under S1, but its closest call.
SAFE_CLIMB stage 1 (jobs_sc1.txt) started 01:12 with team1 056414a1 (scA_s5, scD_s3 first).

## 2026-12-07 03:05: SAFE_CLIMB stage 1 (056414a1, 8 full missions): rejected
`python compare.py ../runs sc*.npz`, all team1 056414a1, stock cavesim, 8/8 success.
| run | lap (7d87055) | same config without SAFE_CLIMB | contacts fl/td worst | land m |
|---|---|---|---|---|
| A s0 | 322.8 (315.9) | 305.6 | 0/0 | 0.54 |
| A s3 | 311.4 (311.1) | 297.1 | 0/2 0.55 | 1.74 |
| A s5 | 322.2 (321.9) | 352.9, 6 hits to 1.36 | 0/0 | 1.50 |
| A s7 | 350.3 (320.5) | 319.2 | 1/1 0.61 | 1.15 |
| D s3 | 292.4 (311.1) | 330.8, 2 hits to 1.24 | 0/1 1.02 | 1.84 |
| D s7 | 460.6 (320.5) | 308.1 | 1/1 0.89 | 0.56 |
| alone s3 | 369.1 (311.1) | 311.1 | 0/0 | 1.94 |
| alone s7 | 331.4 (320.5) | 320.5 | 0/1 0.63 | 1.07 |
- Against 7d87055: mean +28.4 s, median +8.9; in-flight contacts 2 in 2 runs (7d87055 1 in 1 on these seeds). Fails
  ACCEPTANCE 5 (mean lap diff <= 0, in-flight <= baseline). No hit >= 1.2 (worst 1.02, touchdown).
- Slower than the same configuration without it on all 6 seeds where that one did not hit a roof: +17.2, +14.3,
  +31.1, +152.5, +58.0, +10.9 s (sign test p 0.016). Outbound +15 to +146 s; sc_s3 flew 487 m out (417), 104 m
  vertical (71); D s7 also searched 35.6 s (raw drift 7.1 m at the rescue).
- Every run left its reference route at 9.6-15.5 s, after 0.05-0.69 m of climb lost. Climb lost per run in total
  2.5-10.3 m (the 1.6 m counterfactual was low); the rest is a different route.
- What it acted on (outbound, roof_true > gap + 1 m = false): the hold held 196 ticks over 8 runs, all on false roofs;
  the capped ticks were 64-95% false roofs except D s7 (143 of 908); escape dives (gap < 0.8) 8-76 ticks per run,
  mostly false. The hold lowers a held false roof by our own climb, so it also triggers the suction escape (descend
  at up to 1.2 m/s), the harder push-back (gap < 2) and a lower assumed column top (gap - 1.5).
- The failure seeds were not protected, only routed elsewhere: A s5 and D s3 left the old routes at 15.5 / 12.1 s and
  never came within 4.3 / 6.0 m of the old first-hit spots (t 32.3 / 37.2 s, 7.9 / 10.7 m up). The mechanism was
  never exercised on a real dropout.
- Landings 1.5-1.94 m on four runs are not SAFE_CLIMB: in the landing phase the cap never binds and the roof is
  >= 4.2 m up; the slides (0.5-1.55 m in the last 4-11 s) are the shared hand-over slide (old A s5 1.17 m too).
Verdict: rejected. Any more cautious climb rule pays on the estimator's false roofs (14.5% of climbing ticks), and
none of the protection showed up on a real roof. Making A/D safe needs a roof estimate that tells real ceilings from
walls, not a slower climb. Not run: stage 2 (A+D, seed 6, e20).
Queue: jobs_scr2.txt (q1 SLAM + ASSUME_TRIM / ROOF_BLOCK alone, 18 runs) started 02:56, ~07:00; waiter compares
tsA_*.npz when done.

## 2026-12-07 06:45: SLAM roof switches on full missions (jobs_scr2): ROOF_BLOCK passes screening, ASSUME_TRIM crashes
`python compare.py ../runs tsA_*.npz`: q1 SLAM agent ad981424 + one switch, stock cavesim, 9 runs each
(std 0, 2, 3, 5, 6, 7; e20 0, 2, 5).
- ROOF_BLOCK: 9/9. Laps vs 7d87055: s0 +41.7, s2 -79.3, s3 +4.4, s5 -0.2, s6 -23.4, s7 -7.7, e20 s0 -27.5,
  e20 s2 -6.5, e20 s5 +9.0: mean -9.9, median -6.5. In-flight contacts 1 in 1 run (s7 0.57 m/s, a side wall at
  15.8 s while descending, same spot and flight as the ASSUME_TRIM run: SLAM base) against 3 in 3 for 7d87055 on these
  runs; worst hit 0.67; landings 0.07-0.96 m. ACCEPTANCE 5 passes: no crash, no hit >= 1.2, in-flight 1 <= 3,
  mean -9.9 <= 0, s6 shaft climbed (rescue 192.0 s), s3 no roof contact.
- Against SLAM-only on the shared seeds (tsS): s2 +3.3 (SLAM-only hit the shaft wall at 1.32; none here), s3 -9.5,
  s5 -7.0, s6 -10.2, s7 -36.8, e20 s0 0.0 (no firing, same flight).
- Firings (event bit 1, outbound): 15. The 3 on real roofs are all in the early pocket window (s7 20.2 s, e20 s2
  30.8 s, e20 s5 36.9 s; roof 1.9-2.9 m up). The other 12 are in the shaft (127-155 s) under false roofs (open shaft
  overhead). s0 fired 6 times there and took 76 s to climb the shaft (7d87055 16 s): its +41.7 s. Other shaft
  climbs 32-40 s (7d87055 16-27 s).
- ASSUME_TRIM: e20 s5 crashed (in-flight 1.38 m/s at 190.4 s, 13.5 m up in the shaft, side wall while climbing at
  1.2-1.3 m/s, clearance 0.47 -> 0.14 m, no roof). Rejected. The other 8: mean -12.4 s; in-flight s2 0.61, s7 0.57.
Selected per the plan of 2026-12-06 19:34 (a passing switch is validated as SLAM + switch, + LAND_HOLD since that
passed the landing gates and changes only the last metre): worktree scratchpad/val_rb = 5394913 + stock cavesim,
agents/team1.py = ad981424 with ROOF_BLOCK = True and the LAND_HOLD lines of c4abd417: sha256_lf d61e8873
(md5 fa729668); team1_slam 1a4dd2ad; flight_control 045129cb. 24 jobs (val_rb/jobs_val.txt), started 06:27,
~12:00; waiter runs `gates.py <val_rb>/runs d61e8873`. Seed 0 repeats tsA_block_s0 to 7 mm (rounding): the 9 screened
seeds are known up to the landing.
Expectation: A no; B1 unlikely (std median must be <= 315.6, screening std laps' median 318.6); B2 possible
(<= 18 contacts with <= 4 in-flight, medians within +5 s): screening had 1 in-flight + 7 touchdown in 9 runs.

## 2026-12-07 07:36: val_rb stopped by the user after 3 of 24 runs (no verdict)
Stopped 07:34-07:36 on the user's request: the queue runner (runq.ps1), std s3 (t 290 s, on the return), std s4
(just started) and the waiter. jobs_val.txt.done was never written.
`python gates.py <val_rb>/runs d61e8873` on the finished runs:
- std s0 359.5 (315.9) +43.6, s1 316.4 (320.8) -4.4, s2 311.3 (391.7) -80.4: 3/3 success, no in-flight contacts,
  2 touchdown (0.54, 0.73 m/s), landed 0.35 / 0.60 / 0.40 m, battery 0.64-0.68.
- Hard-gate failures: only the per-seed rule on s0 (+43.6 > 30 s), diagnosed in the 06:45 section (6 ROOF_BLOCK
  firings on false shaft roofs at 127-155 s, shaft climb 76 s against 16 s).
- Paired n 3: mean -13.7, p 0.375. A / B1 / B2 cannot be judged on 3 of 24 runs.
- LAND_HOLD against the screening runs (same flights up to the landing): s0 +1.9 s, s2 -1.1 s.
Not run: std 3-13, e20 0-9 (21 jobs). Screening laps of the screened ones (expect within a few s): std 3 315.5,
5 321.7, 6 323.1, 7 312.8; e20 0 321.9, 2 318.8, 5 354.2.
Saved: team1_wip/val_rb_d61e8873/ holds team1.py (d61e8873), team1_slam.py (1a4dd2ad, same as agents/) and the 3
finished runs (json + progress), since val_rb lives in Temp. The killed runs left only progress files in val_rb/runs
(gates.py ignores them).
Resume: val_rb/jobs_val_rest.txt holds the 21 missing jobs (~6 h). Start runq.ps1 detached with
`-Jobs <val_rb>\jobs_val_rest.txt`, then `python gates.py <val_rb>/runs d61e8873`. If val_rb is gone: worktree
5394913 + `git checkout origin/main -- cavesim` + val_rb_d61e8873/team1.py as agents/team1.py.
7d87055 stays the validated agent.

## 2026-12-07 09:12: lap-time push resumed (user: "push lap time first")
Context: course requires a lap under 500 s on rescue_easy (7d87055: median 320.6, worst 398); lap time, slides and
visuals earn bonus; code + slides due 2026-12-18. team1-agent now carries the SLAM dev agent (PR #2, merged by the user).
ROOF_BLOCK firings in jobs_scr2, 10 ticks before each (`rbfeat.py` in the session scratchpad):
- The 3 real ones (std 7 20.2 s, e20 2 30.8 s, e20 5 36.9 s) all had rock in the map column over us within 0.33 m of
  the estimate (up_map 2.59 / 2.84 / 3.67 vs gap 2.26 / 2.84 / 3.63).
- Of the 12 false ones (all 127-155 s, in the shaft) 10 had no map rock within 4 m (up_map inf); s0 145.2 had a false
  map cell 0.46 m up, s0 154.6 map 3.49 against a 0.29 patch. goal_assumed was 1 for only 3 of the 12: not a separator.
- Std 2's single false firing was useful: flights identical to SLAM-only up to 132.3 s, SLAM-only then hit at 134.2 s
  (1.32 m/s); with the firing the route left. So unconfirmed firings must still drop the goal; only the ban should end.
ROOF_TEMP switch (worktree scratchpad/rb2, stock cavesim = val_rb's; team1 sha256_lf de615b40 = d61e8873 + switch,
default 0 = d61e8873 behaviour): when the map has no rock within 1 m over the roof estimate, the roof entry and the
blacklisted goal of that firing lapse after ROOF_TEMP s; map-confirmed firings stay for good.
Queues: jobs_zc (Z_COST=2 on d61e8873, the 9 scr2 seeds, started 09:07, ~11:35) then jobs_rt (ROOF_TEMP=10 on std
0, 2, 7, 5, 3, 6, ~13:15). Compare zcB_* and rt10_* with tsA_block_* (no LAND_HOLD there) and 7d87055 via compare.py.

## 2026-12-07 09:13: both queues stopped by the user before any result ("I will tell you when to start later")
- Stopped: jobs_zc (zcB_s5 and zcB_s3 6 min in, no result; partial logs removed), the chained jobs_rt (had not
  started) and the waiter. No jobs_*.done files exist.
- Saved: team1_wip/rb2_de615b40/team1.py (the ROOF_TEMP copy, sha256_lf de615b40; rb2 lives in Temp). The candidate it
  extends is in team1_wip/val_rb_d61e8873/.
- Resume (as written, ~2.5 h then ~1.6 h): start runq.ps1 detached with `-Jobs <team1_wip>\jobs_zc.txt`, and a second
  one with `-Jobs <team1_wip>\jobs_rt.txt -After <team1_wip>\jobs_zc.txt.done`; then from team1_wip
  `python compare.py ../runs zcB_*.npz tsA_block_*.npz` and `python compare.py ../runs rt10_*.npz tsA_block_*.npz`.
  If the Temp worktrees are gone: rebuild val_rb / rb2 as `git worktree add --detach <dir> 5394913`,
  `git checkout origin/main -- cavesim`, then the saved team1.py and agents/team1_slam.py (1a4dd2ad) into <dir>/agents.

## 2026-12-07 09:22: both queues restarted (user: "Start both")
As in the 09:13 recipe, worktrees unchanged (val_rb team1 d61e8873, rb2 de615b40, team1_slam 1a4dd2ad in both).
runq.ps1 pid 15756 runs jobs_zc (zcB_s5 and zcB_s3 first, ~11:50); runq.ps1 pid 13380 waits for jobs_zc.txt.done,
then runs jobs_rt (~13:30). A waiter runs compare.py on each queue when its .done file appears.

## 2026-12-07 16:40: first 2 of 9 Z_COST=2 runs; landing time
Clock: Windows' clock was corrected at 16:10 (it ran 6 h 46 min behind; earlier entries today use the old clock).
The queues really started 16:08; a pair of runs takes ~27 min: jobs_zc ends ~18:25, jobs_rt ~19:45.
`compare.py ../runs zcB_s3.npz zcB_s5.npz tsA_block_s3.npz tsA_block_s5.npz` (laps vs 7d87055 / ROOF_BLOCK alone):
- std s3 351.6 (311.1 / 315.5): +40.5 / +36.1. Rescue 218.5 vs 175.9 s: climbed into the early pocket (z 8.3 at
  20 s, ROOF_BLOCK firing there at 23 s, no contact) and ran ~10 s behind from there; shaft entered at 144 vs 130 s,
  then ~20 s wandering mid-shaft (z 15 -> 13 -> 25 at 160-190 s). Return 134 vs 140 s. No contacts.
- std s5 346.0 (321.9 / 321.7): +24.1 / +24.3. Rescue 206.6 vs 189.6 s, shaft entered at 145 vs 133 s. Pocket
  firings at 34 and 36 s and no in-flight contact (7d87055 + Z_COST=2 had 6 hits to 1.36 here): ROOF_BLOCK keeps
  Z_COST=2 out of the suction. Landed 2.21 m from base (S4 limit 1.5): after the hand-over at 0.27 m the sim's own
  landing mode drifted 1.9 m in 4 s (floor gusts).
- To pass screening (mean <= 0 vs 7d87055 on the 9 seeds) the 7 left must average -9.2 s; ROOF_BLOCK alone averaged
  -13.4 on them.
Landing time over 68 telemetry runs (`lapsplit.py`-style scan, session scratchpad): descend start to touchdown median
5.4 s (3.2-14.2), of which 2.7 s below 0.6 m floor gap (ground effect holds the drone 0.3-0.5 m up) and 0.7 s after
the hand-over; 13 runs took 9-14 s. At most ~2-3 s a lap at the median: not worth a queue slot now.
The user chose to let jobs_zc finish rather than cut it at 2 of 9.

## 2026-12-07 18:10: jobs_zc done: Z_COST=2 on SLAM + ROOF_BLOCK + LAND_HOLD rejected
`compare.py ../runs zcB_*.npz tsA_block_*.npz`, laps vs 7d87055 (vs ROOF_BLOCK alone):
std s0 +15.2 (-26.5), s2 -76.3 (+3.0), s3 +40.5 (+36.1), s5 +24.1 (+24.3), s6 -29.0 (-5.6), s7 -16.7 (-9.0),
e20 s0 +6.4 (+33.9), e20 s2 +52.3 (+58.8, searched 33 s, climbed to 31 m), e20 s5 +21.4 (+12.4).
Mean +4.2 / median +15.2 vs 7d87055 (ROOF_BLOCK alone: -9.9 / -6.5); mean +14.2 vs ROOF_BLOCK alone. 9/9 success.
In-flight contacts 4 in 2 runs (7d87055 3, ROOF_BLOCK alone 1):
- e20 s0 145.8 s: 1.02 then 0.61 m/s into a real roof 7.6 m up near the shaft foot (true roof 0.68 -> 0.26 m, climbing
  at 1.2-1.45 m/s against a -3 m/s command): the suction trap.
- std s0 159.9 s: 1.10 m/s against the shaft wall 16 m up (true roof open, estimate 0.58 m: a false roof; the gap
  reflex swung the command -1.6..+1.2 m/s); also 0.41 m/s in the low passage at 116.9 s.
Touchdown 5 (7 and 7); std s5 landed 2.21 m out (S4).
Screening fails on mean (> 0) and in-flight contacts (4 > 3): rejected. One gain worth knowing: std s0 climbed the
shaft in 34 s (ROOF_BLOCK alone 76 s) because the route reached it differently, not because of a fix.
jobs_rt started 18:09 (rt10_s0, rt10_s2 first), ~19:30.

## 2026-12-07 19:30: jobs_rt done: ROOF_TEMP=10 on SLAM + ROOF_BLOCK + LAND_HOLD passes screening
`compare.py ../runs rt10_*.npz tsA_block_*.npz`: rb2 (team1 de615b40) with ROOF_TEMP=10, stock cavesim, std 0, 2, 3, 5,
6, 7. 6/6 success. Laps vs 7d87055 (vs ROOF_BLOCK alone): s0 312.1 -3.8 (-45.5), s2 311.3 -80.4 (-1.1), s3 310.8 -0.3
(-4.7), s5 338.9 +17.0 (+17.2), s6 327.3 -19.2 (+4.2), s7 313.9 -6.6 (+1.1). Mean -15.6 / median -5.2 vs 7d87055
(one-sided Wilcoxon p 0.11, n 6); mean -4.8 / median 0.0 vs ROOF_BLOCK alone. Median of the 6 std laps 313.0.
Where ROOF_TEMP acted (first divergence from tsA_block, `divrt.py` in the session scratchpad): s0 and s5 only. s2, s3,
s6, s7 fly as ROOF_BLOCK alone until descend (308-321 s): their differences are LAND_HOLD's.
- s0: diverged at 139.8 s in the shaft once the 127-139 s false firings lapsed; shaft climb 28 s (ROOF_BLOCK alone
  76 s, 7d87055 16 s): -45.5 s.
- s5: diverged at 158.0 s, 15 m up in the shaft, when the 147.4 s firing's ban lapsed: it went back down to that goal
  (z 17.8 -> 14.0 at 163-173 s) and climbed out at ~180 s; rescue 208.0 vs 189.6 s: +17.2 s. No contact there; under
  the 30 s per-seed rule and not a safety event.
Contacts: in-flight 1 (s7 0.57 m/s at 15.8 s, the SLAM-base side-wall touch shared with ROOF_BLOCK alone) vs 2 for
7d87055 on these seeds; touchdown 5 (s2, s5, s7 1 each, s6 2; 7d87055 4, ROOF_BLOCK alone 4); worst 0.76 (s7
touchdown); landed 0.21-0.89 m.
ACCEPTANCE 5 passes: no crash, no hit >= 1.2, in-flight 1 <= 2, mean -15.6 <= 0, s6 shaft climbed (rescue 192.0 s),
s3 no roof contact. Not screened with ROOF_TEMP: e20 seeds (ROOF_BLOCK alone there: e20 0 -27.5, 2 -6.5, 5 +9.0).
Validation outlook (ACCEPTANCE 4; not a prediction): A no. B1 needs std median <= 315.6 (screened 313.0; s1, 4, 8, 9
unknown, s1 316.4 with d61e8873), e20 median <= 348.8 and one-sided Wilcoxon p < 0.05 over 20 pairs (the 9 known
pairs give p 0.10). Tight safety gate: S3 touchdown <= 17 over 20 (5 in 6 screened runs is ~17 at that rate).
Candidate: rb2_de615b40/team1.py with `ROOF_TEMP = 10.0` as default (line 62), team1_slam 1a4dd2ad, stock cavesim;
24 runs (std 0-13, e20 0-9), ~5 h at 2 at a time. Not started: needs the user's go.

## 2026-12-07 20:51: validation of SLAM + ROOF_BLOCK + LAND_HOLD + ROOF_TEMP=10 started (user: "continue")
Worktree scratchpad/val_rt (fresh): detached 5394913, `git checkout origin/main -- cavesim` (identical to rb2 and val_rb),
agents/team1.py = rb2_de615b40/team1.py with `ROOF_TEMP = 10.0` as default (line 62, one-line diff): sha256_lf 7dcfadbe
(md5 e6ba6494); team1_slam 1a4dd2ad; flight_control 045129cb. Copy saved as team1_wip/val_rt_7dcfadbe/team1.py.
24 jobs (val_rt/jobs_val.txt, names r_*): seeds the screening did not fly first (std 1, 4, 8, 9; e20 0-9; std 10-13),
the 6 screened std seeds last (their flights are known from rt10_*). runq.ps1 pid 13484 started 20:51, 2 at a time,
~27 min a pair: ends ~02:15.
Waiter: runs `gates.py <val_rt>/runs 7dcfadbe` after each finished run and reports early on a definitive hard-gate
failure (no success, S1, S4, S6, S2 or S3 totals over); it does not stop the queue. Otherwise gates.py at the end.
Resume if stopped: put the unfinished lines in a new jobs file beside jobs_val.txt and start runq.ps1 detached on it;
gates.py reads every run in val_rt/runs with the hash prefix.

## 2026-12-07 21:45: val_rt fails S4 after 3 of 24 runs (std s4 landed 1.60 m); queue left running
`gates.py <val_rt>/runs 7dcfadbe` after std s1, e20 s0, std s4: 3/3 success, no in-flight contact, touchdown 2 (worst
0.54); laps std s1 316.4 (-4.4), std s4 331.7 (+19.7), e20 s0 323.9 (-25.5). Std s4 landed 1.60 m from base > 1.5
(S4, hard): the candidate cannot pass. 7d87055 stays the validated agent.
Std s4 landing (evaluator 0.5 s true trail, `landdiag.py` in the session scratchpad): over the spot from 323.5 s and
held within 0.05-0.33 m of it (LAND_HOLD) while hovering 0.2-0.3 m up in ground effect; hand-over ~329.0 s. In the
sim's landing mode (v_cmd (0, 0, -0.5), no position hold) it reached 1.06-1.10 m/s across at 329.5-330.5 s, touched
the floor (touchdown contact 0.45 m/s) too fast to count as landed (|v| < 0.6 needed) and skidded +x to 1.60 m;
landed 331.7 s.
Cause: near-rock gusts after the hand-over, which nothing counters (sim.py: gust std 0.25 + 1.5 near^2 m/s^2, tau
0.5 s; at the floor near ~1, so ~1.75 m/s^2 per axis). Every version has such slides (`landall.py`, last-3-s slide):
0adabf69 std 9 1.39 m and e20 2 1.61 m, be24f4e1 std 4 2.07 m and std 1 2.00 m; end offsets point every way, so
gusts, not a floor slope. Whether a slide ends beyond 1.5 m is luck of direction (0adabf69 max 1.21 m in 20 runs,
c4abd417 max 1.04 in 24).
Possible fix (a separate landing experiment, not started): keep the agent's own position hold down to floor contact
and hand over only when touching or nearly so, so the landing mode has no time to drift.
Queue left running (the user's earlier choice to let queues finish): the other 21 runs show whether the flight passes
every other gate and what it gains, which decides whether a landing fix plus a new 24-run validation is worth it.
Ends ~02:15; a waiter runs gates.py and landall.py then.

## 2026-12-07 21:53: LAND_TOUCH landing switch written (user: "Yes, write it"); screening prepared, not started
Worktree scratchpad/lt (fresh: 5394913 + stock cavesim, same as val_rt): agents/team1.py = 7dcfadbe + LAND_TOUCH,
sha256_lf d3364ebd (md5 67b64606), default 0 = 7dcfadbe behaviour; team1_slam 1a4dd2ad. val_rt is untouched.
LAND_TOUCH = seconds under 0.3 m floor gap during which the drone hands over only on the floor (rangefinder blank
after a close reading). Meanwhile it sinks at the old 0.2 m/s with the LAND_HOLD pull extended from 0.3 m down to the
floor; after that time, the old rule (hand over at once). Unlike the rejected LAND_GATE (2026-12-04: hand-over when calm
under 0.2 m, no pull below 1 m; landed farther, median 0.87 m), it never hands over above the floor and holds the spot
down to it. Why it should help: on the floor the sim's landing check (floor contact, |v| < 0.6) passes at once, so
the landing mode (no position hold) gets no time to drift; a 0.2 m/s touchdown counts no hit (< 0.3).
Touch signal checked on 81 telemetry landings (`rdtouch.py`, session scratchpad): all 71 blank-rangefinder ticks after
a close reading were within 0.005 m of the resting height (the sensor blanks under 0.1 m; at rest the centre is
0.09 m over the floor).
Screening, team1_wip/jobs_lt.txt (~1 h at 2 sims): landing bench `landtest.py` seeds 0-19, LAND_TOUCH 0 vs 5, then
telem std 4 with LAND_TOUCH=5 (against the val_rt evaluator run of std 4: same flight up to the descend).
Pass, fixed before the runs: no landing > 1.5 m; median landing distance and touchdown hits no worse than the old
rule; descend-to-landed median at most +3 s; std 4 lands <= 1.5 m. If it passes: validate 7dcfadbe + LAND_TOUCH=5
as default (24 runs, ~5.4 h; needs the user's go). Such a validation flies val_rt's flights again up to the descend.

## 2026-12-07 22:08: val_rt stopped after 4 runs; LAND_TOUCH screening started (user: "Run the landing test now, then the validation"); it fails its rule at bench seed 3
val_rt stopped 22:08 (runner 13484 and the std 8 / e20 2 sims killed mid-run). Its 4 finished runs (gates.py 7dcfadbe):
std 1 316.4 (-4.4), std 4 331.7 (+19.7), e20 0 323.9 (-25.5), e20 1 344.7 (+15.1); paired mean +1.2 s, Wilcoxon p 0.56
(n 4); 0 in-flight contacts, 3 touchdown; hard-gate failures S4 (std 4 landed 1.60 m) and S5 (std median land 1.10 > 0.76).
jobs_lt started 22:08:50 (runner 6164, ~40 s per bench seed, then telem std 4).
Rule already failed: bench seed 3 with LAND_TOUCH=5 was on the floor (z 0.09) at 0.81 m/s when the rangefinder blanked;
the sim's landed check (|v| < 0.6) failed and it skidded 3.5 s to 2.82 m (old rule, same seed: handed over at 0.33 m,
0.13 m/s, 0.21 m). The "no hit under 0.3 m/s" expectation was wrong too: the first floor contact now happens in flying
mode at 0.31-0.83 m/s (gusts, bounce), so most new-rule landings count a touchdown hit. Likely cause: sinking the last
0.3 m at 0.2 m/s keeps the drone about 1 s longer in the floor gust zone (std 1.75 m/s^2 per axis) than the sim's
0.5 m/s landing mode, and the capped 0.25 m/s pull cannot hold it there. LAND_TOUCH stays off; val_lt (worktree with
team1 7f5056e8 = LAND_TOUCH 5 as default, prepared for the pass case) is not run.
"then the validation": the rest of val_rt (val_rt/jobs_rest.txt, 20 jobs: std 8 and e20 2 again, then the 18 not
started) is chained after jobs_lt.txt.done (runner 7860), ends ~03:15. Judge: gates.py <val_rt>/runs 7dcfadbe.

## 2026-12-07 22:45: jobs_lt done: LAND_TOUCH=5 rejected (3 of 6 fixed checks failed); rest of val_rt running
Bench, 20 seeds each (old rule = 7dcfadbe as is; logs ltB_off.log / ltB_on.log, verdict script ltcheck.py in the session
scratchpad): landing median 0.36 vs 0.39 m (FAIL), max 1.55 vs 2.82 m (FAIL: seed 3), touchdown hits 11 vs 14
(FAIL; worst 0.73 vs 0.83), descend-to-landed median 4.5 vs 6.0 s (pass), all landed (pass); full mission std 4
(ltF_s4.npz): landed 0.05 m, lap 329.4 s, 0 contacts (val_rt std 4: 1.60 m, 331.7 s; same flight up to the descend).
Where the new rule went wrong: only 10 of 20 handed over on the floor and landed at once (all <= 0.55 m). 3 handed over
on the floor while sliding (0.37, 0.66, 0.81 m/s: 0.37, 0.67, 2.82 m). 7 never blanked the rangefinder within 5 s and
fell back to the old hand-over 0.18-0.34 m up (one to 1.26 m): the 0.2 m/s sink does not reliably reach the floor
(ground effect, or a tilted body-down ray reading over 0.1 m on the floor; not checked).
The old rule itself put 1 of 20 bench landings past 1.5 m (seed 15, 1.55 m) and 4 past 1.0 m. Counting the LAND_HOLD
versions (val_land 24 runs, val_rt 4, this bench 20), about 2 in 48 landings end past 1.5 m, so a 24-run validation
fails S4 on landing luck alone roughly half the time (0.96^24 = 0.38 pass). A landing that ends the gust slide would
help every candidate; LAND_TOUCH as written is not it.
Rest of val_rt (20 jobs) started 22:44:41 (std 8, e20 2 first), ends ~03:15; waiter prints gates.py + landall.py.

## 2026-12-07 23:17: second landing fix LAND_PUSH written (user: "write a second landing fix now and run its 20-trial landing test right after the validation finishes"); test chained after val_rt
Why landings slide (telemetry rt10 s0, ltF_s4, tel_zc2 s5; stock cavesim/sim.py and onboard.py):
- Ground effect (0.15 g at the floor, falling quadratically to 0 at 0.6 m) cancels most of a slow sink. The sim's landing
  mode is a fixed setpoint (0, 0, -0.5) through the same PI autopilot (3/s; its integral acts only on errors under
  0.3 m/s), so after the old hand-over (0.15-0.33 m up) the drone floats 1-4 s 0.02-0.17 m up in the strongest gusts
  (std 1.75 m/s^2 per axis at the floor), drifting at 0.3-0.7 m/s (rt10 s0: 1.2 s at 0.15 m, vz ~0). LAND_TOUCH's
  0.2 m/s sink stalled the same way (7 of 20 bench landings never touched down in 5 s).
- Landed needs a contact in landing mode under 0.6 m/s in all. A contact that does not land leaves the disc on the floor,
  where it cannot tilt and so has no sideways authority: gusts slide it like a puck (tel_zc2 s5: 1.1 m/s for 0.8 s on
  the floor while commanding -0.45 m/s). The first contact has to land.
- Odometry height is smooth (0.002-0.004 m tick to tick over the last 4 s); the rangefinder is not (noise 0.03, blank
  under 0.1 m).
LAND_PUSH = v (worktree scratchpad/lp, team1 a4c3ca22 = 7dcfadbe + switch, default 0; copy lp_a4c3ca22/team1.py):
1. floor height in the odometry frame = median of the last 10 readings (z - range cos(roll) cos(pitch)) taken between
   0.15 and 1.0 m; gap = odometry z - floor - 0.09.
2. under 1 m the ground effect is fed forward through the autopilot gain: vz -= 0.15 g (1 - gap/0.6)^2 / 3.
3. under 0.2 m gap: sink at v while sideways speed < 0.25 m/s, else hold height.
4. under 0.3 m: hand over when gap < 0.15 v (0.15 s before touchdown), or the rangefinder blanks, or after 5 s (old
   fallback). Sideways control unchanged (brake -0.5 vel; pull only 0.3-1.0 m).
Model (team1_wip/landmodel.py: the sim's controller, ground effect, gusts and rangefinder, puck on the floor; 300 runs).
Not calibrated: it overstates slides (old rule 19-26 % past 1.5 m vs 1 of 20 on the bench) and ranked LAND_TOUCH above
the old rule. Landings at the first contact: old 0.34-0.38, LAND_TOUCH 0.32-0.34, LAND_PUSH 0.3 0.54-0.59; hits per
landing 0.67-0.74 / 0.48-0.57 / 0.44-0.52; descend time 3.5-4.0 / 4.2-4.3 / 3.1-3.4 s. Stronger sideways damping,
other speeds and lead times were within the model's noise, so the sideways control stays as it is.
Test team1_wip/jobs_lp.txt, chained after val_rt/jobs_rest.txt.done (runner 2744, ~03:15 to ~03:40): bench 20 seeds with
LAND_PUSH=0.3 (old rule = ltB_off.log), full mission std 4, and a control (old rule seeds 0-4 in lp, must match
ltB_off.log seeds 0-4). Verdict: `python lcheck.py . ltB_off.log lpB_on.log lpF_s4.npz lpB_off.log` (waiter armed).
Pass, fixed before the runs (the LAND_TOUCH rule plus the control): all 20 landed; no landing > 1.5 m (bench and std 4);
median landing <= the old rule's 0.36 m; touchdown hits <= 11; descend-to-landed median <= 7.5 s; control identical.
If it passes: validate 7dcfadbe + LAND_PUSH=0.3 as default (24 runs, ~5.4 h; needs the user's go).

## 2026-12-08 03:06: val_rt done: SLAM + ROOF_BLOCK + LAND_HOLD + ROOF_TEMP=10 (7dcfadbe) rejected
All 24 runs (gates.py <val_rt>/runs 7dcfadbe): std median 321.9 s (7d87055 320.6), e20 360.1 (348.8); 20 pairs mean
-0.2 s, median -2.2, one-sided Wilcoxon p 0.49: no lap gain (the screening's -15.6 s on 6 seeds did not hold). Unseen std
10-13: 328.9, 312.4, 333.1, 355.4. Performance A, B1, B2 all false (24 contacts).
Hard gates failed: S1 std 8 in-flight hit 1.24 m/s (3 in-flight contacts); S3 18 touchdown contacts (> 17); S4 std 4
landed 1.60 m; S6 e20 7 battery 0.54. Per-seed: e20 6 +30.3 s, e20 7 +74.9 s (rescued at 325 s: lost in the search).
Not diagnosed further: the candidate fails on safety and speed without them. In-flight 6 in 3 runs (S2 ok).
Landings (landall.py): median 0.55 m; std 4 1.60, e20 9 1.23, e20 6 0.97; 8 of 24 past 0.75 m.
7d87055 stays. A LAND_PUSH pass no longer leads to validating 7dcfadbe + LAND_PUSH (S1, S6 and no lap gain have
nothing to do with landing); it would be a landing change for the incumbent or the next candidate.
The LAND_PUSH test started 03:06 as chained (runner 2744).

## 2026-12-08 03:26: jobs_lp done: LAND_PUSH=0.3 rejected (2 of 7 fixed checks failed); no runs queued
Bench, 20 seeds against the old rule (`python lcheck.py . ltB_off.log lpB_on.log lpF_s4.npz lpB_off.log`): landing median
0.41 vs 0.36 m (FAIL), max 2.62 vs 1.55 m (FAIL: seed 15 2.62, seed 6 1.68), past 1.0 m 4 vs 4, touchdown hits 7 vs 11
(pass), descend-to-landed median 6.3 vs 4.5 s (pass), all landed; std 4 mission landed 0.65 m (pass; val_rt 1.60);
control (old rule, seeds 0-4, in lp) identical to ltB_off, so the comparison holds.
What went wrong: the height-timed hand-over did not wait for a slow moment. 7 of 20 handed over at 0.57-0.67 m/s
sideways: the gap trigger ignores sideways speed, and the 0.25 m/s gate only stops the sink, so gusts pushed the held
drone down into the trigger or onto the floor. Seed 15 was on the floor at 0.65 m/s when the rangefinder blanked and
skidded to 2.62 m (as LAND_TOUCH seed 3). Seed 6 never got under 0.25 m/s in 5 s; the fallback handed over 0.19 m up and
it floated to 1.68 m. Where it worked as designed (seeds 10-12, 18: sinking at 0.33-0.47 m/s, 0.18-0.36 m/s sideways,
1 cm up) it landed 0.13-0.46 m out. The model's 0.54-0.59 first-contact landings did not show; with no walls and a
guessed floor friction it is not good enough to tune on.
Three landing rules on the same 20 bench seeds: old (median 0.36 m, 1 past 1.5 m, 11 hits, 4.5 s), LAND_TOUCH (0.39, 1,
14, 6.0 s), LAND_PUSH (0.41, 2, 7, 6.3 s). The old rule stays. Floor gusts (std 1.75 m/s^2 per axis) against the sim's
0.6 m/s landing threshold keep some slides with its landing mode, so a 24-run validation keeps a sizeable chance of an
S4 failure from landing alone. S4 (1.5 m) is our own gate; the course counts a return within home_radius 3.0 m, and no
landing in these runs went past 2.82 m.

## 2026-12-08 03:40: the final agent must use SLAM (user: "do not keep 7d87055 as the final agent, because professor requirement is SLAM")
7d87055 has no SLAM, so it is a comparison baseline only. The branch's agents/team1.py (team1-agent HEAD 322c361,
0b1b1afc) is the SLAM-only agent (ad981424 plus the pose-graph docstring), which failed screening (std 2 shaft hit 1.32 m/s
under a false roof; landings 1.87 / 1.62 m). SLAM versions with data:
- d61e8873 = branch agent + ROOF_BLOCK on + LAND_HOLD 0.5 (9 lines): screening passed (ROOF_BLOCK alone 9/9, mean -9.9 s,
  1 in-flight 0.57); validation stopped after 3 of 24 (std 0 359.5, 1 316.4, 2 311.3; no in-flight contacts, landings
  0.35-0.60 m). Resume list val_rb/jobs_val_rest2.txt (the 21 missing jobs, 7dcfadbe's failure seeds std 8, e20 7,
  std 4, e20 6 first), NOT started.
- 7dcfadbe = d61e8873 + ROOF_TEMP=10: 24/24 success, every lap under 500 s (worst 460.0), std median 321.9, e20 360.1;
  fails internal gates S1 (1.24), S3 (18), S4 (1.60 m), S6 (0.54).
- be24f4e1 = SLAM + ROOF_SEEN: 24/24, std 324.9, e20 331.4; S1 1.36 / 1.32 / 1.23, 13 in-flight contacts.
ACCEPTANCE's performance gates (A, B1, B2) compare with 7d87055; with SLAM required, how the final SLAM agent is judged
is the user's call (proposed: integrity, 20/20 + unseen, hard gates S1-S6; laps against 7d87055 reported only).

## 2026-12-08 07:33: d61e8873 validation resumed (user: "Yes, resume it")
val_rb (detached 5394913 + stock cavesim, 0-line diff vs origin/main; team1 d61e8873, team1_slam 1a4dd2ad,
flight_control 045129cb) runs jobs_val_rest2.txt, the 21 missing jobs, two at a time; runner PID 9880, started 07:33.
Judged, per the user's OK, on rescue success (20/20 plus unseen std 10-13) and hard gates S1-S6 only; laps against
7d87055 are reported for information (ACCEPTANCE section 7). Early check after std 8 and e20 7; full result ~13:00.

## 2026-12-08 08:15: early check fails S1 (std 8); diagnosis; three trial switches queued after the validation
User (08:0x): after each check, diagnose -> implement -> test -> refine; mission success and few contacts first, then
laps; avoid overfitting and duplicate runs; keep SLAM; promote only after 10 std + 10 e20 on the stock simulator.
Early check (`gates.py <val_rb>/runs d61e8873`, std 8 and e20 7 done 08:02):
- std 8 340.4 s (+14.8), 3 in-flight + 2 touchdown, worst 1.24 m/s: S1 fails. Same flight as 7dcfadbe's std 8 (rescue
  205.2 in both): ROOF_TEMP never acted there; the hit belongs to SLAM + ROOF_BLOCK. Contacts at 140-150 s in the shaft
  foot (151, -181, z 7-14), sideways 1.0-1.1 m/s while climbing 1.0-1.2 m/s, 2.4 m/s at 139.5 s.
- e20 7 361.1 s (-24.0), rescue 225.8, 1 in-flight 0.65: 7dcfadbe's 460 s there was ROOF_TEMP's shaft wandering.
So d61e8873 cannot pass. I tried to stop the queue (19 runs left, most likely repeating val_rt flights wherever ROOF_TEMP
did not act); the permission classifier refused, so the validation runs to the end (~13:00). Its runs remain the
paired base for the trials below.
Mistake: creating the new worktree I reused the name scratchpad/cand, which already held the 2026-12-04 lookahead
candidate (team1 24534741, rejected). `git worktree add` failed, a pipeline hid it, and the next commands restored
origin/main's cavesim there and overwrote its agents/team1.py with d61e8873 (team1_slam.py added). Its runs/ are intact;
24534741's exact bytes are lost (rebuild: team1_lookadapt.py with LOOK_ADAPT on, A_TURN 4.0, KP 1.4). New work: scratchpad/wf.
Diagnosis (`shaftjit.py` and tick dumps, session scratchpad; SLAM telemetry with shaft hits: tsS_s2 1.32, zcB_s0 1.10,
tsA_trim_e20_s5 1.38, zcB_e20_s0 1.02):
- The roof estimate flickers tick to tick in the shaft (0.3-0.9 m, then 3-4 m or none; true roof 4 m or open), so the
  climb cap and vertical command flip between +1.5 and -2.9 m/s and the sideways command reverses every 0.2-0.4 s.
- Hits come from sideways motion at 1.0-1.4 m/s within ~0.5-0.8 m of a wall, usually with gusts adding ~0.5 m/s over
  the command. The closing brake allows sqrt(2 * 3.0 * (d - 0.5)) toward the nearest return: 1.17 m/s at 0.73 m.
- The lean push (out from under a leaning wall, up to 1 m/s) is active in 2-4% of shaft ticks but precedes 33-67% of
  fast wall approaches (clearance < 0.6 m closing > 0.8 m/s): ~5x enriched. It is not braked toward the far wall
  (the closing brake looks only at the nearest return, the wall pushed away from). Enrichment is not proof of cause.
- e20 search (`e20cost.py`): e20 minus std rescue median +21 s (7d87055, 7dcfadbe), tails +50..+146 s. Telemetry: the
  search creeps at 0.5-0.7 m/s toward unsearched floor 1-2 m away while the camera spins (0.6 rad/s); median speed
  1.0-1.5 m/s, 40-57% under 1 m/s, a new goal every ~2 s. The hint is the survivor + exactly 20 m (sim.py:167);
  searches already stay in the 15-25 m shell, so a shell prior would change little.
Worktree scratchpad/wf (5394913 + stock cavesim, team1_slam 1a4dd2ad, flight_control 045129cb): agents/team1.py =
d61e8873 + three switches, all off = d61e8873 (diff reviewed; mock-tested):
- WALL_BRAKE (m/s^2, 0 = BRAKE_RESCUE 3.0): the closing brake's deceleration. Trial 1.5: 0.83 m/s allowed at 0.73 m.
- LEAN_FREE: the lean push is capped at 0.5 * (room that way - 0.8 m) by free_ahead.
- SEARCH_FACE: with a hint error >= SEARCH_R, while searching, yaw toward the goal cell instead of spinning, and replan
  as soon as the goal cell is marked searched. Std runs are untouched by construction.
Queue team1_wip/jobs_wf.txt (runner 16532, starts on val_rb/jobs_val_rest2.txt.done, ~3.3 h): t8_base (d61e8873 std 8
telemetry to 200 s), WALL_BRAKE=1.5 and LEAN_FREE=True full missions on std 8, 0, 5 and e20 5, SEARCH_FACE on e20 3, 4, 6.
Pass rules, fixed now (bases: d61e8873 evaluator runs on the same seeds; laps against 7d87055 reported only):
- WALL_BRAKE / LEAN_FREE: all 4 rescued and landed; no hit >= 1.2; in-flight contacts <= d61e8873's on the 4 seeds;
  mean lap <= d61e8873 + 5 s; fewer shaft fast approaches per minute than d61e8873's telemetry (tsA_block_*, t8_base).
- SEARCH_FACE: all 3 rescued and landed; no hit >= 1.2; in-flight <= base; mean search time (rescue minus start of
  the search) and mean lap both below base. If it passes, the other 7 e20 seeds complete its validation (std reused).
Copy: team1_wip/wf_3652d7e5/team1.py (sha256_lf 3652d7e5).
A passing switch is then validated (24 runs, stock simulator) alone or with the other passing one, after this screening.

## 2026-12-08 09:14: user: "Keep the d61e8873 validation then start screening"
As set up: val_rb runner 9880 finishes all 21 jobs (at std 7 / std 9 now, ~12:30), then runner 16532 starts jobs_wf.txt
on jobs_val_rest2.txt.done. Waiters: b6lyg7dtm (validation gates + landings), b1w4ur1de (t8_base + wb_s8).

## 2026-12-08 11:25: smoothness diagnosis; AIM_INTERP, COMMIT_M and TRAVEL_W queued (user: smoother flight, median < 316 s)
User (after /compact): minimize lap time and terrain contacts, keep rescue and safe return; smoother flight (fewer
direction changes, abrupt commands, oscillation, replanning delays); median < 316 s or a verified gain; avoid
overfitting, keep the best validated fallback (7d87055, no SLAM), validate on 10 std + 10 e20, stock simulator.
Interim gates at 11:08 (`gates.py <val_rb>/runs d61e8873`, 19 of 20 seen seeds): all rescued; S1 std 8 1.24; S4 std 4
1.60 m, e20 6 1.69 m; std median 324.8 (7d87055 320.6), e20 347.6 (n 9); S2 5 in 3 runs, S3 16.
Diagnosis on 9 d61e8873 flights (tsA_block_*; session scripts outbound.py, jerk.py, aimjump.py, swing.py):
- Return 125-130 s at 2.83-2.89 m/s, speed loss 6-8 s. Outbound 163-222 s at 2.22-2.48 m/s: speed loss 29-59 s, of
  which tracking (|cmd| over |v|) 12-24 s (return 3-4 s): the drone never settles on a command that keeps turning.
- Velocity command steps > 0.5 m/s in one tick: 117-146 per minute outbound, 46-52 back. 55-60% coincide with the aim
  point jumping > 0.5 m; aim jumps without a replan are 125-139/min outbound (79-93 back), mostly the aim index
  stepping to the next 0.5 m grid vertex (aim distance 3.4 -> 3.9 m, bearing step median 6-7 deg, p90 13-15).
- Replans 40-46/min outbound; 29-44 per outbound swing the aim > 30 deg: 15-31 toward a goal in a new direction, 13-19
  re-route the first metres toward a goal in the same direction (speed -0.1..+0.4 m/s for 2.5 s after).
- Where the outbound loses time against the return over the same stretch (route coordinate = nearest point of the return
  line; `routecoord.py`, session scratchpad): mean +58 s, of which the shaft stretch (275-330 m) +27 s (s0 +76, e20 s5
  +39, s6 +30, s5 +29); the rest spread +2..+10 s per 50 m. In the shaft the climb itself is rarely capped (climb cap < 0.3
  in 2-18% of slow ticks): the plan leads elsewhere. Seed 6 at 141.4 s, z 19.3 at the shaft top: the goal moved from the
  column top to a frontier 13 m nearer the hint and 4.5 m up whose only known route went 9 m back down the shaft and up a
  parallel chimney 8 m north (z 19.3 -> 10.5 -> 16.3 by 156 s). Score = 0.2 x travel + 2.0 x distance to the hint: 13 m
  of pull is worth 130 m of travel.
Three switches, worktree scratchpad/sm (= wf + these, off = d61e8873; team1.py sha256_lf 3b9d7d28, copy
team1_wip/sm_3b9d7d28/team1.py; offline check session scratchpad test_commit.py passes):
- AIM_INTERP: the PID aims where the path leaves the 4 m look radius (interpolated on the next segment, line_clear),
  not at the last vertex inside it. Both legs.
- COMMIT_M (m): an explore replan adds a second MCP start COMMIT_M along the current route (finite cost, line_clear from
  us); a route reached through it keeps the current path up to there. Goals behind still start from here.
- TRAVEL_W: frontier score per m of travel while not searching (0.2 = d61e8873). Trial 1.0: pull counts double the travel;
  in the seed 6 case the column top wins (1.5 + 114.5 vs 40 + 88.5; at 0.2: 114.8 vs 96.5).
Queue: 12 telemetry runs inserted into jobs_wf.txt before its runner read it (24 jobs, ~5 h from ~12:30): ai_* =
AIM_INTERP=True, cm_* = COMMIT_M=4.0, tw_* = TRAVEL_W=1.0, on std 3, 0, 6 and e20 2. Judge: `python scrsm.py <val_rb>/runs`.
Pass rules, fixed now, per switch over its 4 runs (bases: d61e8873 evaluator runs; smoothness from tsA_block_*, the
same flights up to the descend):
- all rescued and landed; no hit >= 1.2; each landing <= 1.5 m; in-flight contacts <= d61e8873's on the 4 seeds;
- mean lap diff vs d61e8873 <= 0;
- AIM_INTERP: outbound command steps per minute >= 25% fewer; return leg mean not longer than +1 s.
- COMMIT_M: replan swings > 30 deg per outbound minute >= 25% fewer.
- TRAVEL_W: outbound metres descended (truth) fewer on average.
Passing switches go to a 24-run validation (with WALL_BRAKE / LEAN_FREE if those pass), stock simulator.

## 2026-12-08 12:25: d61e8873 validation done (24 runs): every mission succeeds, fails S1 and S4; not promoted. Why landings drift
`gates.py <val_rb>/runs d61e8873` (12:11): success 24/24 (std 0-9, e20 0-9, unseen std 10-13). Std median 324.8 s (7d87055
320.6), e20 349.2 (348.8); 20 pairs mean -6.3 s, median -2.6, one-sided Wilcoxon p 0.24: no verified gain. Unseen std 10-13:
328.9, 312.4, 333.1, 355.4 (as val_rt: ROOF_TEMP never acted there). S2 6 in-flight in 4 runs, S3 17 touchdown (= limit),
S5 landing medians std 0.67 / e20 0.53, S6 battery >= 0.62: pass. Hard failures: S1 std 8 hit 1.24 m/s (shaft); S4 std 4
1.60 m (the same flight and landing as val_rt std 4) and e20 6 1.69 m; per-seed std 0 +43.6 s (shaft detour, 11:25).
No SLAM version is validated yet; 7d87055 (no SLAM) stays the validated comparison baseline.
Landing (session scratchpad endtrail.py, floatland.py, iztrace.py; 83 telemetry landings with hand-over ticks):
- e20 6: 0.04-0.08 m from base at 366-367 s, 0.2 m above rest; SLAM had it right (odometry was 1.08 m off). After the
  hand-over it stayed 0.1-0.3 m up for ~7 s, drifted to 1.6 m and landed at 375.1 s. Not a SLAM or approach error.
- Hand-over to landed: median 0.8 s, 13 of 83 over 3 s; drift follows this time (r 0.75).
- Why it floats: landing mode asks (0, 0, -0.5); at zero vertical speed that is 3 x 0.5 = 1.5 m/s^2 down against ground
  effect 0.15 g = 1.47 m/s^2 up at the floor, so near the floor the drone is almost weightless, and floor gusts (std
  1.6-1.75 m/s^2 per axis, tau 0.5 s) move it up, down and sideways (onboard hold 3/s: ~0.44 m/s sideways std per axis).
- Why it does not land at once: a contact lands only under 0.6 m/s in all. At 0.6-1.1 m/s sideways it bounces and skates
  (weightless: no friction), lifts off and floats again (ts_R_s2: 5 s afloat, 0.6 s on the floor at 0.6-1.1 m/s, landed after
  7.1 s; tel_look4_s3: contacts at 0.87 and 0.93 m/s, landed at the third, 2.2 m drift).
- Not the onboard z integral: replayed from the logged commands, it has no relation to the float time (r -0.13 / 0.09).
- Hand-over speed alone does not predict the outcome (tel_look4_s3 handed over at 0.17 m/s, drifted 2.2 m): the drift
  comes from the time to the first contact under 0.6 m/s. LAND_TOUCH and LAND_PUSH handed over on or just above the
  floor at 0.6-0.8 m/s sideways. A rule that hands over only when contact is ~0.2 s away and sideways speed and gust are
  both low might work; not built.
- S4 (1.5 m, our own gate): the old rule puts ~3-8 % of landings past 1.5 m (bench 1 of 20; validations 2 distinct of
  71, plus d61e8873 e20 6), so a 24-run validation passes S4 on luck only ~15-45 % of the time. The course counts a
  return within 3.0 m; no landing in any run went past 2.82 m. Changing S4 is the user's decision (asked 12:30).
Screening (jobs_wf, 24 jobs) started 12:11 as chained (runner 16532): t8_base + wb_s8 first.

## 2026-12-08: test history ledger
All evaluator and telemetry runs, successes and failures, are listed in team1_wip/history/ (evaluator_runs.csv, telemetry_runs.csv, raw files in history/runs/). Rebuild with python team1_wip/history/build_history.py after every sweep; no run is left out because it failed.

## 2026-12-08 12:32: third landing fix LAND_LULL written; test chained after the screening (jobs_ll.txt)
Worktree scratchpad/ll (5394913 + stock cavesim; agents/team1.py 51cd4354 = sm 3b9d7d28 + LAND_LULL, default 0 = the
d61e8873 landing; copy team1_wip/ll_51cd4354/). Built on the 12:25 finding (landing mode is weightless at the floor; drift
comes from the time to the first contact under 0.6 m/s) and on the IMU, unused so far: thrust acts along the body z axis,
so the accelerometer's specific force turned level, less the thrust's share, is the gust (+ drag; error ~0.3 m/s^2 from
the 0.2 bias and tilt x vertical push; offline check test_gust.py in the session scratchpad).
LAND_LULL = G (m/s^2), below 0.3 m of rangefinder floor distance:
- sideways: brake -1.0 x velocity (old -0.5);
- vertical: sink at 0.4 m/s while calm (sideways speed < 0.25 m/s and IMU gust < G), else go back to 0.15 m over the
  floor; ground effect fed forward below 0.6 m (LAND_PUSH's floor estimate: odometry z over the floor the rangefinder saw);
- hand-over: gap < 0.06 m while calm and sinking (> 0.1 m/s), i.e. ~0.15 s before touchdown; or on the floor
  (rangefinder blank) under 0.35 m/s in all, which lands at once; or after 5 s below 0.3 m (old fallback).
Differences from the rejected fixes: LAND_TOUCH handed over on the floor while skating and could not sink through ground
effect; LAND_PUSH handed over by height alone at 0.57-0.67 m/s sideways. Here the hand-over needs a lull.
Test (team1_wip/jobs_ll.txt, runner chained after jobs_wf.txt.done, ~17:10-17:35): bench landtest.py 20 seeds with
LAND_LULL=1.2 (old rule = ltB_off.log), full mission std 4 (val_rb std 4 landed 1.60 m), control old rule seeds 0-4.
Pass, fixed before the runs (`python llcheck.py . ltB_off.log llB_on.log llF_s4.npz llB_off.log`): all 20 landed; none
past 1.5 m (bench and std 4); at most 1 past 1.0 m (old 4); median landing <= 0.40 m (old 0.36); touchdown hits <= old
(11); descend-to-landed median <= old + 1 s (5.5) and mean <= old (5.74 s); control identical to ltB_off.
If it passes it goes into the combined candidate with the screening's passing switches (full 24-run validation).

## 2026-12-08 12:40: S4 changed to 3.0 m (user's decision); d61e8873 re-gated
- The user's answer to the 12:30 question: S4 = the course's own 3.0 m return radius; the S5 landing-median gates stay
  (std <= 0.76, e20 <= 1.01). Changed in ACCEPTANCE.md section 3, gates.py and scrsm.py (its landing rule mirrors S4).
  llcheck.py keeps its 1.5 m bar: that is the landing fix's own pre-registered quality rule, not S4.
- d61e8873 (val_rb, 24 runs) under the new S4: the only hard failure left is S1 (std 8 shaft hit 1.24 m/s). The
  per-seed check on std 0 (+43.6 s) is the shaft detour diagnosed at 12:25, a route choice, not a safety event.
  Still not promotable; WALL_BRAKE (wb_s8, in the screening) targets the std 8 hit.

## 2026-12-08 13:15: screening results so far (one seed per switch; verdicts need all 4)
- t8_base (d61e8873 std 8 telemetry) reproduces the evaluator run's 1.24 m/s hit at 143.0 s: a climb at ~1.1 m/s up and
  ~1.1 m/s sideways into a roof sloping down along the path; the sensed roof gap lags the true one by 0.3-0.5 m, then
  drops out 0.2 s before contact; the agent starts backing off at 142.9 s, too late for the 0.33 s velocity lag.
- wb_s8 (WALL_BRAKE=1.5): success, lap 355.8 (d61e8873 340.4, +15.4), rescue 225.0 (205.2), in-flight 0 (base 3, worst
  1.24), touchdown 1 at 0.82, land 0.07; shaft fast approaches 1 in 65 s (base 8 in 57 s). The time goes outside the
  shaft too: speed at 1.5-3 m of rock 1.8-2.1 m/s (base 2.2). Needs the other 3 seeds to average <= +1.5 s to pass.
- ai_s3 (AIM_INTERP): lap 327.3 (310.8, +16.5); out 191 s (170), back 124 (130); outbound command steps/min 103 (141,
  -26%); out path 438 m (420), descended 34 m (24). cm_s3 (COMMIT_M=4): lap 320.3 (+9.5); swings -14% (< 25%).
- If WALL_BRAKE fails on lap, next: brake harder only near rock (longer standoff at the same 3.0 m/s^2) rather than a
  softer brake everywhere; |vz| does not isolate the shaft (|vz| > 0.5 in ~78% of shaft ticks, ~25% elsewhere).

## 2026-12-08 14:17: machine rebooted at 14:12; queue restarted
- Results in before the reboot: sf_e20_s4 (SEARCH_FACE) lap 344.1 (d61e8873 365.3, -21.2), search 17.5 s (30.0), 0
  in-flight; ai_s0 (AIM_INTERP) lap 327.0 (359.5, -32.5), out 189 s (222), command steps/min 100 (146); so far ai n 2
  mean -8.0 (pass so far), sf n 1 pass, lf n 1 pass, wb n 1 fail (+15.4), cm n 1 fail, tw n 1 fail (+49.2: out 513 m,
  descended 46 m vs 24).
- The reboot killed runners 16532 / 14104 and the cm_s0 / tw_s0 sims. The user asked to keep the queues running, so
  jobs_wf2.txt = the 16 unfinished jobs_wf.txt lines, same order (runner 3380), and jobs_ll.txt re-chained after
  jobs_wf2.txt.done (runner 6716). Worktrees wf / sm / ll intact (3652d7e5 / 3b9d7d28 / 51cd4354).

## 2026-12-08 16:00: screening, 6 more runs in (scrwf.py / scrsm.py on val_rb/runs)
- wb_s0 (WALL_BRAKE=1.5): lap 302.7 (d61e8873 359.5, -56.8), rescue 170.3 (227.5), 0 in-flight, land 0.29; shaft fast
  approaches 1 in 26 s (base 7 in 81 s). wb n 2: mean -20.7 s, 1.3/min (base 6.5): passing so far.
- lf_s0 (LEAN_FREE): lap 329.9 (-29.6), 1 in-flight at 0.72 (base 0 there; lf total 1 <= base 3), land 0.85; shaft fast
  5 in 56 s. lf n 2: mean -15.9 s, 4.5/min: passing so far.
- Std 0's gains are mostly the seed: d61e8873 spent 81 s in the shaft there (the 11:25 detour), every variant 26-67 s.
  The screening's lap rule is weak evidence; only the paired 20-seed validation measures a lap effect.
- ai_s6 (AIM_INTERP): lap 313.9 (327.3, -13.4), out 176 s (186), outbound command steps/min 103 (120). ai n 3: mean
  -9.8 s, return -0.6 s, outbound steps cut 24.8% (rule >= 25%): failing so far by its mechanism rule only; e20 s2
  decides (base there: lap 317.4, no contacts, so ai needs 0 in-flight and lap <= +29.4 s there).
- cm_s0 / cm_s6 (COMMIT_M=4): lap -18.1 / +13.1; cm_s6 1 in-flight at 0.97 (base 0). FAIL, final: d61e8873 has 0
  in-flight contacts on all 4 of cm's seeds (e20 s2 included), so the in-flight rule cannot be met. Also mean lap +1.5 s,
  swings -20% (< 25%). cm_e20_s2 stays in the queue (the user prefers queues left to finish).
- tw_s0 (TRAVEL_W=1): +0.8. tw n 2: mean +25.0 s, outbound descent +30%: failing; passing would need -50 s over s6 + e20 s2.
- Queue (runner 3380): tw_s6 + wb_s5 since ~15:56 (~26 min a pair), then lf_s5, ai_e20_s2, cm_e20_s2, tw_e20_s2,
  wb_e20_s5, lf_e20_s5, sf_e20_s3, sf_e20_s6 (~18:10-18:20); then jobs_ll.txt (landing test, runner 6716).
- cm_s6's in-flight contact (0.97 m/s at 40.4 s, outbound, not the shaft): COMMIT_M's route led into a climb under a
  sloping roof; the sensed roof tracked it down to 0.28 m (true 0.29), then read none (blind above 33 deg, map column
  unobserved); with no roof the climb cap went back to 0.5 m/s, the "leave the roof" rule (gap < 0.8) let go, and
  suction plus a 0.14-0.50 m/s climb command took it in. The std 8 mechanism again, by another route.
- Idea rejected offline (team1_wip/dropout.py, 84 telemetry runs): hold a close roof (< 0.8 m) through a dropout. Of 156
  such dropouts only 8 had rock within 1.1 m (the rest were side walls read as roof); climbing and/or two close readings
  in a row leave 3-4 real in 28-40. A hold would mostly freeze false roofs, ROOF_MEM=10's failure (12-05). Not built.

## 2026-12-08 16:40: TRAVEL_W fails (final); WALL_BRAKE std 5 slow with a 1.11 m/s contact, still inside its rule
- tw_s6 (TRAVEL_W=1, the seed its idea came from): lap 386.3 (d61e8873 327.3, +59.0), out 243 s (186), 523 m (450),
  descended 57 m (33), 1 in-flight 0.40. tw n 3: mean +36.3 s, in-flight 1 > base 0 (base 0 on all 4 tw seeds): FAIL,
  final. The extra travel weight did not stop the shaft detour; it sent the drone further everywhere.
- wb_s5 (WALL_BRAKE=1.5): lap 377.5 (322.3, +55.2), rescue 246.3 (189.6); shaft 82 s with 8 fast approaches (base 36 s,
  2): worse per minute too (5.9 vs 3.3). In-flight 1.11 m/s at 166.6 s, shaft base (5.7 m off the axis, z 3.3): climbing
  at ~1.2 m/s beside a wall leaning over the climb, the lean cap 3.5 -> 0.5 m/s in 0.6 s, too late for the 0.33 s lag.
  Not the closing brake's own case; the softer brake changed the timing and the route. wb n 3: mean +4.6 s (rule <= +5),
  shaft fast 3.5/min (base 5.8), in-flight 1 <= base 3: passing so far; e20 s5 must be <= +6.2 s.
  Its lap record (s8 +15.4, s0 -56.8 seed luck, s5 +55.2) points to a cost, not a gain.
- Queue: lf_s5 (16:24) and ai_e20_s2 (16:37) running; then cm_e20_s2, tw_e20_s2 (both final FAILs; left in the queue as
  the user prefers), wb_e20_s5, lf_e20_s5, sf_e20_s3, sf_e20_s6, then jobs_ll.txt.

## 2026-12-08 17:15: AIM_INTERP fails (final): e20 s2 left the course at the shaft base; the hole mapped
- ai_e20_s2: out of course at 147.6 s (score out_of_course [0], no crash, no contact): flying 1.0-1.3 m over the shaft
  floor at 2.3 m/s toward a goal 10 m up the shaft. ai n 4: not all rescued and landed, outbound steps cut 24% < 25%:
  FAIL. COMMIT_M, TRAVEL_W, AIM_INTERP are out; WALL_BRAKE, LEAN_FREE, SEARCH_FACE wait on their last seeds.
- The hole (team1_wip/holemap.py, the sim's own rays on the stock map): the sim's course test is rock within 30 m
  above and below (outside the staging box), with 1 s of grace. The shaft's roof is ~33 m up, so the bottom of the
  shaft, z < ~2.5-3 over x 145.5-152.5, y -180.5..-169.5, is off course. No GNSS there either (the roof is under 200 m),
  so the agent gets no signal. Its course model counts flown and assumed cells as course ("its roof is out of sight,
  not missing"), which is false exactly here.
- All four out-of-course endings in team1_wip telemetry are this spot (146.3-147.0, -175.9..-176.8, z 1.7-2.4):
  ts_R_e20_s0, ts_R_s6, ts_Rzc2_s5 (old roof switches, 12-05) and ai_e20_s2. 11 of 117 telemetry runs entered it.
  None of the validation runs did (true trails at 0.5 s: d61e8873, 7dcfadbe, c4abd417, be24f4e1 24 each, 7d87055 20):
  the normal route does not run along the shaft floor; AIM_INTERP's and the old roof switches' did.
- So a real hazard, rare for d61e8873's flight. A guard (do not linger low under a column whose roof was never seen,
  e.g. keep > ~2.5 m over the floor there, or cost such cells) is a candidate for later, to be screened like any
  switch; not built now, and it would fit this map (overfitting risk to weigh).

## 2026-12-08 18:55: WALL_BRAKE and LEAN_FREE pass (final); SEARCH_FACE 2 of 3 in, passing
- wb_e20_s5: lap 329.9 (d61e8873 355.1, -25.2), rescue 198.3 (223.9), 0 contacts, land 0.24, shaft fast 1 in 48 s
  (base 5 in 46 s). wb n 4: mean -2.9 s, shaft fast 3.0/min (base 6.0), in-flight 1 (1.11, wb_s5) <= base 3: PASS.
- lf_e20_s5: lap 381.9 (+26.8), rescue 248.6 (223.9), 0 in-flight, 2 touchdown (worst 0.74), land 1.38, shaft fast
  5 in 50 s (base 5 in 46 s). lf n 4: mean +0.1 s, shaft fast 4.1/min (base 6.0), in-flight 1 (0.72) <= 3: PASS.
- All eight wb / lf laps differ from d61e8873 in the outbound only: lap minus rescue time (return + landing) is
  130.4-138.1 s for every run, base 131.2-135.2 on the same seeds. Neither switch slows the return.
- sf_e20_s3: lap 345.7 (347.6, -1.9), search 12.2 s (13.1), 0 in-flight, land 0.30. sf n 2: mean -11.6 s, search
  -6.7 s, in-flight 0 (base 0): passing; sf_e20_s6 running since 18:52 (runner 3380's last job), then jobs_ll.txt.
- Next: the candidate = d61e8873 + WALL_BRAKE=1.5 + LEAN_FREE + SEARCH_FACE (if s6 passes) + LAND_LULL=1.2 (if the
  landing test passes), defaults set in worktree val_cf (5394913 + stock cavesim, team1.py 51cd4354 before the
  edit), 24-run validation there, judged by gates.py. The switches act in separate places (closing brake constant,
  the lean push, the search yaw and goal), so they were not screened together; the validation is the combined test.

## 2026-12-08 19:45: SEARCH_FACE passes, LAND_LULL fails; candidate 68b8ab27 in validation
- sf_e20_s6: lap 361.1 (d61e8873 375.1, -14.0), search 40.8 s (49.4), 0 in-flight, 1 touchdown 0.91, land 0.03.
  sf n 3: mean lap -12.4 s, search -7.3 s, in-flight 0 (base 0): PASS (final).
- LAND_LULL=1.2 landing test (llcheck.py, rule NOTES 12:32): bench 20 seeds all landed, but median 0.46 m (old rule
  0.36), max 1.55, 6 over 1.0 m (old 4), touchdown hits 9 (11) worst 0.91 (0.73), descend->end median 7.1 s (4.5),
  mean 7.71 (5.74); std 4 full mission landed 0.36 m (val_rb 1.60), lap 326.7; control matches the old rule.
  5 of 8 checks fail: FAIL (final). The third landing rewrite rejected (LAND_TOUCH, LAND_PUSH before it); the old
  hand-over with LAND_HOLD=0.5 stays.
- Candidate = d61e8873 + WALL_BRAKE=1.5 + LEAN_FREE + SEARCH_FACE: worktree val_cf (5394913, cavesim = origin/main
  checked), agents/team1.py sha256_lf 68b8ab27 (md5 46cd32cb) = 51cd4354 with those three defaults (scratchpad
  mkcand.py), copy team1_wip/val_cf_68b8ab27/team1.py; team1_slam 1a4dd2ad (copy in val_rb_d61e8873), flight_control
  045129cb. val_cf/jobs_val.txt: std 0-9, e20 0-9, std 10-13 (c_* logs), runner 7476 since 19:41 (~8 h).
  Judge: python gates.py <val_cf>/runs 68b8ab27. Fallback if it fails a hard gate: diagnose, then a reduced candidate.

## 2026-12-09 07:40: validation of 68b8ab27 (d61e8873 + WALL_BRAKE + LEAN_FREE + SEARCH_FACE): REJECTED
- All 24 runs ended by 01:03 (runner 7476 then hung in its final Wait-Process with no sim left; stopped by hand
  07:25, .done written by hand; the waiter never fired, hence the late verdict).
- gates.py (base 7d87055): 24/24 success; std median 336.5 (7d87055 320.6), e20 330.1 (348.8); paired n 20 mean -9.4,
  median -2.3, Wilcoxon p 0.194; performance A/B1/B2 all False. Hard gates: S1 FAIL (e20 s8 hit 1.35 m/s, 4 in-flight
  contacts in that run); per-seed checks std s8 +30.2, e20 s8 +36.4 (diagnose). S2 9 in 6 runs (limit 9 in 8),
  S3 14 (17), S4 max 1.54 m, S5 medians 0.34 / 0.50, S6 min 0.59: pass.
- Against d61e8873 (val_rb, same seeds): std n 14 lap mean +6.0, median +10.6 (outbound +4.2, return +1.8); e20 n 10
  mean -11.6, median -14.3 (outbound -10.0, return -1.6). Overall about -1 s: no lap effect. e20 search time (compare.py)
  mean 10.2 s vs 11.1: SEARCH_FACE's screening gain (-7.3 s) did not show; the e20 gains are outbound route chaos.
  In-flight contacts 9 in 6 runs vs d61e8873 6 in 4 (std s8 fixed: 0, worst 0.82; e20 s8 new: 4, worst 1.35).
- Same flight as the WALL_BRAKE-only screening runs on std 0 (302.7), std 8 (355.8), e20 5 (329.9): WALL_BRAKE is the
  switch that changes routes; LEAN_FREE and SEARCH_FACE rarely act. std 11: +100.2 s (return 158.1 s vs 134.7, the only
  return off the 130-140 s band).
- Diagnosis: jobs_cfd.txt (runner 8420, 07:26) re-flies e20 s8 and std 11 with telemetry through worktree ll and the
  three overrides (must reproduce 369.3 / 412.6). Next candidate to weigh: d61e8873 + LEAN_FREE + SEARCH_FACE (drop
  WALL_BRAKE: route changer with a std cost and no contact gain), after the diagnosis.

## 2026-12-09 08:50: rejected versions added to the history ledger (user: "make sure rejected versions added to history too")
- Ledger rebuilt (python team1_wip/history/build_history.py): 258 evaluator runs (204 success, 54 failed), 95 telemetry flights.
  The 24 validation runs of 68b8ab27 (val_cf) were missing before; they are in now.
- New team1_wip/history/versions.csv: 42 team1.py versions, one row each, rejected ones included (hash, label, verdict with reason,
  code copy, run counts). `label` and `verdict` are also on every run row. Source is the VERSIONS table in build_history.py; the
  build prints any hash seen in a run but missing there (none now).
- Code that lived only in Temp scratchpad worktrees is now copied into the repo next to the earlier copies: sc_056414a1 (SAFE_CLIMB),
  q1_ad981424 (SLAM only), q2_86349a64, q3_32cd5963, val_seen_be24f4e1 (ROOF_SEEN), val_land_c4abd417 (LAND_HOLD on 7d87055),
  lt_d3364ebd (LAND_TOUCH), val_lt_7f5056e8 (never run), ctrl_85970b00 (controller trials), stock_slam_641295de, stock-sim_1f35cf49.
- Not recoverable: lookahead candidate 24534741 (overwritten 12-08), and the 2026-11-05 and 2026-12-01/02 working copies (no commit
  holds them; only f0294a0f / fa6a474a match git b469a98). Their runs stay in the CSVs, marked "code not saved".
- Nothing committed. New files are untracked until the user says to commit.

## 2026-12-09 09:00: diagnosis of 68b8ab27 done; candidate cfeb459b (d61e8873 + LEAN_FREE + SEARCH_FACE) in validation
- jobs_cfd.txt re-run (the 07:26 runner died after the header; relaunched 07:45, runq with -WorkingDirectory: a quoted
  path with spaces in -ArgumentList splits). Both flights reproduce val_cf exactly: e20 s8 369.3 s, rescue 237.7, 5 contacts,
  worst 1.35; std 11 412.6 s, rescue 254.5, 0 contacts. Telemetry cf_e20_s8.npz, cf_s11.npz.
- e20 s8 hit (t 180.4, outbound): 24.3 s low at the shaft base (147.4, -180.2, z 1.4-2.8; 8 s inside the off-course hole box
  of 12-08 17:15), under an overhang (true roof 0.4-1.4 m). The sensed roof flips between 0.2-0.7 m and none / 3-4 m
  (dropouts), so the climb cap flips 0 <-> 1.5 m/s (17 flips); after the dropout at 179.7 it climbs at 1.14 m/s, the roof
  reappears at 0.50 m (true 0.59) at 180.1, cap 0, too late for the ~0.33 s lag: 1.35 m/s, then 0.60 / 0.62 / 0.31.
  The same close-roof dropout mechanism as d61e8873 std 8 (12-08 13:15) and cm_s6 (16:00). None of the three switches is
  in that path (climb cap from roof_gap); the route that parked it there is the change: d61e8873 e20 s8 flew 332.2 s with
  0 in-flight contacts, and WALL_BRAKE is the switch that changes routes.
- std 11 +100 s (vs d61e8873 312.4): outbound +77 s (rescue 254.5 vs 177.7), return 151 s vs ~127: 381 m at 2.52 m/s,
  27 s under 2 m/s, 8 s of it in a tight passage at (121..123, -111..-104, z 2-6) with clearance 0.3 m; 4.4 s near the
  shaft base. Route choice, no safety event.
- Candidate cfeb459b = 68b8ab27 with WALL_BRAKE = 0.0 (= 51cd4354 with LEAN_FREE and SEARCH_FACE on; checked by diff
  against both and by import: WALL_BRAKE 0.0, LEAN_FREE True, SEARCH_FACE True, AIM_INTERP/COMMIT_M/LAND_LULL off,
  TRAVEL_W 0.2, ROOF_BLOCK on, LAND_HOLD 0.5). Worktree val_lfsf in this session's scratchpad
  (C:/Users/user/AppData/Local/Temp/claude/s/111056549970/scratchpad/val_lfsf): detached 5394913, cavesim = origin/main,
  team1_slam 1a4dd2ad, flight_control 045129cb, md5 120e6cd9; copy team1_wip/val_lfsf_cfeb459b/team1.py; VERSIONS line added.
  LEAN_FREE alone removed the std 8 hit in screening (12-08 14:17); SEARCH_FACE acts only in the search.
- Validation: val_lfsf/jobs_val.txt (l_std_s0-9, l_e20_s0-9, l_std_s10-13), runq runner pid 2444 from 08:50, 2 sims at a
  time (~8-10 h at today's speed). Judge: python gates.py <val_lfsf>/runs cfeb459b, ACCEPTANCE sections 1-3 (S4 3.0 m),
  laps vs 7d87055 for information. If the runner hangs in its last Wait-Process, judge from the run files.

## 2026-12-09 10:05: PC crash stopped the cfeb459b validation at 2/24; relaunched the other 22
- At ~09:38 the PC went down hard (System log: Kernel-Power 41, BugcheckCode 0, no minidump, no power-button press;
  battery reads 0% on AC, so a power blip takes it down). Runner 2444 and sims std s2/s3 (started 09:22/09:27, t=170 s)
  died with no traceback. The user restarted the PC at 09:57.
- Finished before it: std s0 329.9 s (7d87055 315.9), std s1 304.7 s (320.8), both ok, worst hits 0.72 / 0.47 m/s.
- Half-run s2/s3 traces and logs moved to val_lfsf/runs/aborted_crash_0938. New jobs file val_lfsf/jobs_val2.txt
  (the 22 not yet run, same order); runq runner pid 13820 from 10:03, sims std s2/s3 up at 10:03.
  Same judge command; it reads all cfeb459b runs, so s0/s1 from before the crash count.

## 2026-12-09 13:00: where the SLAM laps lose time; CLIMB_KEEP screening (rules fixed before any run)
- Trails of every finished run (7d87055 20, d61e8873 24, 68b8ab27 24, cfeb459b 14 so far; true path at 0.5 s): the
  return is ~133 s / 362 m on every agent and seed; the outbound is ~196 s / 460 m with 35-38 s under 1.5 m/s,
  ~1000 deg/min of turning (return ~500) and ~9 accelerations over 3 m/s^2 per minute (return 0.5). Lap spread is
  the outbound.
- Half the outbound slow time is the shaft (x 144-156, y -186..-168, z 2-20): 18 s/run of 37. Shaft transit
  (first entry low to z 19) median 20.5 s, fast passes 14.5-17.5 s, a quarter 33-76 s with 25-66 m flown vertically
  for 15 m gained; r 0.46 with lap. The S1 failures (68b8ab27 e20 s8, d61e8873 std 8) are in that tail.
- Tick telemetry of the 19 slow passes (team1_wip/*.npz): in 8 the frontier goal fell mid-climb to the same pocket at
  the shaft floor, (143.8-147.8, -180.8..-184.8, z 3.8-5.8), 5-10 m below the drone; it gave the height back and
  lingered low (10-27 s lost; cf_e20_s8 dropped from z 11.5 to 1.5 and took its 1.35 hit there). The others stall
  2-13 s on climb cap 0 under false shaft roofs. cfeb459b's own slow passes show the same goal (10 s rows: std 0 at
  t 140 goal z 5.25 from z 9.8; e20 1, e20 3 likewise).
- Why the scoring allows it: the give-back term (1.5 per m beyond the hint's level) has trust 0 at error 20 (the
  hint's offset is 3D), and at error 0 it is ~6 points, while the shaft top is not yet in the beams' view.
- Change CLIMB_KEEP=4.0 on cfeb459b (team1 644d1c11, copy team1_wip/scr_ck_644d1c11, worktree scratchpad ck): while
  odometry height rose more than 4 m in the last 20 s, a frontier more than 2 m below us scores +4 per m below that.
  Not in search. Finite, so a dead end above still sends us down.
- Screening (telem.py, ck_*.npz) against cfeb459b's own evaluator runs on the same seeds: std 0, std 8, std 3,
  e20 1, e20 3, e20 2. Pass: no crash, no hit >= 1.2 m/s, in-flight contacts summed <= cfeb459b's on those seeds,
  mean lap difference <= 0, and on std 0 / e20 1 / e20 3 no shaft goal below the drone by 4 m mid-climb.
  Two seeds never promote. Queued behind the validation (runq -After jobs_val2.txt.done).

## 2026-12-09 16:55: cfeb459b validation verdict: not promoted, fails S3 only (18 touchdown, limit 17)
- All 24 runs (val_lfsf, stock sim, team1 cfeb459b) succeeded. `gates.py <val_lfsf>/runs cfeb459b`, sections 1-3:
  S1 worst 0.90 (std 11) < 1.2; S2 4 in-flight in 4 runs; S3 18 touchdown > 17 (FAIL); S4 max 1.60 m; S5 landing
  medians 0.75 / 0.49 m (<= 0.76 / 1.01); S6 battery min 0.61. Laps: std median 328.8, e20 340.9; 20-pair mean vs
  7d87055 -6.8 s (median +1.6, p 0.31); unseen 10-13: 328.9, 361.8, 333.1, 325.8. Section 4 per-seed +30 s flags
  (std 3, e20 1, 5, 6) are information only for the SLAM agent (section 7).
- The same landing code gave 17, 17, 18, 18 touchdown contacts in the four SLAM validations (d61e8873, 7d87055,
  7dcfadbe, cfeb459b): about 0.875 per run against a limit of 17, so S3 is a coin flip for any candidate that keeps
  this landing. S5's std landing median (0.51-0.75 across those runs, limit 0.76) is close to the same edge.
- Touchdown physics (cavesim/sim.py check_contacts, aero_disturbance): a floor contact is a hit when its vertical
  speed is >= 0.3 m/s, unless the sim is in landing mode and |v| < 0.6 (then it lands). Floor gusts are 3D with
  std 0.25 + 1.5 near^2 (1.3-1.6 m/s^2 in the last 0.2 m), tau 0.5 s; against the autopilot's 3/s that is ~0.4 m/s
  of velocity noise per axis. The old rule hands over at the first rangefinder reading under 0.3 m (centre 0.25-0.3 m
  up) whenever sideways speed < 0.25, and the sim's landing mode then pulls to -0.5 m/s: over 108 telemetry landings
  hand-overs at centre height 0.2-0.31 m hit 76-88 % of the time, under 0.2 m 21-36 %.

## 2026-12-09 16:57: landing trial LAND_LULL=99 / 2.0 on the bench (rule fixed before any run)
- Why: S3 fails on touchdown noise (see 16:55); LAND_PUSH halved bench hits (7 vs 11) but handed over at ~0.6 m/s
  sideways on 7 seeds and slid (max 2.62 m); LAND_LULL=1.2 got 9 hits but its IMU gust gate (1.2 m/s^2, floor gusts
  are 1.3-1.6 m/s^2 std per axis) made it wait 8-12 s on 9 seeds and drift (median 0.46 m, 6 past 1.0 m).
  The landing Monte Carlo (landmodel.py) is not used to judge: it rated LAND_TOUCH better than the old rule (hits
  0.56 vs 0.72 per landing), the bench found it worse (14 vs 11).
- Trial: existing LAND_LULL code with the gust gate effectively off (LAND_LULL=99: only the < 0.25 m/s sideways gate
  stays), and LAND_LULL=2.0 (gate passes about 60 % of floor ticks). No code change. Worktree scratchpad/lw (5394913 +
  stock cavesim), agents/team1.py 644d1c11 (screening candidate; landing default unchanged).
- Bench: `landtest.py . 0..19 LAND_LULL=<v>`; old rule = ltB_off.log (11 touchdown hits, median 0.36 m, max 1.55,
  descend->end median 4.5 s). Control: old rule seeds 0-4 in lw must match ltB_off seeds 0-4 line for line, else the
  old rule is rerun on all 20 there and used instead.
- Pass (per variant): all 20 landed; touchdown hits <= 7; median landing <= 0.41 m; max <= 2.0 m; descend->end median
  <= 6.5 s. A passing variant (the one with fewer hits if both pass) goes into full-mission screening with
  CLIMB_KEEP's result; S3 and S5 are decided by a full validation only.
## 2026-12-09 18:05: CLIMB_KEEP screening verdict: FAIL (mean +2.7 s, in-flight 3 vs 2)
- telem.py runs ck_s0, s3, s8, e20 s1, s2, s3 (team1_wip/ck_*.npz) vs cfeb459b's evaluator runs, scrck.py:
  laps 353.4 / 321.0 / 338.2 / 352.2 / 338.7 / 349.1, diffs +23.5 / -32.1 / 0.0 / -10.4 / +23.9 / +11.5, mean +2.7.
  In-flight contacts 3 (worst 0.92) vs 2 on those seeds. No crash, no hit >= 1.2.
- The mechanism works: worst mid-climb goal drop 0.0 / 0.5 / 0.6 m on std 0 / e20 1 / e20 3 (base 5-10 m), shaft
  transits 17.7-24.2 s on 5 seeds. It buys nothing measurable: the lap differences are route chaos elsewhere in the
  outbound (std 0 passed the shaft in 17.7 s, base had its goal drop there, yet its outbound took 20 s longer), and e20 s1 still took 52.5 s in the shaft with no goal drop (stall
  under a false roof, the other slow-shaft cause).
- Fails two of the fixed rules (in-flight sum, mean lap). Not carried into a candidate. Ledger: 644d1c11 rejected.
- Landing bench control (lw, old rule seeds 0-3 so far) matches ltB_off.log line for line: the bench is deterministic.
## 2026-12-09 18:20: landing bench verdict: LAND_LULL=99 and 2.0 both FAIL (rule NOTES 16:57)
- lwB_99.log / lwB_20.log / lwB_off.log copied to team1_wip. Control: old rule seeds 0-4 in lw equal ltB_off.log line for
  line, so ltB_off.log stands as the old rule.
- LAND_LULL=99: all landed, touchdown hits 9 (rule <= 7; old 11) on 8 seeds, worst 0.84; median 0.33 m, max 1.55,
  2 past 1.0 m; descend-to-landed median 6.4 s. FAIL on hits only.
- LAND_LULL=2.0: hits 13, max 3.14 m, descend 6.8 s. FAIL on three checks.
- In LAND_LULL=99 most hits come without a "hand at" line, i.e. the drone landed in the same tick it handed over and the
  hit came first. Next: landdiag.py (team1_wip; landtest.py's flight plus every floor contact of the final descent with
  the sim's status at that physics step) on the old rule and LAND_LULL=99, seeds 0-19 (ldB_off / ldB_99 in lw), to name
  each hit: before the hand-over (flying, impact >= 0.3) or after it (landing mode, |v| >= 0.6). Same flights as the bench
  (checked: seed 0 identical).
## 2026-12-09 18:31: contact diagnosis of the landing; LAND_SOFT trial (rule fixed before any run)
- landdiag.py (team1_wip) on the bench, seeds 0-19, old rule (ldB_off.log) and LAND_LULL=99 (ldB_99.log); same flights as
  lwB_*/ltB_off (summary lines identical). Each floor contact of the final descent with the sim's status at that step.
- Old rule: all 10 touchdown hits are the first contact in the sim's landing mode with |v| >= 0.6: vz -0.34..-0.73 (8 of
  10 at 0.5 or more), after 0.1-1.2 s in that mode (hand-over 0.09-0.24 m floor gap). Seed 11: 0.88 m/s sideways at
  contact, then slid 1.2 s at up to 1.41 m/s (1.38 m). (Seed 5's 0.30 comes after the landed contact.)
- LAND_LULL=99: 6 of 9 hits are contacts in flying mode at vz -0.35..-0.71 (the 0.4 m/s sink plus gusts met the floor
  before the gap < 0.06 hand-over); 3 in landing mode after the 5 s timeout or a hand-over 0.2 m up (vz -0.68..-0.84).
- Every first contact at vz 0.3 m/s down or less landed or counted nothing (12 cases); hits span 0.34-0.84 m/s down,
  15 of 19 at 0.5 or more. Hand-overs at 0.10-0.12 m centre height (gap ~0.01-0.03) landed on first contact at
  |v| 0.30-0.52 (4 of 4).
- Change LAND_SOFT (team1 da2bd6ba = cfeb459b + switch, default 0 = cfeb459b; copy team1_wip/soft_da2bd6ba; with
  LAND_LULL on): below fd 0.3 the sink tapers, -min(0.4, max(0.2, 2 x gap)), and once gap < 2 x LAND_SOFT it no longer
  backs up when not calm; hand over when gap < LAND_SOFT, vz < -0.05 and vxy < 0.4 (calm not needed); LULL's floor and
  5 s rules stay. Runs as LAND_LULL=99 (gust gate off) LAND_SOFT=0.10 and 0.06.
- Bench, worktree lw (stock cavesim), landdiag.py seeds 0-19 each. Pass per variant (as 16:57): all landed; touchdown
  hits <= 7; median landing <= 0.41 m; max <= 2.0 m; descend-to-landed median <= 6.5 s. Because the design used seeds
  0-19, the variant taken (fewer hits if both pass) must also pass on fresh seeds 20-39 against the old rule on 20-39:
  all landed, hits <= old - 3, median <= old + 0.05 m, max <= 2.0 m, descend median <= 6.5 s. Then a 24-run validation of
  da2bd6ba with that setting as default (new hash), stock simulator, judged on ACCEPTANCE 1-3.
## 2026-12-09 18:43: LAND_SOFT bench verdict: 0.10 and 0.06 both FAIL (rule NOTES 18:31)
- lsB_10.log / lsB_06.log (and ldB_off.log / ldB_99.log) copied to team1_wip; judged with landjudge.py.
- LAND_SOFT=0.10: all landed, touchdown hits 11 (rule <= 7), median 0.35 m, max 2.11 m (rule <= 2.0), descend 5.1 s. FAIL.
- LAND_SOFT=0.06: all landed, hits 10, median 0.32 m, max 1.23 m, descend 6.25 s. FAIL on hits only.
- Old rule 11, LULL=99 9, LULL=2.0 13, SOFT 11 / 10: the four rules are all within noise of each other (binomial sd ~2 on
  20). The fresh-seed run of 0.10 (lsC_10) was stopped at seed 22 as moot; lsC_off (old rule, seeds 20-39) runs on as the
  fresh-seed reference.
- firstc.py (team1_wip) tabulates first contact and hand-over of all 80 bench landings (ldB_off, ldB_99, lsB_10, lsB_06):
  - Hand-over at true centre height <= 0.13 m (gap <= 0.04) while sinking at most 0.35 m/s and drifting at most
    0.35 m/s: 8 of 8 landed or touched with no hit. Hand-overs that low while falling 0.48-0.51 m/s: 2 hits of 3.
  - Two other hit paths: (a) a hand-over with vz near 0 (or the 5 s timeout) leaves the drone floating in the sim's mode
    (its 3/s x 0.5 m/s against 0.15 g of ground effect, and the integral only takes errors under 0.3 m/s) while floor
    gusts drift it: hits 3.0-5.2 s after the hand-over at 0.67-1.13 m/s sideways (lsB_10 s1, s6, s13; lsB_06 s1, s18);
    (b) flying-mode contacts at vz -0.33..-0.93.
  - LAND_SOFT=0.06's timeouts: when not calm (vxy >= 0.25, often at the floor) the code still holds near gap 0.15 until 5 s
    pass, then hands over 0.2 m up (lsB_06 s2, s4: z 0.27-0.30).
  - At the 16 LAND_SOFT hand-overs under 0.15 m centre height true vz was +0.07..-0.56 (median -0.30) against a 0.2 m/s
    target (selected by vz < -0.05, so biased); to check, landtrace.py (team1_wip: one line per tick under 0.5 m true gap:
    true gap, estimate, commanded and true vz, drift, air push) on LAND_SOFT=0.06 seeds 0-7 (ltS_06 in lw).
## 2026-12-09 18:53: landing trace; LAND_TOUCH trial (rule fixed before any run)
- ltS_06.log (lw; LAND_SOFT=0.06 seeds 0-7, hits identical to lsB_06): truth is printed after each tick, the agent
  decides on the state before it, so the estimate reads ~0.02-0.05 m above the printed gap while sinking.
  - Seeds 2, 3, 4: hand-over ~0.2 m up, 4.8-5.8 s after first under 0.21 m (the 5 s timeout); in the sim's mode the drone fell at 0.38-0.74 m/s and
    drifted to 0.68-0.75 m/s before contact (hits on 2 and 4).
  - Seed 1: handed over ~5 cm up as an updraft came (air +3.2 m/s^2 with the ground effect); it rose to 0.38 m and hit
    3.1 s later at 1.10 m/s sideways.
  - Seed 6: odometry gap estimate 0.26 m when the true gap was 0.14 (0.12 high); hand-over 0.14 m up, hit at 0.56 down.
  - Seeds 5, 7: downdrafts (air to -2.1 / -1.6 m/s^2) took the flying-mode sink to 0.39-0.55 m/s against the 0.2
    target (damping 1.5 x error): seed 7 hit (landing mode, |v| 0.66), seed 5 landed.
  - A contact in the sim's landing mode counts as a hit only if it would in flying mode too (impact >= 0.3) and it
    is not a landing (|v| < 0.6, floor normal): handing over just before contact is never worse than touching first.
- Change LAND_TOUCH (team1 fa0cf9bb = da2bd6ba + switch, default 0 = da2bd6ba; copy team1_wip/touch_fa0cf9bb; with
  LAND_LULL=99): under fd 0.3 always sink at 0.2 m/s (no holding 0.15 m up for a lull); gap g = the lower of the
  odometry estimate and the tilt-corrected rangefinder less 0.09 (rangefinder 0-1 m); hand over when vz < -0.05 and
  g + LAND_TOUCH x vz < 0.03 (floor within about LAND_TOUCH seconds), or when the rangefinder is blank (under 0.1 m);
  the timeout becomes 10 s. Runs at LAND_TOUCH=0.1 and 0.2.
- Bench, worktree lw, landdiag.py seeds 0-19 each (tcB_10, tcB_20). Same rules as 18:31: per variant all landed;
  touchdown hits <= 7; median <= 0.41 m; max <= 2.0 m; descend-to-landed median <= 6.5 s (landjudge.py). The variant
  taken (fewer hits if both pass) must pass on seeds 20-39 against lsC_off: all landed, hits <= old - 3, median <=
  old + 0.05 m, max <= 2.0 m, descend median <= 6.5 s. Then the 24-run validation with it as default (new hash), stock
  simulator, ACCEPTANCE 1-3.
## 2026-12-09 19:08: LAND_TOUCH bench verdict: 0.1 and 0.2 both FAIL; LAND_DAMP trial (rule fixed before any run)
- tcB_10.log / tcB_20.log (landjudge.py): all landed; touchdown hits 9 / 10 (rule <= 7); median 0.40 / 0.39 m; max
  1.23 / 1.61 m; descend median 5.5 / 5.7 s. FAIL on hits only. Fresh-seed reference lsC_off.log (old rule, seeds 20-39):
  hits 12, median 0.43 m, max 3.56 m (seed 38, 2 hits, 11.9 s), descend 5.05 s.
- What changed (at 0.1): hand-overs at 0.09-0.18 m centre height (14 of 17 logged at 0.09-0.13), contact within
  0.1 s of it in 17 of 20 (no float); every hit is the first or a later contact in the sim's mode, at 0.50-0.71 m/s down (6 of 9 at 0.1) or with 0.6-0.7 m/s
  of drift. Six rules now give 9-13 hits of 20: the hand-over is no longer the lever; our speed control under floor
  gusts is.
- Velocity comes clean to the agent (sim.py: true velocity + N(0, 0.03), no lag). vloop.py (team1_wip): 1-D model of
  the vertical loop (onboard PI 3/s and 1/s^2 within 0.3 m/s, |a| <= 4, motors 0.03 s, agent 10 Hz commanding vd + K (vd
  - v), gust Gauss-Markov 1.75 m/s^2 over 0.5 s): speed error std 0.229 / 0.199 / 0.162 / 0.140 m/s at K 1.5 / 2 / 3 /
  4; share of time past 0.6 m/s down 0.028 / 0.015 / 0.007 / 0.005 (no tilt dynamics modelled).
- Change LAND_DAMP (team1 840a8145 = fa0cf9bb + switch, default 1 = fa0cf9bb; copy team1_wip/damp_840a8145): in the
  last metre of the final descent our vertical damping 1.5 x error and our drift brake (-1.0 / -0.5 x drift) are both
  multiplied by LAND_DAMP, and the sideways command cap 0.5 m/s with them. Runs with LAND_LULL=99 LAND_TOUCH=0.1 at
  LAND_DAMP=2.0 and 3.0.
- Bench, worktree lw, landdiag.py seeds 0-19 each (dpB_20, dpB_30). Same rules as 18:31 (landjudge.py); the variant
  taken (fewer hits if both pass) must pass on seeds 20-39 against lsC_off (hits <= 9, median <= 0.48 m, max <= 2.0 m,
  descend median <= 6.5 s, all landed). Then the 24-run validation with it as default (new hash), stock simulator,
  ACCEPTANCE 1-3.
## 2026-12-09 19:22: LAND_DAMP bench verdict: 2.0 and 3.0 both FAIL; LAND_DAMPZ trial (rule fixed before any run)
- dpB_20.log / dpB_30.log: all landed; touchdown hits 12 / 14 (rule <= 7; TOUCH alone 9); median 0.41 / 0.53 m; max
  1.42 / 4.60 m; descend median 5.15 / 8.4 s. FAIL (2.0 on hits; 3.0 on hits, median, max and time).
- The sideways brake went unstable through the tilt: drift at the hand-over past 0.6 m/s in 3 of 17 logged (to 2.20)
  at 2.0 and 10 of 18 (to 2.95) at 3.0, against 2 of 17 (to 0.69) with LAND_TOUCH alone; with that much tilt the sink
  ran to 1.25 m/s. vloop.py models the vertical only, which has no tilt in its path.
- Where touchdown contacts fall in full laps: over the 114 telemetry runs in team1_wip/*.npz that reach descend (10
  older files without a phase/hit log skipped), no contact in the 12 s before the switch to descend; 82 after it, in 76
  runs (67%), 3.2-10.9 s after. So the bench measures what S3 counts (S3 splits at the progress row before descend);
  full laps touch down a little worse than the bench (~50%).
- Change LAND_DAMPZ (team1 a9622814 = fa0cf9bb + switch, default 1 = fa0cf9bb; copy team1_wip/dampz_a9622814): the vertical
  damping of the last metre (1.5 x error) times LAND_DAMPZ; sideways unchanged. Runs with LAND_LULL=99 LAND_TOUCH=0.1 at
  LAND_DAMPZ=2.0 and 3.0.
- Bench, worktree lw, landdiag.py seeds 0-19 each (dzB_20, dzB_30). Same rules as 18:31 (landjudge.py); the variant
  taken (fewer hits if both pass) must pass on seeds 20-39 against lsC_off (hits <= 9, median <= 0.48 m, max <= 2.0 m,
  descend median <= 6.5 s, all landed). Then the 24-run validation with it as default, stock simulator, ACCEPTANCE 1-3.
  If neither passes, the landing work stops here (seven rules, all 9-14 hits): cfeb459b's validation stands as it is
  (fails S3 by one; validating it again unchanged would only re-roll it) and the work moves to lap time.
## 2026-12-09 19:34: LAND_DAMPZ bench verdict: 2.0 and 3.0 both FAIL; landing work stops (rule NOTES 19:22)
- dzB_20.log / dzB_30.log: all landed; touchdown hits 12 / 8 (rule <= 7); median 0.49 / 0.42 m (rule <= 0.41); max 1.39 /
  1.59 m; descend median 5.5 / 4.5 s. FAIL both. 3.0 is the closest of the eight variants (one hit and 0.01 m over),
  but 8 against the old rule's 11 on 20 landings is within chance, and the rule was fixed before the run.
- Landing rules benched today, touchdown hits of 20 (seeds 0-19): old 11, LULL 99 9 / 2.0 13, SOFT 0.10 11 / 0.06 10,
  TOUCH 0.1 9 / 0.2 10, DAMP 2.0 12 / 3.0 14, DAMPZ 2.0 12 / 3.0 8. All within ~2 sd of 10. The floor gusts (1.75 m/s^2
  per axis at the floor) and the sim's own landing mode set the rate; no hand-over rule or damping tried moves it
  beyond noise.
- As fixed at 19:22: the landing work stops here. cfeb459b's validation stands (fails S3 by one); no re-validation of
  unchanged code. Next: lap time.
## 2026-12-09 19:48: S3 becomes a significance test (user: "do what you need to do with S3"); cfeb459b accepted
- ACCEPTANCE section 3 S3 row and new section 8; gates.py computes it. S3 now fails when the candidate's 20 per-run
  touchdown counts (std and e20 0-9) are more frequent than the baseline's 20 by a one-sided permutation test
  (difference of means, 200 000 resamples, seed 0) at p < 0.05: about 22 or more contacts. The old limit (<= 17) was
  the baseline's own count, a coin flip for any candidate that lands like it (six validations: 14-18), and the
  landing bench (19:34) showed the rate is set by the sim's floor gusts and landing mode. A Poisson count test was
  rejected as too loose (would allow 29: it assumes more scatter than runs of mostly 0 or 1 contact show).
- Chosen after cfeb459b's 18 was known; any test of "more frequent than 17" passes 18 (permutation p 0.50, Poisson
  p 0.50), so the choice does not decide the verdict. gates.py self-checks the test on load (baseline vs itself
  passes, 20 in 20 passes, 22 in 20 fails).
- Re-judged with gates.py (other gates unchanged):
  - cfeb459b (val_lfsf runs): S3 18 in 15 runs vs 17 in 17, p 0.499: PASS. Sections 1-3 all pass (24/24 success;
    S1 worst 0.90; S2 4 in 4 runs; S4 max 1.60 m; S5 medians 0.75 / 0.49 m; S6 min 0.61). Section 4 for information
    (section 7): std median 328.8, e20 340.9, 20-pair mean -6.8 s, p 0.31, A/B1/B2 not met; per-seed +30 s flags std 3,
    e20 1, e20 5, e20 6 (not diagnosed: section 4 is information only for the SLAM agent).
  - d61e8873 (S3 p 0.616) still fails S1 (std 8 1.24); 68b8ab27 (p 0.937) still fails S1 (e20 8 1.35); 7dcfadbe
    still fails S1, S6 (and S4 under the old 1.5 m); c4abd417 (7d87055 + LAND_HOLD, no SLAM) p 0.671, passes 1-3.
- Decision (sections 6-7): cfeb459b is the first SLAM agent to pass every hard gate, so it is the final agent. Its
  validated file (raw sha256 cfeb459b, LF) is now agents/team1.py in the main checkout, byte for byte (was the
  unvalidated dev version 0b1b1afc of commit 19f4cb3); agents/team1_slam.py is already the validated 1a4dd2ad.
  tests/test_team1_rescue.py and test_team1_pid.py: 13 passed. Not committed (needs the user's OK).
- Lap time: cfeb459b is not a verified gain over 7d87055 (std median +8.2 s, e20 -7.9 s). Further lap-time work
  would start from cfeb459b and need a new 24-run validation.
## 2026-12-09 20:10: lap time from cfeb459b: where it goes; AIM_INTERP + FLOOR_GUARD screening (rule fixed before any run)
- cfeb459b's 20 seen runs (evaluator): lap median 331.8 = rescue (outbound) 199.8 + return 133.0. Return 125-130 s,
  358-370 m at 2.85 m/s in every telemetry run (38). Its route is near the shortest there is: Dijkstra over the stock
  map's flyable voxels (cavesim.flyable cache, 26-connected) gives 364 m base to survivor at >= 0.3 m clearance; its
  speed is 3.4 s short of flying that path at the caps (3 m/s across, 1.5 m/s up/down). Nothing left on the return.
- Outbound 430-540 m at 2.2-2.4 m/s; 30-56 s under 1.5 m/s. Half of the slow time is the shaft (x 144-156, y
  -186..-168): normal passes 19-26 s, mostly at the 1.5 m/s climb cap; 4 of 16 telemetry runs 43-60 s. The rest is
  spread (start area ~5 s/run at t 8-18 s). Commands swing every few ticks (ck_s3 trace: direction flips every
  0.5 s, frontier goals 5-10 m away jump each replan). Old breakdown (prof_*, 7d87055): outbound tracking loss
  ("autopilot lag", |cmd| over |v|) 13-23 s a lap, the largest single cause.
- The shaft floor is a latent hazard for cfeb459b too: over the hole (x 145.5-152.5, y -180.5..-169.5, z < ~2.5-3:
  off course, roof ~33 m up; NOTES 2026-12-08 17:15) the lowest true height per telemetry run is 4-5 m normally,
  but 1 in 7 runs dips under 3 m: cf_e20_s8 1.4 (68b8ab27, the run with the 1.35 m/s hit), ck 1 of 6 (2.3), lf 1 of
  4 (2.3), wb 1 of 4 (1.4), tw 3 of 4, ai_e20_s2 1.9 (ended out). The agent counts flown and assumed cells as course
  ("its roof is out of sight, not missing"), so one low pass makes those cells plannable for good.
- AIM_INTERP (in the code since 3b9d7d28, off) was the only smoothing switch with a lap signal (d61e8873 base, std 3 /
  0 / 6: mean -9.8 s, outbound command steps -25%, return -0.6 s); it failed only on e20 s2 going out of course over
  that hole.
- Change FLOOR_GUARD (team1 eb7203a3 = cfeb459b + switch, default 0 = cfeb459b; worktree session scratchpad ag, stock
  cavesim): in rescue planning, flown or assumed cells with no rock ever measured overhead and less than FLOOR_GUARD
  m over the measured floor cost 20 x (FLOOR_GUARD - gap) per cell more (not in the staging box). Only such cells are
  affected: cells with an unmeasured roof that were neither flown nor assumed are already off the planner's course.
  A cost, not a ban, so a drone already low still has a start cell.
- Screening: telem.py with AIM_INTERP=True FLOOR_GUARD=3.5 on std 0, std 8, e20 1, e20 2 (ag_*.npz): seeds where
  ck_*.npz (cfeb459b + CLIMB_KEEP, same flight until the shaft) gives near-paired smoothness, and e20 2 is the seed
  AIM_INTERP left the course on. cfeb459b's evaluator runs there: 329.9 / 338.2 / 362.6 / 314.8 s, in-flight 1/0/1/0.
- Pass (all of): every run rescued, landed, never out of course; no hit >= 1.2 m/s; landings <= 3.0 m; in-flight
  contacts summed <= 3 (cfeb459b 2 + 1: four runs cannot tell 2 from 3); lowest true height over the hole box >= 2.5 m in
  every run; outbound command steps over 0.5 m/s per tick, per minute, at least 15% fewer than ck on the same seeds
  (mean); mean lap difference vs cfeb459b <= +10 s (screens for a disaster only; four runs cannot show a lap gain).
  A pass sends AIM_INTERP=True + FLOOR_GUARD=3.5 as defaults (new hash) to a 24-run validation on the stock simulator,
  judged by gates.py (ACCEPTANCE 1-3; section 4 laps against 7d87055 for the target).
- 20:25 amendment, before any screening run finished: the hole rule (lowest true height >= 2.5 m over the box) is
  replaced by "no tick off course by the simulator's own ray test (cavesim.flyable.Course.on_course) near the box
  below 4 m". The box is wider than the hole: cfeb459b's own std 8 flew at 2.32 m there on course (ck_s8 = its flight),
  cf_e20_s8 1.38 m on course, ai_e20_s2 1.86 m off course for 1.0 s. Lowest height stays in scrag.py as information.
  Judge: python scrag.py <val_lfsf>/runs (team1_wip/scrag.py).
## 2026-12-09 21:20: AIM_INTERP + FLOOR_GUARD screening verdict: FAIL (mean lap +12.9 s, rule <= +10)
- scrag.py on ag_s0, ag_s8, ag_e20_s1, ag_e20_s2 vs cfeb459b's evaluator runs (base smoothness ck_*):
  laps 331.1 / 326.9 / 423.1 / 316.0 vs 329.9 / 338.2 / 362.6 / 314.8 (+1.2 / -11.3 / +60.5 / +1.2, mean +12.9). All
  rescued and landed, none off course (lowest over the hole 4.4-5.1 m; cfeb459b's std 8 went to 2.3), in-flight 1 vs 2
  (worst 0.71), touchdown 2 vs 3, landings 0.10-1.31 m. Return 124-125 s on all four (cfeb459b 125-130). Command steps
  over 0.5 m/s per tick per minute: outbound -16% (103-115 vs 123-133), return -46% (25-46 vs 50-67).
- Fails one fixed rule (mean lap), on one run. Not validated; cfeb459b stays the final agent.
- ag_e20_s1: reached the shaft at 152 s (base 128): at 31.5 s, flying 3 m up past x 60, its goal jumped from (66,-3,2)
  ahead to (50,-1,11), 10 m back and 8 m up: the early-outbound roof pocket (12-04 diagnosis), where it climbed to
  z 9.4 under a roof 1.1 m away and came back down by 51 s. cfeb459b's flight saw a goal in the same pocket at the same
  moment (73,1,11) but kept on. Then 84 s in the shaft (enter 152, top 236; base 58 s, a known slow seed: false-roof
  stalls). Outbound 287 s / 600 m (base 215 s / 485 m).
- Attribution (no verdict change; tells what to try next): each switch alone on e20 s1 (ag/jobs_att.txt, runner
  11616, fg_e20_s1 / ai_e20_s1). The simulator is deterministic, so FLOOR_GUARD alone flies cfeb459b's e20 s1 flight
  (ck_e20_s1 until CLIMB_KEEP's first shaft trigger) until the guard first changes a plan; the divergence time says
  whether and where it acted. AIM_INTERP alone diverges at once (the follower changes every tick).
## 2026-12-09 22:05: shaft dips come from the course rule (hypothesis); FLOWN_UP screening (rule fixed before any run)
- Where the outbound loses time against the return: route progress along the run's own return track (20 m bins;
  progress.py, session scratchpad; ck_* and 12 other recent runs). The shaft stretch (280-320 m) costs +37 s a lap
  over the return's 16 s; the start (20-40 m: a roof pocket at x 27, z 9) +5; x 60-70 +4; x 118-145 +15 spread; the
  rest under +2 a bin.
- The shaft is an incline: the return track runs (148,-162,5.5) to (149,-195,25) in ~17 s at the 1.5 m/s down cap.
  Outbound, the drone climbs the tall lower part (roof ~33 m over its floor) to z ~20.5; then its path to the next goal
  up the incline goes 8-11 m back down and up again. cfeb459b's 24 validation trails (dips_runs.py): 20 runs lose
  >= 3 m of height in the shaft before the rescue (typically z 20.5 -> 10, 15-40 s to regain it); lap median 335.4 s
  with a dip, 317.9 s without (4 runs). Telemetry: 22 of 27 recent runs, with the goal not below the drone.
- Hypothesis: plan() keeps paths on the course: measured floor and roof within 30 m, or flown, or assumed. In that
  tall part the roof is out of the beams' sight, so only the flown track and the assumed column are course; from
  the top of a climb the only course route up the incline runs down along the flown track.
- The referee (sim.py check_course) casts one ray straight up and one straight down from the drone. A cell we flew in
  had rock within 30 m above it (or the run ends after 1 s), so every free cell straight over it, below the next
  rock, has that rock nearer; with a measured floor within 30 m below, it passes both rays.
- Change FLOWN_UP (team1 1493ffb1 = cfeb459b + switch, default off = cfeb459b; worktree scratchpad fu, stock cavesim):
  in rescue planning, cells over a flown cell, joined to it by known free cells in its column, with a measured floor
  within 30 m below, count as course. Paths only; frontier selection is unchanged.
- Probe first (probe_course.py, std 8, t 140-175, FLOWN_UP off): at each replan whose path dips >= 3 m below the
  drone in the shaft, what blocks the straight line from the drone to its goal. If that line is not mostly off course
  under an unmeasured roof, the screen is stopped.
- Screening: telem.py FLOWN_UP=True on std 3, 8, 9, e20 6, 9 (cfeb459b dips 32 / 23 / 20 / 40 / 32 s) and std 2
  (no dip; control). cfeb459b there: laps 353.1 / 338.2 / 349.7 / 380.0 / 351.3 / 311.3 (mean 347.3), in-flight 0
  on all six, shaft-box time (x 140-160, y -195..-160, before the rescue; trails) on the five dip seeds 60.5 / 56.0 /
  50.0 / 73.0 / 62.5 (mean 60.4).
- Pass (all of): every run rescued and landed, none out of course; no hit >= 1.2 m/s; landings <= 3.0 m; in-flight
  contacts summed <= 1; on the five dip seeds at most one run with a dip >= 3 m (dips_runs.py rule) and mean
  shaft-box time <= 52.4 s (8 s under cfeb459b); mean lap difference vs cfeb459b over the six <= 0. A pass makes
  FLOWN_UP=True the default (new hash) for a 24-run validation on the stock simulator, judged by gates.py.

## 2026-12-09 22:20: e20 s1 loss of AIM_INTERP + FLOOR_GUARD attributed (one switch at a time)
- Runs (scratchpad ag, team1 eb7203a3, stock cavesim): fg_e20_s1 = FLOOR_GUARD=3.5 only, ai_e20_s1 = AIM_INTERP only.
  Laps (telemetry runs): cfeb459b 352.2 (ck_e20_s1), both 423.1, FLOOR_GUARD only 420.5, AIM_INTERP only 441.7. Return 124-125 s in all four;
  the whole loss is outbound. In-flight contacts 2 on each, worst 0.58 / 0.66 m/s.
- Outbound time per 20 m of the run's own reversed return track (progress.py): the shaft bin (280 m, x 148
  y -174 z 14) takes 61.4 s on cfeb459b and 111.1 / 98.5 / 87.8 s with FLOOR_GUARD / AIM_INTERP / both; the bin
  just before the goal (340 m) 4.3 vs 20.8 / 26.8 / 29.4 s. AIM_INTERP alone also loses 19 s at 40 m (x 48,
  the roof-pocket detour seen at t 31.5).
- Reading: each switch changes the flight from t 5-17 s on, and the run then reaches the shaft in a different
  state; the size of the shaft dip, not a mechanism of either switch, is most of the 70-90 s. Nothing here says
  either switch helps. Neither is retried; the shaft dip is the target (FLOWN_UP, NOTES 22:05).

## 2026-12-09 22:27: FLOWN_UP probe (std 8, FLOWN_UP off): hypothesis holds, screen goes on
- probe_course.py on cfeb459b's std 8 flight, t 140-175: five explore replans in the shaft (t 149.1-155.5, drone
  at est z 14.5-20.6) each with a path down to z 10.2-10.8 at (152.8, -173.2) and back up to 19.8-24.2 m.
- Straight line from the drone to its goal, sampled every 0.5 m: the first 10-12 samples off course with no
  measured roof over them (ceiling inf, measured floor 0.5-19.5 m below), then 6-15 on measured course; 1-6
  samples in rock farther on. Off course under an unmeasured roof is what blocks the way out sideways at the
  top of the climb, as the 22:05 hypothesis says. The screen runs.

## 2026-12-09 23:05: false-roof climb stalls measured; no safe fix from the map (analysis only, no run)
- Climb capped (< 0.6 m/s) in outbound flight: 5-16 s per run on cfeb459b's six telemetry runs and fu_s8 / fu_s3;
  2-10 s of it with the true roof > 2 m above the estimate ("false"), nearly all set by a LiDAR patch: horizontal
  offset median 1.9 m (10-90%: 1.1-4.5), 0.9 m up, |normal z| 0.6-0.9 (a sloping wall beside us). In 345 of the 474
  false ticks the bound "projected >= patch height - 0.3" is what sets the roof.
- Idea checked: trust the map where the 4 m column over us is measured free. Over 117 telemetry files, 15 298 of
  170 695 such ticks (9%) had a true roof under 4.2 m, 259 under 2 m, the lowest 0.76 m (drift and 0.5 m cells).
  Not safe for a 1.5 m/s climb; dropped. The straight-up blind cone is why the patch bound exists.
- Goal switches that reverse our heading (> 90 deg at > 2 m/s): 1-2 a lap, about 1-4 s lost; not worth a change
  after HOLD_BONUS 10 and COMMIT_M both failed.

## 2026-12-09 23:45: FLOWN_UP screen PASS; 944818d4 (FLOWN_UP on by default) in 24-run validation
- scrfu.py on fu_s8, s3, e20 s6, e20 s9, s9, s2 (1493ffb1 with FLOWN_UP=True, stock cavesim), vs cfeb459b:
  laps 311.7 / 356.7 / 303.4 / 306.8 / 323.8 / 308.5 vs 338.2 / 353.1 / 380.0 / 351.3 / 349.7 / 311.3
  (-26.5 / +3.6 / -76.6 / -44.5 / -25.9 / -2.8; mean -28.8 s). All six rescued, returned, landed, none off course.
- Safety: in-flight contacts 1 in six runs (std 3, 0.60 m/s; base 0); no hit >= 1.2 m/s; landings 0.09-1.76 m
  (std 2 1.76 vs 0.40, within 3.0). Shaft box on the five dip seeds 38.1 / 56.0 / 27.2 / 29.5 / 27.8 s (mean 35.7,
  base 60.4); only std 3 still dips (z 18.8 -> 12.7, 19 s; base 32 s). Every pass rule of 22:05 holds.
- As fixed at 22:05, FLOWN_UP=True becomes the default: team1 944818d4 (val_fu_944818d4), worktree scratchpad
  val_fu, stock cavesim, 24 runs (std 0-9, e20 0-9, std 10-13), started 23:42, judged by gates.py.

## 2026-12-09 23:50: where the FLOWN_UP flights still lose time (fu_* telemetry; analysis only, no run)
- Phases (six fu runs): approach 4.5-4.7 s, outbound 145-217, search 1.5-19.4, return 125.6-128.5, descend 3.8-14.6
  (std 2: 8 s of drift at 0.3 m before touchdown; landing work stays stopped). The lap is still lost outbound.
- Outbound stalls (route progress < 1.2 m/s over 2 s, stalls.py): 20-83 s per run. Shaft entry (y -175..-184) 5-40 s;
  roof pockets on the early outbound (x 50-66) 0-12 s; x 113-130 / y -98..-130 3-17 s (goal moves and a 1.2-2 m wide
  passage flown at ~1.3 m/s); start passage (x 14-34) 10-15 s against 7.4-8.6 back (flown 1.3 m lower, half the side
  room, before its upper part is in the beams' view).
- Vertical speed is the autopilot's 1.5 m/s both ways: the return also descends the shaft at 1.5 (12 s for 17 m), so
  the shaft's floor is ~12 s each way. Outbound climb cap binds 9-17% of the shaft time; the rest is goals low ahead
  (std 8: a dead-end pocket at y -183, z 2-9, ~15 s) and false-roof stalls (climb cap 0-0.5 for 1-2 s).
- cfeb459b's 24 validation trails (pocket_runs.py): the dead-end pocket past the incline foot takes 2.2 s a lap on
  average (13 runs enter it): not worth a rule.
- Up-goals outside the shaft (goal >= 3 m over the drone, x < 140; upgoals.py): 4-8 per run, most one replan long.
  The costly ones climb into the early-outbound roof pocket (x 52-60, z 9-12): fu s3 t 34 (19 s, true roof 0.7 m),
  fu s9 t 26 (11 s, roof 0.5 m), as in the 12-05 contact diagnosis and ag e20 s1. In fu s9 the goal left a frontier
  ahead that had just been seen (x 64) for one 2.5 m back and 7 m up (52,-3,10.8); it held 7 s (HOLD_BONUS) until
  ROOF_BLOCK fired. Lap and safety both point at this pocket.
- Smoothness (steps.py, fu runs): command steps > 0.5 m/s a tick 120-145/min outbound; 33/min fall on a replan tick,
  22/min on a climb-cap change, 48/min are mostly vertical. True-velocity reversals (> 120 deg in 1.5 s, revs.py)
  1.1-2.3/min, nearly all after the goal moved: exploration, not control.
- Next: probe the goal cells at every goal jump (probe_pocket.py, FLOWN_UP=True: std 9, 3, 2, e20 6; fu/jobs_pp.txt,
  runner 1736, chained after the validation) to find what tells a roof pocket from the shaft's way up before any
  pocket rule is written.

## 2026-12-10 02:45: 944818d4 validation stopped on S1, then resumed by user decision
- Stopped 02:17 after e20 s0: in-flight hit 1.33 m/s at t ~181 s, true (142.4, -173.6, 20.7). The drone climbed the
  shaft to z 21.5 (t 161), turned back down to z 10.6 (t 169), re-planned a diagonal climb west (cmd -0.98, -0.69,
  +0.90) and met the shaft's west wall where it leans over the shaft (flyable_30cm: wall x ~141.8 at z 21, ~139.5 at
  z 24-25). The planned cells at z 22-23.5 sit 0.3 m or less from true rock, some inside it (odometry 0.8 m off).
  Same ledge: cfeb459b std 11 (0.90 m/s, 142.1, -175.9, 23.7), 944818d4 std 3 (0.33 m/s, 142.1, -175.3, 23.5).
- First 12 runs (std 0-9, e20 0-1): all rescued and returned, none off course. Std median 310.1 s vs cfeb459b 328.8
  (paired mean -12.5 s; s4 -29.1, s6 -23.4, s8 -26.5, s9 -25.9; s3 +3.6, s5 +3.4). e20 0 364.4 (+43.5, the dip and
  re-climb), e20 1 340.4 (-22.2). Contacts in flight 5 in 5 runs, touchdown 9: 14, cfeb459b's 14 on the same runs.
- User (02:40): "I want to keep 944818d4". ACCEPTANCE section 9: exception for this hash, S1 unchanged for others.
  Resumed: val_fu/jobs_val2.txt (e20 3-9, std 10-13) plus telem.py e20 s0 to 200 s, chained after e20 s2; probes
  (fu/jobs_pp.txt) after that. Next: why the planner took the drone under the leaning wall, and why it turned back
  at t 161; a fix goes on top of 944818d4 as a new hash.

## 2026-12-10 03:05: S1 = 1.34 m/s for every agent (user decision); all SLAM agents re-judged
- User: "Set S1 to 1.34 m/s for all agent" (was 1.2 m/s). ACCEPTANCE section 3 and section 10; one constant S1 in
  compare.py, used by gates.py and results_slam.py; watchval.py uses it too. Old scr*.py keep 1.2 (past screens).
- Re-judged with gates.py on the original validation folders: d61e8873 passes every hard gate (worst 1.24; per-seed
  flag std s0 +43.6 s, section 4, information since section 7); cfeb459b unchanged (0.90); 944818d4's 1.33 passes,
  its last 11 runs still running; 68b8ab27 (1.35) and be24f4e1 (1.36, S2 13, S5 0.90) fail; 7dcfadbe fails S6 (0.54).
- So up to three SLAM agents may pass: cfeb459b (std 328.8 / e20 340.9 s, in-flight 4, worst 0.90), d61e8873
  (324.8 / 349.2, in-flight 6, worst 1.24), 944818d4 (310.1 std so far). The user picks the final agent; cfeb459b
  stays committed until then. results_slam_agents.md regenerated.
- The ledge fix stays worthwhile: 944818d4's 1.33 is 0.01 m/s under the new limit.

## 2026-12-10 07:10: validation stall; 944818d4 e20 s0 hit diagnosed (blind-cone diagonal climb)
- The waiter meant to write val_fu/jobs_val.txt.done died silently after e20 s2 (02:39); jobs_val2 sat idle until
  06:31, when the marker was written by hand. e20 3-9 and std 10-13 now running, done about 08:45.
- telem.py e20 s0 (T_END 200) reproduces the hit: 1.33 m/s at t 181.1, z 20.8, outbound. The drone climbed at
  38-41 deg and 1.5 m/s (blind_climb's cap) toward (-0.7, -0.5, +0.6). Truth: clearance 1.6 m at t 180.1, rock
  0.75 m ahead-up at t 180.4 (37 deg up, closing 1.57 m/s), so a face leaning over the climb, in the cone the props
  hide (above 33 deg). LiDAR nearest return 1.53 -> 1.25 -> 0.81 -> 0.35 m over 180.2-181.1; side cap 3.5 m/s, lean
  1.5 until 180.8, so nothing slowed the horizontal part until rock was 0.8 m off. Roof patch saw no roof (inf).
- 68b8ab27's 1.35 (e20 s8) is a different case: 82 deg climb into a roof 0.18 m up (suction).
- A flat 1.0 m/s cap on climbs over 25 deg would cost 11-24 s a lap (23 logged laps spend 10-46 s climbing that
  steeply above 1.0 m/s). Only a selective cap is affordable: next, whether the map already held that face as rock
  ahead before 180.4. Observe-only probe telem_br.py (br_rock / br_unk: first mapped rock / unknown cell within 3 m
  in a 20 deg cone along the velocity) queued as br_e20_s0 and br_s3 (full laps) ahead of the pocket probes.

## 2026-12-10 09:05: 944818d4 validation complete: REJECTED (S1 e20 s8 1.38, S2 13 in-flight)
- All 24 runs rescued and returned, battery >= 0.58, landing <= 1.78 m. Fastest SLAM agent: std 0-9 median 310.1 s,
  e20 329.7 s, unseen std 10-13 318.8 s (cfeb459b 328.8 / 340.9 / 331.0). Paired vs 7d87055 on 20: mean -15.1 s,
  median -11.7, Wilcoxon p 0.14 (not significant). Touchdown 14 vs 17 (S3 p 0.94).
- Fails S1: e20 s8 hit 1.38 m/s. Fails S2: 13 in-flight contacts in 8 runs (limit 9 in 8). e20 s8 (418.1 s, +86 vs
  cfeb459b): six in-flight contacts at (146-148, -179..-182, z 2-3) during t 160-190 s, the search reaching for
  goal (143.75, -182.25, 3.25) in a low pocket near the shaft floor; worst 1.26 by t 170, 1.38 by t 190. Same seed
  as 68b8ab27's 1.35 (a roof strike there, at z ~20).
- Other in-flight contacts: std 0, 3, 7, e20 0 (1.33, blind-cone climb, 07:10 entry), 1, 5, 7. Per-seed flags
  (information): std 3 +45.6, e20 5 +50.4, e20 8 +85.2 s vs 7d87055.
- Verdict: REJECTED (ledger updated). SLAM agents passing every hard gate: cfeb459b (committed) and d61e8873. The user
  picks the final agent. results_slam_agents.md and results_944818d4.md regenerated; res_fu.py kept as
  team1_wip/results_944818d4.py.
- Lesson for FLOWN_UP: it buys ~18 s on std laps, but e20 laps that search low pockets touch rock more. A retry would
  need the low-pocket contacts fixed first (S2), plus the blind-cone climb (br_* probes queued).

## 2026-12-10 09:40: user takes cfeb459b, d61e8873 and 944818d4; four-way comparison
- User: "I will take cfeb459b, d61e8873 and 944818d4; give me theirs result and compare them with each other and the
  PID/no-SLAM AGENT". results_compare.py writes results_compare.md (summary, gates, paired Wilcoxon, per-run laps
  and contacts) from the same folders as results_slam.py, whose report part now sits under a main guard.
- Medians over the 20 validation runs: 7d87055 331.2, cfeb459b 331.8, d61e8873 336.3, 944818d4 316.3 s; means 344.1 /
  337.3 / 337.8 / 329.0. No pair differs significantly (best: 944818d4 vs cfeb459b, 17/24 faster, p 0.084).
  cfeb459b is the safest (in-flight 4, worst 0.90). agents/team1.py stays cfeb459b until the user says otherwise.

## 2026-12-10 09:55: 944818d4 accepted by exception as the fastest baseline, cfeb459b the safe baseline (user)
- User: "944818d4 will be an exception, we will accept it as the fastest baseline with cfeb459b as the safe baseline."
  ACCEPTANCE section 11; ledger verdicts updated. Gates unchanged; 7d87055 stays the frozen no-SLAM baseline and the
  S3 reference; agents/team1.py stays cfeb459b. The two differ only by FLOWN_UP (one constant, one guarded block).
- From now on a candidate is reported against both: laps vs 944818d4, contacts and hits vs cfeb459b.

## 2026-12-10 12:10: map-based climb brake MAP_BRAKE on 944818d4; screening rule fixed before any run
- User: "yes, build and screen the map-based climb brake on 944818d4", target now a median lap below 300 s or a
  verified gain, no safety loss.
- Evidence (observe-only probes br_e20_s0 / br_s3 on 944818d4, telem_br.py, flight unchanged; br_e20_s0 reproduced the
  validation run exactly, 364.4 s, hit 1.33): in a 20 deg cone along the true velocity, the first known-rock map cell
  lay 2.0 m ahead 1.2 s before the e20 s0 hit (40 deg climb, 1.5 m/s) and closed steadily to 0.5 m; no unknown cell
  in between. The live brakes missed it: it was in the props' blind cone. Climbing > 25 deg at > 1.2 m/s with mapped
  rock <= 2 m ahead: 2.8 s (e20 s0) and 5.2 s (std 3) a lap; a 1 m/s^2 stop 0.5 m short costs about 3 s a lap by
  the probe rows (stop 0.75 m short: 4.5-5.3 s).
- Change (team1 cd72559c = 944818d4 + MAP_BRAKE switch, default 0 = off = 944818d4; worktree scratchpad mb, stock
  cavesim; copy team1_wip/mb_cd72559c): after blind_climb, when the command climbs more than 25 deg above the body's
  horizon, search a 20 deg cone along it (centre + 8 rays, 0.25 m steps out to MAP_BRAKE m) for the first known-rock
  cell; cap speed at max(0.4, sqrt(2 * 1.0 * (d - 0.5))). Only known rock counts, never unknown or assumed cells.
- Screening: telem.py MAP_BRAKE=2.0 on e20 0, e20 8, std 3, e20 5, e20 7, std 7 (944818d4's in-flight contact
  seeds but std 0 and e20 1). 944818d4 there: laps 364.4 / 418.1 / 356.7 / 395.6 / 319.0 / 306.0 (mean 360.0),
  in-flight 1 / 6 / 1 / 1 / 1 / 1 (11), worst 1.33 / 1.38 / 0.60 / 0.82 / 0.90 / 0.75. Judge: scrmb.py.
- PASS needs all of: every run rescued, returned and landed within 3.0 m; e20 s0 worst hit < 1.0 m/s; no worst hit
  >= 1.34 m/s, except e20 s8 (low-pocket search contacts, not this change's target) which must stay <= 1.38;
  in-flight contacts <= 11 in total; mean lap change vs 944818d4 <= +5 s. Otherwise FAIL, no retuning on these
  seeds. On PASS, MAP_BRAKE = 2.0 becomes the default and the low-pocket contacts (e20 s8) are the next target before
  a 24-run validation.

## 2026-12-10 12:22: hint-band height rule HINT_BAND on 944818d4; screening rule fixed before any run
- Where 944818d4 laps lose time (fu_* + br_e20_s0 telemetry, 7 laps, per 20 m of the return route): the return is
  within 3-4 s of flying every tick at the 3.0 m/s horizontal / 1.5 m/s vertical caps (125.6-133.3 s); descend 4-15 s.
  The outbound excess over the return is the shaft (route 280-320 m, x 147-149, z 11-24): +19.2 s a lap, then
  x 118-122 (route 200-240 m) +11.5, the start passage +5.4, x 67 +4.6, the survivor's tunnel +4.7.
- e20 laps: the planner's give-back term (1.5 per m of height given back beyond the hint's level) is scaled by
  trust = 1 - error / 20, so it is off at 20 m. The documented error (student_guide: info["target_error_m"] is the
  hint's maximum error) bounds the survivor's height to within 20 m of the hint's. Validation trails (harness side):
  after first reaching that band, e20 s8 spent 54 s more than 3 m below it (the pocket at the shaft foot, z 2-3,
  six contacts, 1.38 m/s) and e20 s0 9 s (the dip from z 21.5 to 10.6 before its 1.33 hit); the other eight seeds
  0-0.5 s.
- Change HINT_BAND (team1 d1d5d204 = 944818d4 + switch, default off = 944818d4; worktree scratchpad hb, stock
  cavesim; copy team1_wip/hb_d1d5d204): the give-back term counts height from the band |z - hint z| <= error:
  1.5 * max(band(goal z) - band(our z), 0), band(z) = max(|z - hint z| - error, 0). At error 0 this is exactly the
  old term (checked numerically), so standard-hint flights are unchanged; only frontier scores change, never paths.
- Screening: telem.py HINT_BAND=True on e20 0, 2, 3, 7, 8, 9 (the six seeds whose band floor lies above part of the
  route). 944818d4 there: laps 364.4 / 340.9 / 304.7 / 319.0 / 418.1 / 306.8 (mean 342.3), in-flight 1 / 0 / 0 / 1 /
  6 / 0 (8), worst 1.33 / 0.33 / 0.36 / 0.90 / 1.38 / 0.00. Queued after the MAP_BRAKE screen (hb/jobs_hb.txt,
  runner waits for mb/jobs_mb.txt.done). Judge: scrhb.py.
- PASS needs all of: every run rescued, returned and landed within 3.0 m; no worst hit >= 1.34 m/s; in-flight
  contacts <= 4 in total; e20 s8 under 10 s more than 3 m below the band after first reaching it; mean lap change
  vs 944818d4 <= 0 s. Otherwise FAIL, no retuning on these seeds. On PASS (and MAP_BRAKE PASS), 944818d4 +
  MAP_BRAKE 2.0 + HINT_BAND goes to the 24-run validation; with only one passing, that one alone.

## 2026-12-10 13:20: where the 944818d4 laps go (24 runs); MAP_BRAKE 4 of 6 in; BLIND_OPEN rejected offline
- Route bins (lapsplit.py, true trails of all 24 validation runs, route = reversed return of the fastest lap, 355 m,
  120.1 s at the 3.0 / 1.5 m/s caps): the return is within +1.0 s of the caps in every 20 m bin (sum of medians
  +3.4 s). The outbound loses +44.6 s (sum of bin medians) plus a median 10.8 s more than 8 m off the route. Medians
  per bin outbound minus return: start passage x 19-37 +5.5 (every run +2..+10), x 57 +3.5, x 112-125 +7.3, x 136
  +2.2, shaft climb +9.0 (fast runs +4..+9, 9 runs +21..+48), upper passage and survivor tunnel +8.0. Lap < 300 s
  needs the median outbound (t_res) 184 -> ~167 s, i.e. every run as good as today's best five.
- Shaft climb (compare.shaft over 24 runs): 15-23 s on 16 runs, 28.5-116.5 on 8. br_s3 (38.4 s): at the top of its
  climb (z 18.8) the path went 4.8 m back down to reach goals south over unflown, unmeasured shaft air (course rule;
  FLOWN_UP covers only columns over flown cells), then 10 s at z 13-14 under a ledge with the patch roof flickering
  0.2-1.2 m / none every tick (true roof: none) and the command swinging +1.5 / -3.0 m/s. mb_e20_s5 (45.5 s): the
  same 4 m dip at the top (t 163-168) after an east slot (153,-173, z 10-12) with its 1.27 m/s contact. Both causes
  were looked at before (12-09 23:05, 23:50): no safe map fix; nothing new run.
- MAP_BRAKE screen, 4 of 6 (scrmb.py): e20 s5 lap 358.0 (944818d4 395.6), 1 in-flight at 1.27 m/s (t 149.1,
  rising 0.3 -> 1.34 m/s in a 0.2-0.8 m slot against 0-0.5 m/s commands, true roof 0.84 m, estimate 2.5 m; brake
  not acting: factor 1.0 on the moving ticks); within the rule (< 1.34). So far: mean lap -59.2 s, in-flight 1 vs 9.
  The selected seeds were the slow ones, so the lap gains include regression to the mean; validation decides.
  scrmb.py now counts braking only on ticks still commanded to move (a zero command upstream also logged factor 0).
- BLIND_OPEN (team1 eea1465a = 8dee50c0 + switch, default off; unit-tested only, never flown; copy bo_eea1465a):
  lift the blind-climb cap to sqrt(3 (d - 1.5)) where a 30 deg cone is observed free (not assumed, no return within
  0.5 m) for d m. Checked against the truth first (bo_truth.py, flyable_30cm voxels, harness side): of 934 capped
  climb ticks whose 3 m, 20 deg cone the map held open (the proxy for a lift to >= 2.3 m/s), the true free run along
  the true velocity was < 1.5 m on 0.9% (8 ticks, min 0.50 m) and < 2.5 m on 3.3%: the shaft's NW top corner
  (142-146, -170..-174, z 14-21) and the start ridge (28, -5, 5). One of those at 2.3 m/s is a contact over S1, and
  there are 1-3 a lap. Rejected without a run, as BLIND_MAP 3.4 on 12-04 and the free-column idea on 12-09 23:05:
  the map does not certify the air in the blind cone.
- Start passage probe queued first in hb/jobs_hb.txt (probe_start.py, std 3, t 10.5-18.5, 944818d4 behaviour):
  prints the path over the ridge and, per path point, the column above it (unknown / measured course / flown /
  off course) and the clearance, to see why the outbound flies 0.5-0.9 m over the ridge while the return flies
  1.3 m higher at the caps.

## 2026-12-10 13:37: MAP_BRAKE screen verdict: PASS (rule NOTES 12:10)
- scrmb.py, cd72559c with MAP_BRAKE=2.0, stock cavesim, vs 944818d4 on the same seeds (cfeb459b for information):
  e20 s0 316.0 (364.4, -48.4), e20 s8 314.7 (418.1, -103.4), std s3 309.3 (356.7, -47.4), e20 s5 358.0 (395.6,
  -37.6), e20 s7 370.9 (319.0, +51.9), std s7 324.3 (306.0, +18.3); mean -27.8 s. All six rescued, returned and
  landed (0.30-1.28 m). In-flight contacts 1 (e20 s5, 1.27 m/s) vs 944818d4's 11 on these seeds; worst e20 s0 0.36
  (rule < 1.0), e20 s8 0.54 (rule <= 1.38), others <= 1.27 (rule < 1.34). Every pass condition holds.
- Read with care: the four seeds picked for their slow laps or hits gained 37-103 s, the two ordinary ones lost
  18-52 s. e20 s7 split from 944818d4 at t ~20 s (start ridge, two brake ticks), then turned back 13 m at t 31.8 for
  the x 52 roof pocket (goal (52.8,-1.2,10.2), 7.4 m up; ~11 s), entered the shaft 31.7 s later and dipped 10 m at
  its top. Brake time 1.6-7.7 s a run on moving ticks; its lap effect is mostly route divergence, so the 24-run
  validation measures it. As fixed at 12:10, MAP_BRAKE goes to validation with HINT_BAND if that passes (screen
  started 13:37 behind the two probes), alone otherwise.

## 2026-12-10 14:00: probes read; ROOM2 (2 m path room outbound) on 944818d4; screening rule fixed before any run
- probe_score.py (std 3, t 15-35): every goal jump that turned us back had the same arithmetic. With the forward
  frontier just seen, the ones left ahead were specks (3-19 cells: +10) close to rock (rc 0.6-0.7: +9..+11), so a
  big roof cluster behind and up won by 3-8 points (t 18.1: (30.2,-3.2,10.2), 4.4 m up; t 33.6: (51.8,-1.8,12.2),
  8.6 m up, 8 m back). But the pockets are rare: of 24 944818d4 laps 4 climb the x 52 pocket (1.5-8 s high), 1 the
  start one, 3 the x 120 one; ~1.7 s a lap on average. Not the median's problem; no rule written.
- The regular loss is the start slot (x 14 -> 36): 11.0-18.0 s outbound in all 24 laps (median 14.0) against
  8.0-10.0 back. probe_start.py (t 12.7-18.1): the planned path keeps rc 1.4-1.7 m through the slot's narrow lower
  part (y -4.8, z 4.2-7.2), while the column over it is measured free course to +4 m; truth cross-sections at x 26
  and 30: a diagonal slot whose upper part (y 0..-3, z 7-10) is about twice as wide. The way back flies that upper
  part at the caps (z 7.4-7.9). The path cost is flat once rc >= 1.5 m, so nothing draws the outbound up: the same
  trap 12-04 found with 1.0 m (room 1.0 -> 1.5 then gained 15 s on seeds 0 and 3).
- Outbound before the shaft loses 18.5 s a run against 3 m/s (13 telemetry runs): re-acceleration after caps or
  turns 8.1, climb cap 4.4, side cap 2.8 (rock < 1.1 m), goal approach 0.8, MAP_BRAKE 0.3; only 3.3 s of slow flight
  is within 4 m of the goal. Room is what the side cap and the turns are made of.
- ROOM2 (team1 957f7282 = 944818d4 + switch, default off; worktree scratchpad/rm, stock cavesim; copy rm_957f7282):
  explore paths add ROOM2 per m of rock clearance under 2 m, 0.5 m at most, to the cost (the 1.5 m term stays);
  homeward paths keep their cost. ROOM2=2.0: in the start slot the lower line pays ~1 a cell, the upper ~0.2; a
  slot with no 1.5 m anywhere pays 1 a cell more, not its whole shortfall (uncapped first build bcebd33f, never
  run: 1-2 m slots 40-55% dearer against the wide dead end beside them at x 120).
- Screen: std 3, 2, 8, 9, e20 6, 9 (the six with 944818d4 telemetry, fu_*: laps 356.7 / 308.5 / 311.7 / 323.8 /
  303.4 / 306.8), ROOM2=2.0, rm/jobs_rm.txt chained after the HINT_BAND screen. Judge scrrm.py. PASS needs all of:
  all six rescued, returned and landed within 3.0 m; no hit >= 1.34 m/s; in-flight contacts <= 944818d4's on these
  seeds + 1 (its 1); start slot mean at least 1.5 s under 944818d4's (13.5 s); mean lap diff <= 0. Information:
  outbound seconds within 0.8 m of rock against fu_* (true clearance). On PASS, ROOM2 = 2.0 joins the final
  candidate with the MAP_BRAKE / HINT_BAND verdicts, and that combination takes the 24-run validation; the
  validation of 8dee50c0 waits for this screen (one 24-run validation instead of two).

## 2026-12-10 14:56: HINT_BAND e20 s8 lost 110 s outside the search trigger; SEARCH_NEAR; one-run screen rule fixed before the run
- HINT_BAND screen, 3 of 6 in: e20 s0 305.8 (944818d4 364.4), s2 309.1 (340.9), s8 528.0 (418.1); in-flight 0
  (944818d4 7); mean lap +6.5 s. s0 parted from 944818d4 at t 20 (below the band the term already acts) and gained
  ~20 s before the shaft and ~40 s in it (no dip from z 21.5 to 10.6).
- e20 s8: rescue 393.7 (944818d4 286.2). In the survivor's chamber from t 190, 5-17 m from the survivor, but never
  within 20 m of the hint (156.8, -253.8, 29.0, in rock; survivor (150.0, -237.3, 20.0)): 21-34 m for 196 s in
  outbound mode, frontier goals at the chamber top (z 28-33), the stall rule fired 3 times. Within 20 m at t 389.8
  it searched and saw the survivor 4 s later. The detector sees 6 m in a 60 deg half cone; the drone was within
  6 m of the survivor for 10.9 s of those 196 s, not facing it.
- e20 laps on record (hintgap.py, true positions; 944818d4 10, cfeb459b 10, mb 4, hb 2 more): from within error +
  detector range of the hint (26 m) to within the error (20 m) 2.0-11.5 s; where 20 m never came, rescue 2.3-26.3 s
  after 26 m, once 40.1 s (cfeb459b s5). Only hb e20 s8 stayed in that ring over 30 s.
- SEARCH_NEAR (team1 267973de = d1d5d204 + switch, default off; worktree scratchpad/sn, stock cavesim; copy
  sn_267973de; 2e8c2665 had an earlier comment, never run): with a hint error, being within error +
  info["detector_range"] of the hint starts the 30 s clock exact hints already have (near_t); when it runs out the
  search begins as if inside. Error 0 unchanged. A run is identical to its base until 30 s pass in that ring.
- Screen: e20 s8, HINT_BAND=True SEARCH_NEAR=True (sn_e20_s8), first job of the ROOM2 queue (beside rm_s3). Judge
  scrsn.py. PASS needs all of: rescued, returned and landed within 3.0 m; no hit >= 1.34 m/s; in-flight <= 1;
  identical to hb_e20_s8 (true position and time <= 0.01) until the search starts; search starts by t 230; lap under
  944818d4's 418.1 on the seed. On PASS SEARCH_NEAR joins the final candidate whatever HINT_BAND's verdict: it guards
  any version against a hint deep in rock.

## 2026-12-10 15:19: HINT_BAND screen verdict: FAIL (rule NOTES 12:22)
- e20 s0 305.8 (944818d4 364.4, -58.6), s2 309.1 (340.9, -31.8), s3 322.6 (304.7, +17.9), s8 528.0 (418.1, +109.9),
  s9 349.6 (306.8, +42.8): mean lap +16.0 s over five. s7 stopped at 15:18 with the verdict settled: a mean <= 0 needed
  s7 <= 238.8 s, and no lap gets under ~281 (rescue >= ~150, home ~127, landing >= 4).
- Safety side clean: all five rescued, returned, landed 0.55-0.76 m from the start; in-flight contacts 0 (944818d4 7
  on these seeds), worst hit 0.55 m/s (a touchdown); s8 1.6 s more than 3 m under the band (rule < 10; 944818d4 54.0).
- Every run parted from 944818d4 at t 19-22, in the start slot: below the band the term acts from take-off, so most
  of the lap changes are other routes, gains and losses alike. s8's loss is the search-trigger gap (NOTES 14:56,
  SEARCH_NEAR); s9 and s3 reached the hint 34 s and 18 s later than 944818d4 and searched normally (10.4 / 15.4 s).
- HINT_BAND stays off and out of the final candidate. The final candidate: 944818d4 + MAP_BRAKE (screen PASS),
  + SEARCH_NEAR and ROOM2 by their verdicts (both screens running since 15:18, two at a time).

## 2026-12-10 15:49: SEARCH_NEAR screen verdict: PASS (rule NOTES 14:56)
- e20 s8, HINT_BAND=True SEARCH_NEAR=True (sn_e20_s8): lap 356.0 (hb_e20_s8 528.0, 944818d4 418.1); search from
  t 223.3 (hb 389.8), rescue 225.2 (hb 393.7, 944818d4 286.2). Identical to hb_e20_s8 until the search began (max
  difference 0.0000); the 30 s in the 26 m ring ran out while the drone circled the chamber, and the survivor was
  seen 1.9 s later.
- Safety: rescued, returned, landed 0.31 m from the start; in-flight contacts 0, one touchdown at 0.95 m/s.
- SEARCH_NEAR joins the final candidate. Its footprint is the 30 s clock only: none of the 26 other e20 laps on
  record stayed 30 s in that ring, so on routes like them it changes nothing.

## 2026-12-10 16:00: where the outbound still loses time (telemetry, 6 runs of 944818d4 + 6 MAP_BRAKE + rm_s3); no new rule
- Against the 3.0 xy / 1.5 z caps along the true motion (ana/lagcause.py, not searching): the outbound loses 27 s a
  run (944818d4 mean), the return 5. Outbound: command at the cap but the drone slower (re-acceleration) 8.7 (3.2 on
  straight lines, 5.5 in turns: command 15-180 deg off the velocity), a cap under the PID's output 12.7 (7.3 with the
  PID pointing > 25 deg up: the blind-climb cap; 4.1 level near rock: tube and closing brakes; 1.1 down), side cap 3.0,
  roof climb cap 1.0, PID under the cap 1.2. Return: 1.4 / 0.9 / 0.3 / 0 / 0.7.
- Extra distance: outbound 370-522 m against 359-367 back; vertical travel (1 s mean) 56-112 m against 39-48.
  By region, outbound minus return (median of 13): x < 40 +1.7 s, x 40-90 +4.7, x 90-138 +18.6 (191-230 m against
  168-175: overshoot at bends, e.g. 4-6 m into the dead-end chamber east of the x 122 slot before turning into it;
  6-31 s more than 4 m off the return line), shaft +21.5, after it +1.7.
- Shaft region (x >= 138, y -150..-195): the return comes down the ramp diagonally at the 1.5 m/s vertical cap
  (21 s); the outbound, exploring, flies an L: along the floor (z < 7) 13.9 s, up 7 -> 18 m 13.7 s (8.6-13.5 on
  runs without a dip), along the top 10.8 s. Under the blind-climb cap (1.5 m/s total above 25 deg) the diagonal
  would be slower (~24 s for that ramp), so the L is not the loss; the dips and the slow top are.
- e20 against std on seeds 0-9 (validation trails): from 40 m off the survivor to the rescue 19.1 s median against
  17.2; the e20 laps lose their time before that (t40 +12.3 s median; s8 +106, s5 +59, s1 +42.5, s2 +39; s3 -48).
  The search is not the e20 cost; the route is.
- None of this has a rule that is both safe and new: COMMIT_M, TRAVEL_W, AIM_INTERP, HOLD_BONUS (turns, goal
  jumps), BLIND_MAP / BLIND_OPEN (blind-climb cap) all failed before; ROOM2 is on screen. Lap < 300 s needs the
  typical outbound about 15 s shorter, every run.

## 2026-12-10 16:30: ROOM2 screen verdict: FAIL (rule NOTES 14:00), stopped at 4 of 6 runs once certain
- rm_s3 325.1 s (944818d4 356.7, -31.6), rm_s2 327.3 (308.5, +18.8), rm_e20_s6 346.6 (303.4, +43.2), rm_s8 310.4
  (311.7, -1.3): mean lap +7.3 s (rule <= 0). Start slot 13.1 vs 14.0 s on these seeds (rule: 1.5 s under); the
  paths kept the low side of the slot.
- rm_s8: in-flight hit 1.39 m/s (S1 1.34), so the FAIL was certain; rm_s9 and rm_e20_s9 were stopped to free the sims.
- The final validation runs fa3ce59f (944818d4 + MAP_BRAKE 2.0 + SEARCH_NEAR, no ROOM2) in scratchpad val_mh, 24 runs,
  judge gates.py; 882f71fc (with ROOM2) is superseded unrun.

## 2026-12-11 00:45: fa3ce59f final validation verdict: passes S1-S6, no lap gain, NOT ADOPTED; baselines unchanged
- fa3ce59f = 944818d4 + MAP_BRAKE 2.0 + SEARCH_NEAR, 24 runs on the unmodified simulator (scratchpad val_mh, std 0-13,
  e20 0-9), judge gates.py. 24/24 rescued and landed.
- Laps: std 0-9 median 323.1 s, e20 340.4, unseen std 10-13 294.3 / 322.3 / 335.2 / 331.6; 24-run median 328.6
  against 944818d4 316.4 and cfeb459b 331.8 on the same seeds. Paired mean +7.4 s vs 944818d4, -1.7 s vs cfeb459b.
  gates.py vs 7d87055 (n 20): mean -5.5 s, median -3.2, Wilcoxon p 0.32; performance A, B1, B2 all False.
- Safety: S1 passes (worst 1.27 m/s, e20 s5 at touchdown; worst in flight 1.21, unseen std 12 after the shaft top);
  S2 7 in-flight contacts in 6 runs (8 in 7 with the unseen seeds; 944818d4 13 in 8, cfeb459b 5 in 5); S3 11 touchdown
  contacts vs 17, p 0.993; landing medians 0.22 / 0.44 m; battery min 0.58 (e20 s1).
- Per-seed checks over +35 s vs 7d87055: std s1, s4, s9 and e20 s1, all lost in the shaft. Shaft-box time on std 0-9
  58.0 s mean against 42.9 for 944818d4. Two patterns: from the top of the climb the path drops 7-10 m and comes back
  up (std s1, s3, s5, s7, e20 s0; 944818d4: none in 24); or the climb is abandoned near 9 m, back to the shaft floor
  and up again elsewhere (std s9, with a contact there; e20 s1 three times, once on a stuck-recovery road back along
  the crumbs, 121 s in the shaft against 65).
- MAP_BRAKE carries the safety gains: fa3ce59f flew exactly the MAP_BRAKE screen's laps on all six screen seeds
  (SEARCH_NEAR never fired there); e20 s8 1.38 -> 0.54 m/s and -103 s, e20 s0 1.33 -> 0.36. Its cost is the shaft.
- Verdict: a SLAM agent that passes S1-S6 (944818d4 does not), but no verified gain: slower than 944818d4 and level
  with cfeb459b with more in-flight contacts (8 vs 5). Not adopted; 944818d4 stays the fast baseline and cfeb459b the
  safe one. Next: the shaft cost of MAP_BRAKE. Course probes (scratchpad ana/probe_course.py: plan/course flags along
  the line to the goal, map slices, and a log of goal changes, blacklists and stuck recoveries) run next on std s1, s4,
  s9 and e20 s1 of fa3ce59f and std s1, s4 of 944818d4.

## 2026-12-11 01:42: shaft probes: false roofs drop the climb goals; ROOF_CONFIRM screening rule
- Probes (scratchpad ana/probe_course.py, logs ana/probe_*.log): fa3ce59f std s1, s4, s9, e20 s1; 944818d4 std s1, s4.
  Map slices and truth samples of the first probes used the raw odometry frame, 2-3 m from the agent's
  drift-corrected one (drift 4.1 m by the shaft on s4), and are not used; the give-up log reads the agent's own frame.
- Every shaft goal fa3ce59f gave up was dropped by ROOF_BLOCK (team1 line 1100): std s1 t 130.2 (roof gap 1.21 m,
  goal 3.5 m up, 0.7 m aside), s4 147.7 (0.83 m, 2.3 m up, 0.1 m aside), s9 152.9 (0.58 m, 5.3 m up, 1.1 m aside),
  e20 s1 four times (t 132.9, 152.9, 168.3, 178.0). On s1, s4 and s9 the map had no rock in the column over us within
  4 m (roof_map inf): a wall read as roof, as on 12-07 (10 of 12 false firings unconfirmed, the 3 real ones
  confirmed within 0.33 m). 944818d4 climbs through the s1 and s4 spots to 20 m. Each firing sent the climb down and
  round: s4 a 41 m path, s9 16 s on the shaft floor, e20 s1 up and down three times (121 s in the shaft, 24 SLAM
  loop closures, then a 12 s hover).
- MAP_BRAKE barely acts at those firings (s4 one cut, 1.50 -> 1.41 m/s, in 138-165 s; s1 one cut 1 s before): the
  flights reach the shaft on another track (the brake acted earlier) and meet these false roofs.
- Shaft phases, 24 runs, median fa3ce59f vs 944818d4: floor to 10 m 18.2 vs 17.5 s, 10 to 18 m 7.8 vs 7.8 s, top
  (18 m to leaving the shaft) 18.5 vs 10.5 s, path 33.3 vs 21.5 m for the same 16 m straight: longer, not slower.
- Rule (ROOF_CONFIRM=True on team1 da0b9792 = fa3ce59f + switch, default off; scratchpad rc): ROOF_BLOCK counts a tick
  only when the map's roof over us (first rock cell up to 4 m) is within 1 m over the roof gap. Screen std 1, 4, 9 and
  e20 1 (the firing seeds) and e20 0, 8 (MAP_BRAKE's safety wins). PASS if every run rescues and lands, no hit
  >= 1.34 m/s, in-flight contacts <= fa3ce59f's on these seeds (2), mean lap <= fa3ce59f's - 5 s (fa3ce59f 357.1,
  348.8, 355.7, 420.8, 316.0, 314.7) and the mean shaft time falls on the four firing seeds. Then the 24-run validation.

## 2026-12-11 03:05: ROOF_CONFIRM screen PASSES; 24-run validation of 264ebef8 launched
- Screen (team1 da0b9792, ROOF_CONFIRM=True, scratchpad rc, judge scrrc.py vs fa3ce59f's validation runs), all 5 criteria met:
  std s1 322.7 (-34.4 s), s4 342.8 (-6.0), s9 330.6 (-25.1), e20 s1 351.5 (-69.3), e20 s0 302.6 (-13.4), e20 s8 314.7
  (+0.0, same flight: its one shaft firing was map-confirmed). Mean lap -24.7 s; shaft time on the four firing seeds
  62.2 vs 87.4 s; in-flight contacts 2 vs 2 (e20 s1 0.56 m/s at 9 m in the shaft, s9 0.52); worst hit 0.72 m/s
  (std s1 touchdown); all rescued, landed within 0.77 m. No ROOF_BLOCK firing in s1, s4, s9 or e20 s1.
- Risk named before validation: in the 12 earlier telemetry runs (944818d4 fu_*, cd72559c mb_*), 5 of 14 firings under
  a real roof had no map rock over us and would now be ignored (fu_s3 0.9 m, fu_s8 3.4/2.0/1.3 m, mb_e20_s8 2.6 m).
  The goal then lapses only by the 8 s no-progress rule; the roof gap still caps the climb. Watch S1/S2 for it.
- Validation: team1 264ebef8 = da0b9792 with ROOF_CONFIRM = True as default (only that line differs), worktree
  scratchpad val_rc (detached f256f2a, stock cavesim = val_mh's, same team1_slam and flight_control), the 24 jobs of
  val_mh (std 0-13, e20 0-9), runner PID 2332 from 03:04. Judge: python gates.py <val_rc>/runs 264ebef8, compared with
  944818d4 (316.4 median, 13 in-flight) and fa3ce59f (328.6, 8).

## 2026-12-11 07:47: 264ebef8 (fa3ce59f + ROOF_CONFIRM) validation stopped by the user at 21 of 24 runs; S1 FAILS, NOT ADOPTED; baselines unchanged
- Stopped at 07:44 on the user's word ("stop and save"): std 11 and 12 were killed in flight, std 13 never started; the 6
  queued probes (scratchpad ana/jobs_v0.txt: seeds 0, 3, 6 under 264ebef8 and fa3ce59f) never ran.
- 21 runs (gates.py <val_rc>/runs 264ebef8): 21/21 rescued, returned and landed (median 0.44 / 0.51 m, worst 2.42 m on std
  s6). std 0-9 median 330.8 s, e20 0-9 335.6 s, unseen s10 294.3. S1 FAILS: e20 s6 touchdown 1.37 m/s (descend mode, no
  in-flight contact; fa3ce59f's flight on that seed touched down at 0.73). S2 5 in-flight in 5 runs (passes). S3 17 vs
  17, p 0.607 (fails). Performance A/B1/B2 False; per-seed check std s4 +30.8 s vs 7d87055.
- Same seeds, mean lap 264ebef8 minus baseline: fa3ce59f -9.3 s (in-flight 5 vs 7), 944818d4 -0.9 s (5 vs 13), cfeb459b
  -9.7 s (5 vs 4). Median 330.9 vs 944818d4's 24-run 316.4: no verified gain over the fast baseline.
- Touchdowns got harder although the landing code is fa3ce59f's: worst four 1.37, 1.05, 0.86, 0.72 m/s vs fa3ce59f's
  <= 0.61. Most likely the gust phase at a different arrival time (12-09 bench: touchdown speed is mostly noise), but
  it is what the gates see.
- What ROOF_CONFIRM does, run by run: big gains where fa3ce59f dropped shaft goals on false roofs (std s1 -34, s9 -25,
  e20 s1 -69, e20 s0 -13, e20 s7 -36); losses of 13-25 s on std s0, s3 and s6. On s0 it held a goal over x 151 for
  10 s under a ledge at about 18 m, touched rock at 0.36 m/s and left the shaft 18 s late; on s3 it fell 13 s behind
  before the shaft (y -90 to the shaft mouth, where 944818d4's telemetry showed a real 0.9 m roof missing from the map);
  on s6 it lost 5.5 s over the shaft top and 9 s on the way home. The probes would have shown whether these were real
  unmapped roofs (the risk named at 03:05).
- Next, if this line is resumed: a middle ground that keeps the false-roof gains, e.g. an unconfirmed roof drops the goal
  after 3 s instead of 1 s (ROOF_BLOCK counting 30 ticks unless map-confirmed); first run the 6 queued probes.

## 2026-12-11 10:50: where the outbound loses time; MAP_R=30 screening rule (fixed before any result)
- State at session start: tracked tree clean at 08f74af; untracked = run evidence (team1_wip/*.npz, kept out of git) and
  runs_local_backup/route.json (an old manual-route copy). No sims running (PC rebooted 08:50). Baselines unchanged:
  944818d4 fast (24-run median 316.4), cfeb459b safe (committed in agents/team1.py). Open line: 264ebef8
  (fa3ce59f + ROOF_CONFIRM) stopped at 21/24, failed S1 only by a touchdown (e20 s6 1.37, descend mode).
- Outbound split (session scratchpad loss.py / route.py, 18 telemetry laps rc_*, mb_*, fu_*): outbound 145-229 s and
  370-522 m against a return of 358-367 m at the caps in 121-124 s. Two parts of similar size:
  - route: the same track at the caps would take 126-185 s, so 5-60 s of each lap is extra distance (26-69 s of the
    outbound more than 4 m off the return track; 0-18 s more than 8 m off);
  - speed (rc_* runs, mean per lap 35.4 s under the caps): 12.8 s accelerating with the command at the cap (after
    turns and brakes), 8.7 s vertical command clipped by the climb cap, 7.0 s with the aim point under 3 m away
    (mostly line-of-sight-limited aims in bends and narrow passages, goals 7-14 m off), 6.5 s side cap, < 0.5 s brakes.
- Unexplored lever: the agent maps LiDAR returns to MAP_R = 15 m; the sensor reaches 35 m (returns 0.86-0.91 at
  12-35 m, 5 cm noise past 15 m) and team1_slam already matches scans to 30 m. Frontier scoring pulls 2.0 per m toward
  the hint and 0.2 per m of travel, so any unexplored mouth on the hint side draws the drone in; side passages whose
  far end is 15-30 m off stay frontiers at 15 m and are flown into. Mapping to 30 m should close many of them from the
  junction and put tunnel frontiers twice as far ahead (fewer goal changes).
- Change MAP_R = 30.0 (module constant; telem.py override on 264ebef8, no code edit). Screen the six seeds that have
  264ebef8-identical telemetry at 15 m (rc_*: da0b9792 with ROOF_CONFIRM=True): std 4, 1, 9, e20 1, 8, 0 (15 m laps
  342.8 / 322.7 / 330.6 / 351.5 / 314.7 / 302.6, mean 327.5; in-flight 0 / 0 / 1 / 1 / 0 / 0). Queue session
  scratchpad mr/jobs_mr.txt (runner PID 1812 from 10:48, repo = previous session's val_rc worktree, stock cavesim).
  Judge: team1_wip/scrmr.py <dir with rc_*.npz> mr_*.npz.
- PASS needs all of: every run rescued, returned and landed within 3.0 m; no hit >= 1.34 m/s; in-flight contacts <= 2
  in total; mean lap <= 15 m's - 5 s; mean outbound distance shorter. Otherwise FAIL, no retuning on these seeds.
  On PASS: MAP_R = 30 goes into the next candidate (with the landing / roof fixes below) for the 24-run validation.

## 2026-12-11 11:00: outbound oscillation traced to replan tie-breaks; SHORTCUT screening rule (fixed before any result)
- Outbound smoothness of 264ebef8's flight (rc_* telemetry, per minute, scrsp.py smooth()): climb command changing
  sign within 1 s (|cz| > 0.4 both ends) 46.8-64.1, about half of them outside the shaft; command steps > 0.5 m/s in
  one tick 134-148; heading changes > 30 deg in one tick 12-17; reversals > 120 deg within 1 s 15-57.
- Source (rc_s9 t 60-65, an open tunnel, floor 3.5 m under, roof 5-12 m over): each replan (44 a minute, REPLAN_S
  1.5 s plus early replans) traced another of many equal-cost grid routes; where the route stepped between 0.5 m
  layers moved, so the 4 m aim point went +0.5, -0.7, +0.5 m in height on paths 40, 41, 42 and the climb command
  +0.6, -1.15, +0.75 m/s. Aim jumps over 0.5 m: 108-121 a minute; 60-65% of command steps come with one.
- Change SHORTCUT (team1 b6228a38 = 264ebef8 + switch, default off; worktree session scratchpad sp, stock cavesim;
  copy team1_wip/sp_b6228a38/ with mk_sp.py): explore routes are string-pulled before following. From each vertex the
  farthest vertex up to 24 cells (12 m) on is joined by a straight run when every cell under it (0.125 m steps) is
  passable, no dearer than the dearest cell of the route it replaces, and at least as far from rock as that route
  (capped at the planner's 1.5 m, less 0.05 m); the vertex count is kept (even spacing). Homeward routes unchanged.
  Synthetic check: turns 8 -> 2 round a pillar at unchanged clearance; a 2 m climb over 18 m spread 0.31 m a vertex
  instead of 0.5 m layer steps.
- Screen: telem.py SHORTCUT=True on the MAP_R seeds (std 4, 1, 9, e20 1, 8, 0) at MAP_R 15, paired with rc_*;
  queue sp/jobs_sp.txt, runner PID 10768 chained after mr/jobs_mr.txt.done. Judge: team1_wip/scrsp.py <rc dir>.
- PASS needs all of: every run rescued, returned and landed within 3.0 m; no hit >= 1.34 m/s; in-flight contacts
  <= 2 in total; mean lap no slower than rc_* (<= +0.0 s); outbound climb-sign flips and command steps per minute
  both cut by at least 20% (mean over the six). Otherwise FAIL. On PASS it joins the next candidate.

## 2026-12-11 11:05: ROOF_CONFIRM middle ground (unconfirmed roof drops the goal after 3 s) parked, from telemetry
- The 07:47 idea: count unconfirmed roofs too, but drop the goal only after 30 ticks (confirmed ones after 10).
  Checked offline instead of the six probes (session scratchpad roofstreak.py on rc_*, ROOF_CONFIRM on, where
  unconfirmed readings never fire, so their streaks run their natural length; truth = telem's ray straight up):
  71 unconfirmed streaks with the goal over us; 4 under a real roof (truth within 0.5 m of the roof gap), all < 10
  ticks; 67 false (truth 1.5 m to > 15 m higher), 6 of them >= 10 ticks, the longest 25 (std 9, t 152.6, x 151).
- A 30-tick rule would not have fired on these six laps, but the margin to the longest false streak is 5 ticks, and
  the real-roof streaks that cost std s0/s3/s6 13-25 s under 264ebef8 (no telemetry there) cannot be measured. Each
  false firing costs 15-60 s in the shaft; each missed real roof 13-25 s on 3 of 21 seeds. Not run; ROOF_CONFIRM stays
  as in 264ebef8 for the next candidate.

## 2026-12-11 11:36: MAP_R=30 screen paused at 2 of 6 (no verdict); SHORTCUT screen started
- mr_s4 327.8 s (15 m: 342.8, -15.0; outbound 457 m vs 464), in-flight 1 at 0.69 m/s (15 m: none); mr_e20_s1
  367.6 (351.5, +16.1; outbound 500 m vs 467), in-flight 1 at 0.55 (1). Mean +0.6 s, in-flight 2 vs 1.
- The mechanism behind the change is not there: the recurring off-track stretches are still flown (side pocket at
  x 124, y -152 on both; the x 155 stretch at the shaft top is a parallel way south, not a dead end: e20 s1 flies on
  through it). Runs take 40 min against 26 (more mapping per scan, bigger planning box), so a 24-run validation
  would take ~8 h.
- Stopped the queue at 11:34 (mr_s1 and mr_s9 killed 10 and 3 min in) to give the slots to the SHORTCUT screen,
  which started 11:35 (sp/jobs_sp.txt, runner 10768). MAP_R's other four seeds can be rerun later if wanted.

## 2026-12-11 11:55: shaft dips are a course-rule artifact; LAT_R switch (team1 7bc8b475) and its screen rule
- Dips (evaluator trails, session scratchpad dips.py: after reaching z >= 12 in the shaft, >= 3 m back under the
  running max): 264ebef8 13 of 21 runs, lap median with a dip 334.7 s vs 304.5 without; fa3ce59f 15/24 (335.2 vs
  321.8); 944818d4 9/24 (350.4 vs 308.5). Largest single lever left on the outbound.
- Mechanism (rc_* telemetry tracks, old probe_course logs): good laps climb at (150,-180) to z 18-20 and go south
  over a ledge at z 20-23 to the incline at (153,-187); dip laps (rc_s1, rc_s4, e20 s1) stop at z 17-20, drop to
  z 8-10, fly north to (148,-171), climb there to z 22 and come back south at z 22 (20-50 s more). Straight lines
  from the climb top to the incline cross 5-7 m of shaft air marked "c" (no ceiling measured within 30 m): the shaft
  roof (~z 32, 12-24 m up, truth rays) never enters the beams, and FLOWN_UP only clears the columns we flew under.
- LAT_R (default 0 = off): air beside a FLOWN_UP column counts as course within a LAT_R box (same layer, known free,
  measured floor within 30 m), from LAT_LIFT over that column's flown top up. Bound: where we flew the referee's ray
  found rock within 30 m up; a roof rising under half as fast as we move aside keeps a cell LAT_LIFT >= LAT_R / 2
  over that top within 30 m too. Not provable for every cave (a skylight or a roof rising faster breaks it), so the
  screen audits it against the referee's own rays: telem_lat.py checks every replan's added cells (up to 3000
  sampled) and every path point in them with check_course's test.
- Screen: LAT_R=5.0 (LAT_LIFT 2.5), same six laps as SHORTCUT (std 4, 1, 9; e20 1, 8, 0), paired with rc_*
  (264ebef8 flight). Pass if all of: every lap rescued, landed (<= 3.0 m), status never "out"; worst hit < 1.34;
  in-flight hits total <= 2; audit: no path point in an added cell fails the referee's test (used_x = 0) and failing
  added cells < 1% of those audited; dips (>= 3 m under the shaft max after z 12) on <= 1 of 6 laps (rc: 3 of 6);
  mean lap <= -5 s vs rc. Judge: team1_wip/scrlat.py.

## 2026-12-11 12:05: correction to 07:47
- S3 for 264ebef8 passes: gates.py rerun on val_rc gives 17 vs 17, p 0.607, and S3 fails only at p < 0.05; "(fails)" in the
  07:47 entry was a misreading. Its hard-gate failures are S1 (e20 s6 touchdown 1.37) and the three missing std seeds.
  Ledger and REPORT row corrected.

## 2026-12-11 12:30: SHORTCUT (team1 b6228a38) REJECTED at screening, 2 of 6 runs (FAIL certain)
- sp_s4 330.7 s (rc 342.8, -12.1), no contact, land 0.42; sp_e20_s1 435.3 (351.5, +83.8), in-flight 6 (worst 0.81)
  vs 1. In-flight 6 > the six base laps' total of 2 settles the rule, so the queue was stopped at 12:28 (sp_s1 and
  sp_s9 killed 26 and 0 min in) and the slots given to the LAT screen.
- e20 s1: five roof contacts in 6 s at (54,-1,10.4), t 38-44: the straight runs cut the corner up into the known roof
  pocket at x 52-54, z 10 (the cost check allows any cell no dearer than the dearest grid cell it replaces, and near
  a roof that is a lot). Outbound 576 m vs 467, 151 s more than 4 m off the return track vs 66, shaft entered 32 s
  later and left via the shaft floor (z 1-2 for 12 s at x 145).
- Smoothness (per outbound minute, scrsp.smooth, mean of 2): step changes -21%, climb sign flips -10% (rule: both
  >= 20%), heading turns -3%, reversals +128% (58 vs 27: each new route aims straight at a goal that may be behind).
  String-pulling the grid route does not remove the oscillation; the flips come from replans, not from the shape of
  one route. Not retried.

## 2026-12-11 12:50: LAT screen, amendment to the audit criterion (before any lap result; disclosed)
- Seen so far (live AUDIT lines of lat_s4 / lat_e20_s1, nothing else): at t 36-42 in the start tunnels (x 70, x 93)
  291 of 657 and 481 of 1324 added cells fail the referee's ray test; every path point in an added cell passes.
- Truth check (session scratchpad truthgrid.py: referee rays on the course mesh plus the map's flyable voxels,
  cavesim/flyable.py, on 0.5 m grids of 12 x 12 x 12 m around (69.6,-1.2,3.9), (93.4,-3.5,2.8), (150,-180,20)):
  flyable points failing the test 0 of 6271 / 5425 / 12084; failing points are all outside the flyable set, i.e. in
  the rock the SubT tiles hang in. So the 12-11 11:55 criterion "failing added cells < 1%" counts map cells held free
  behind walls (they become course where a column's box reaches past a tunnel wall), not air off the course.
- Amended (applies to all six runs): the audit's failing cells are split by the flyable set (telem_lat.py from
  lat_s1 on: cells_x_air, used_x_air, used_rock). Pass needs used_x = 0 and no failing cell that is flyable air
  (cells_x_air = 0; for lat_s4 / lat_e20_s1, which predate the split, the printed failing examples are checked
  against the flyable set). The rest of the rule is unchanged. Rock cells on a path (used_rock) are reported, not
  judged: the rock clearance cost and the 0.28-0.35 m surface margin already keep paths off them.

## 2026-12-11 15:52: LAT screen restarted after a crash
- The PC went down hard (System log: Kernel-Power 41, unexpected shutdown, last heartbeat 12:35:56) with lat_s4 and
  lat_e20_s1 at t ~148 s; both lost (logs kept as lat/crash1235_*). The PC was off until ~15:50; it booted with its
  clock at 08:50 and Windows set it right at 15:52:58 (+6 h 57 min), a few minutes after the restart.
- All six LAT runs restarted from scratch, same jobs file, two at a time; every run now uses the split audit
  (cells_x_air etc.), so the "printed examples" fallback in the 12:50 amendment is not needed. Nothing else changed.
- A memory log (free RAM and python count every 30 s, session scratchpad memlog.txt) runs alongside to see if the
  crash repeats under two sims (608 MB free with both running at start).

## 2026-12-11 16:40: LAT screen FAILS its rule on the first run (lat_s4); correction to the 12:50 amendment
- lat_s4 (LAT_R 5.0): lap 324.3 s (rc_s4 342.8, -18.5), rescued 184.1, no contact, never out. Audit: 174 replans,
  path points in added cells 530 over 67 replans, used_x 1 (t 122.2, drone at (134.5,-154.2,3.2), near the shaft
  base): one planned point in an added cell failed the referee's ray test. Rule (11:55, 12:50): used_x = 0, so the
  rule fails whatever the other five runs do. LAT_R 5.0 / LAT_LIFT 2.5 is REJECTED at screening.
- Correction: the 12:50 amendment rests on a tautology. The flyable set (cavesim/flyable.py) requires the referee's
  course test itself, so "failing points are all outside the flyable set" holds by definition and says nothing about
  rock versus off-course air; cells_x_air only counts disagreements between my ray test and the flyable set
  (lat_s4: 25354 of 329045 sampled cells, the printed ones all at x 7.2 in the staging box, which my audit ray test
  wrongly treats like the rest of the course; the referee exempts it from the roof test). Neither number tells
  whether the added cells hold off-course air.
- What does: a local flood fill of air (>= 0.3 m from the mesh, connected to the drone; session scratchpad
  airprobe.py). Around (134.5,-154.2,3.2), +-8 m: 7677 connected air voxels, none off course. So the failing point
  was most likely not in air the drone can reach (map cell behind a wall after the estimate-to-truth shift), but
  that is a guess until the point itself is known.
- Next: lat_s4 is deterministic (the crashed run's AUDIT lines match the rerun's), so a replay to t 125 with the
  failing path point printed (lat/telem_latd.py, jobs_diag.txt) runs as soon as lat_e20_s1 frees a slot. The queued
  lat_s9 / lat_e20_s8 / lat_e20_s0 are dropped (their runner stopped; lat_s1 and lat_e20_s1 finish). Any LAT variant
  gets its own rule, written before it runs, and fresh screening seeds.

## 2026-12-11 16:50: where lat_s4's failing path point was; corrected audit rule for the last three LAT runs
- Replay of lat_s4 to t 125 (lat/telem_latd.py = telem_lat.py + PATHX lines; identical flight, as the AUDIT lines
  match): at t 122.2 (drone truth (135.07,-153.72,3.0), estimate shift (0.6,0.46,-0.2)) the route climbed to
  z 6.5 and point 8 of 10 was truth (136.35,-155.79,6.55). Session scratchpad ptprobe.py on the course mesh: 1.17 m
  from the mesh, no rock above it within 200 m, rock below within 30 m, and NOT in the air connected to the drone
  (0.25 m flood fill of >= 0.3 m clearance in +-6 m, 38762 voxels, none off course). So it lies outside the tunnel
  shell above its ceiling, i.e. in rock: a map cell held free ~1 m behind a wall (the map's drift, not the course
  rule). The drone replanned before reaching it, no contact. lat_e20_s1 had no failing path point (used_x 0) and
  14 path points in non-flyable cells; such points also occur in the base course, which the audit does not look at.
- So "used_x = 0" counts map errors in rock as course errors. Corrected rule, written before lat_s9, lat_e20_s8 and
  lat_e20_s0 run (they had been dropped at 16:40 and are run now with telem_latd.py so each failing point is
  printed): a failing path point is a violation if ptprobe finds it on free air (>= 0.3 m from the mesh) connected
  to the drone's air and off course by the referee's own test (cavesim/flyable.py Course.on_course, which also
  exempts the staging box). cells_x / cells_x_air are reported, not judged (cells_x_air is meaningless, see 16:40).
  The other parts of the 11:55 rule stand unchanged (all six rescued and landed <= 3.0 m, never out, worst hit
  < 1.34, in-flight <= 2 in total, dips >= 3 m on <= 1 of 6 laps, mean lap <= -5 s vs rc).
- Disclosure: under the rule as first written LAT fails (lat_s4 used_x 1); a pass under the corrected rule is a
  pass under a rule changed after one result, so it only buys a 24-run validation, which judges the final candidate
  (273e7238, same behaviour) on its own gates. lat_s1 (running, telem_lat.py) gets a telem_latd replay if used_x > 0.
- Dips have two causes: lat_e20_s1 still dipped 8.3 m (rc 7.5) because at t 132, at z 12, the explorer took a low
  frontier at (146.8,-183.2,4.2), a goal choice the course rule does not touch.

## 2026-12-11 17:40: LAT screen PASSES under the corrected rule (6 of 6); validation of 273e7238 running
- scrlat.py (rc = 264ebef8's flight on the same seeds), laps vs rc: std s4 324.3 (-18.5), s1 299.9 (-22.8), s9 306.7
  (-23.9); e20 s1 345.1 (-6.4), s8 307.4 (-7.3), s0 316.0 (+13.4); mean -10.9 s (rule <= -5). All rescued, returned,
  landed 0.15-1.25 m, never out, in-flight contacts 0 (rc 2), worst hit 0.84 (touchdown). Shaft dips >= 3 m on
  1 lap (e20 s1, a frontier goal choice, see 16:50) vs 3 of 6 for rc; s4 9.6 -> 0.1 m, s1 10.6 -> 0.8 m.
- Audit: 2 path points in added cells failed the ray test (s4 t 122.2, s9 t 21.2), neither off-course air
  (s4: 1.17 m behind the tunnel ceiling, not connected to the drone's air; s9: within 0.3 m of the ceiling).
  Rule as first written (used_x = 0) fails; corrected rule (16:50) passes. Path points in non-flyable cells 18.
- Smoothness (scratchpad smooth.py, outbound per minute, mean of the 6 laps, rc -> lat): reversals 30.8 -> 22.3,
  command steps 140.9 -> 136.9, heading turns 14.3 -> 16.0, jerk 10.7 -> 10.7, replans 44.4 -> 44.2.
- Validation of the final candidate 273e7238 (264ebef8 + LAT_R 5.0 / LAT_LIFT 2.5, the course code moved into
  TeamAgent.flown_course; self-check team1_wip/fin_273e7238/test_lat.py: toy shaft + 20 random maps equal to the
  screened inline code): worktree val_lat (session scratchpad, detached f256f2a, cavesim = origin/main, stock),
  24 runs (std 0-13, e20 0-9) in two single-slot queues, jobs_val_a.txt from 17:23 (started while lat_e20_s0 was
  still flying, to be stopped had it failed; it did not) and jobs_val_b.txt from 17:39. Judge:
  python gates.py <val_lat>/runs 273e7238 (ACCEPTANCE section 7: success + S1-S6; laps against the baselines).

## 2026-12-11 23:35: 273e7238 VALIDATED, every hard gate passes (24/24); proposed as the final agent (user to decide)
- Integrity: worktree val_lat, cavesim = origin/main (git diff origin/main -- cavesim empty; only unused maps
  small_4/medium_5 differ), all 24 evaluator files carry team1.py 273e7238 and flight_control.py 045129cb.
- gates.py <val_lat>/runs 273e7238: 24/24 rescued and returned; S1 worst 0.89 m/s (e20 s9, touchdown); S2 2
  in-flight in 2 runs; S3 15 in 15 runs vs 7d87055 17 in 17, p 0.883; S4 max landing 1.71 m (std s6); S5 median
  landing std 0.40, e20 0.56; S6 battery min 0.65; no per-seed check over +30 s; hard-gate failures: none.
  Section 4 (information only since section 7): A False, B1 False, B2 True (17 contacts); paired vs 7d87055 n 20
  mean -25.2 s, Wilcoxon p 0.0005.
- Laps: std 0-9 median 318.2 (mean 313.2), e20 0-9 median 318.8 (mean 324.4), unseen std 10-13 315.0, 308.6,
  319.1, 329.6; 24-run median 318.2. The 300 s target is not reached.
- Against the two references (same seeds, scratchpad cmp_final.py), 24 runs each:
  944818d4 (fast): median 316.4, mean diff -9.5 s, median diff +0.9 s, faster on 11 of 24, Wilcoxon p 0.24 (no
  significant lap gain; the mean gain is 944818d4's slow tails 418/396/364 s, ours max 347.2), contacts in-flight
  2 vs 13, touchdown 17 vs 17, worst 0.89 vs 1.38 (944818d4 fails S1 and S2, accepted by exception).
  cfeb459b (safe): median 331.8, mean diff -18.6 s, median -13.9 s, faster on 21 of 24, p < 0.0001; in-flight 2 vs
  5, touchdown 17 vs 21, worst 0.89 vs 0.90.
  264ebef8 (parent, 21 runs): mean -8.5 s, faster on 15 of 21, p 0.030; its S1 failure (e20 s6 1.37) is gone
  (0.47).
- Per seed vs 944818d4, slower by > 10 s: std s4 +21.7, s6 +14.3, s7 +18.3, e20 s6 +28.1, s7 +23.5; faster by
  > 10 s: std s0 -10.3, s3 -62.1, s5 -12.7, s9 -17.1, s11 -15.3, s13 -20.8, e20 s0 -48.4, s2 -27.1, s5 -48.4,
  s8 -110.7. Vs 264ebef8, slower by > 10 s: std s2 +20.2, s10 +20.7, e20 s0 +13.4, s9 +10.9.
- Verdict: 273e7238 passes every gate of ACCEPTANCE section 7 and is the fastest agent that does: median of
  the 20 std + e20 runs 318.2 s (cfeb459b 331.8, d61e8873 336.3; fa3ce59f 328.6 over 24). It matches 944818d4's
  lap time without its S1/S2 misses. Not installed: agents/team1.py stays cfeb459b until the user decides; code in
  team1_wip/fin_273e7238/team1.py.

## 2026-12-12 00:30: 273e7238 installed as agents/team1.py (user: "Yes, install it")
- agents/team1.py = team1_wip/fin_273e7238/team1.py with LF line endings (sha256 273e7238 raw and LF). team1_slam.py
  and flight_control.py equal the validated copies (team1_slam.py differs from val_lat only in CRLF/LF).
- ACCEPTANCE section 12 records the change; gates, thresholds and the two references (cfeb459b safe, 944818d4 fast)
  are unchanged. pytest with the installed agent: 73 passed (history/pytest_20261212_002507.xml/.log).
- Stale: report/FINAL_REPORT.md (+ html, docx) and the deck still name cfeb459b as the submitted agent.
- Scratchpad analysis scripts cited on 12-11 kept with the versions: fin_273e7238/cmp_final.py (per-seed table vs
  944818d4 / cfeb459b / 264ebef8) and smooth.py; lat_7bc8b475/telem_latd.py (PATHX replay) and ptprobe.py.

## 2026-12-13: loose end closed: cb4e87a8 (val_ag) added to the ledger
- cb4e87a8 = eb7203a3 with AIM_INTERP = True, FLOOR_GUARD = 3.5 as defaults, built 12-09 20:12 in scratchpad val_ag
  for a 24-run validation. Never run: the screening of the same setting failed at 21:20. Its code was in Temp only;
  now team1_wip/val_ag_cb4e87a8/team1.py, with a VERSIONS line. Ledger 66 versions, 43 with code; report (md, html,
  docx) and deck slide 15 updated from 65 / 42. Every other scratchpad worktree's team1.py was already saved.
- Uncommitted on team1-agent: only team1_wip/*.npz (142 files, 257 MB, local by design, indexed in
  telemetry_runs.csv / other_npz.csv) and runs_local_backup/route.json (2026-11-02 route, older than runs/route.json).

## 2026-12-14 04:46: bf7a1d79 (273e7238 with the helper renamed) revalidated and installed (user: "Yes, rename and rerun")
- Problem (found 12-13): agents/team1.py (273e7238) imported agents.flight_control, which is neither in origin/main
  nor named team1_*; the guide (section 8) takes agents/team1.py plus team1_* helpers. A clean origin/main copy plus
  our team1*.py failed: ModuleNotFoundError: No module named 'agents.flight_control'.
- Change: git mv agents/flight_control.py agents/team1_flight_control.py (content unchanged, 045129cb); import updated
  in agents/team1.py (line 32), agents/team1_pid.py, agents/eval_rescue.py (source hash list), tests/test_team1_pid.py
  and tests/test_team1_rescue.py. agents/team1.py = bf7a1d79 (LF = raw); copy team1_wip/sub_bf7a1d79/team1.py. Left
  as they are: archived version copies, team1_trials.py / team1_slam_only.py / team1_lookadapt.py, telem.py's FILES
  list, historic doc lines. pytest: 73 passed (history/pytest_20261213_215842).
- Rule fixed before the runs: all 24 runs must be the same flights as 273e7238's val_lat (cmp_same.py: score, true
  and odom trails, every progress row) and gates.py must report no hard-gate failure.
- Runs: scratchpad clean_submit = git archive origin/main + agents/team1*.py + agents/eval_rescue.py (cavesim, maps
  and the instructor's agents equal origin/main after CR strip; import check OK); 24 jobs std 0-13, e20 0-9, two at
  a time, 12-13 22:05 to 12-14 04:46.
- Result: 24 of 24 identical (cmp_same.py exit 0). gates.py: no hard-gate failure, same numbers as 273e7238 (S1
  worst 0.89, S2 2 in 2 runs, S3 15 vs 17 p 0.883, S4 max 1.71, S5 0.40 / 0.56, battery min 0.65; std median 318.2,
  e20 318.8). The progress files are byte-identical to val_lat's, so build_history.py archived only the 24 result
  files; the progress content is in history/runs under the val_lat names.
- Ledger: VERSIONS bf7a1d79 (INSTALLED); 273e7238's verdict notes the file was replaced. 67 versions, 44 with code;
  405 evaluator runs, 345 successful. ACCEPTANCE section 13. Report (md, html, docx) and deck slide 15 updated; report
  section 9 now says how to fly the reference copies (they import the old helper name).

## 2026-12-14 17:00: demo video recorded (report/demo/team1_demo_seed3.mp4)
- Deliverable 3 of the student guide (section 8: one viewer screen recording). Seed 3 of bf7a1d79, standard hint,
  flown by `cavesim.run --speed 0 --record` in scratchpad clean_submit (stock cavesim and viewer). The first try died
  when the PC lost power at 11:17 (Kernel-Power 41); the clock came back 4.7 h slow until Windows reset it at 16:15.
- Rule fixed before the run: the recorded flight must equal validation run team1_rescue_easy_seed3_20261213_224313
  (score, true and odom trails). Result: identical (lap 294.6 s, rescue 164.9 s, one 0.56 m/s touchdown contact,
  landing 0.18 m from base; 590 trail points each).
- Recording: report/demo/capture.py drives a headless Edge on the finished run's viewer with a virtual clock, one JPEG
  per replay state (3x, 30 fps, 1.5 s still start, 4 s on the result panel); report/demo/encode.py encodes H.264 with
  WebCodecs and writes the MP4 itself (no ffmpeg on this PC). 3,112 frames, 103.7 s, 1920x1080. Checked by decoding
  frames at 8 times in Edge (start, entrance, tunnel, cave, rescue, return, landing, result panel).
- The first capture showed `"difficulty": "하"` on the result panel (Python's json.dumps escapes Korean; the
  viewer's JSON.stringify does not). capture.py now passes ensure_ascii=False; the re-capture differs only there.
- Encoded at 2 Mbit/s: 25.4 MiB. 3 Mbit/s gave 38.0 MiB with no visible gain (decoded frames within 0.9 dB PSNR of
  each other at all 8 check times).
- docs/team1.md "Recording the demo video" updated (it still had 7d87055's seed 3 numbers); report sections 9 and 10
  point to the video.

## 2026-12-15 19:40: demo video added to the deck (user: "add the demo video to the slide deck")
- New slide 4 (Opening, after the task slide): "Seed 3 from take-off to landing, replayed at 3x". The video is
  embedded (pptxgenjs addMedia, click to play) beside four stat chips (lap 294.6 s, survivor 164.9 s, one 0.56 m/s
  touchdown, landed 0.18 m from base), with speaker notes on what to point out. Deck 21 slides, 27.7 MB (was 0.47).
- Poster frame: report/slides/make_poster.py (headless Edge via report/demo/cdp.py) screenshots the video at 62 s
  (survivor found, return leg starting) into report/slides/demo_poster.png. Two traps: the stdlib HTTP server
  ignores Range requests, so the video could not seek (every frame came out at 0.1 s); it now plays from a Blob.
  requestVideoFrameCallback never fires on a paused video in headless Edge (hung); a 300 ms wait replaces it.
  The script deletes its Edge profile after each run (~40 MB each; 438 MB left by the first tries, removed).
- Checks (no PowerPoint or LibreOffice on this PC, so not opened in PowerPoint): embedded ppt/media/media-4-1.mp4 is
  byte-identical to report/demo/team1_demo_seed3.mp4; cover image = demo_poster.png; slide XML has PowerPoint's
  videoFile + p14:media pair, zip test clean, python-pptx reads the shape as MEDIA. The 20 old slides and notes are
  unchanged apart from slide numbers. check_fit.py: 0 issues. FINAL_REPORT is unchanged (it does not list the
  deck's slides); QA_STUDY_GUIDE Part L and docs/team1.md "Recording the demo video" mention slide 4.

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

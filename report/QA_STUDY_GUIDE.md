# Team 1 cave rescue drone: Q&A study guide

Written 2026-12-14 for the individual Q&A with the professor. Every number here comes from the code
(`agents/team1.py`, `agents/team1_slam.py`, `agents/team1_flight_control.py`, `cavesim/`), from
`team1_wip/ACCEPTANCE.md`, `team1_wip/NOTES.md`, `team1_wip/REPORT.md` or from `report/FINAL_REPORT.md`.
Line numbers refer to the submitted `agents/team1.py` (file hash bf7a1d79 = version 273e7238).

How to use it:

1. Learn part A (the pitch and the numbers) until you can say it without notes.
2. Read parts B to F once, with the code open at the line numbers given.
3. Cover the answers in part G and answer each question aloud. Then do the self-test in part H without looking.
4. Part I lists what we never measured. If asked about one of those, say "we did not measure that", then say
   what we would expect and why. Never guess a number.

---

## Part A. The pitch and the numbers to know by heart

### A.1 Thirty-second version

"Our drone flies into an unknown cave, finds the survivor and lands back at base. It uses only its own sensors:
a 16-ring LiDAR, IMU, a downward range finder, GPS outside the cave and a survivor detector. A pose-graph LiDAR
SLAM corrects the drifting odometry, a 0.5 m occupancy map is built in the corrected frame, a grid planner picks
frontier goals toward the survivor hint, and a speed-capped PID follower flies the path. The submitted version
succeeded on 24 of 24 validation runs, median lap 318 s against the 500 s course limit, worst rock contact
0.89 m/s against the 2.0 m/s crash speed."

### A.2 Two-minute version (add these)

- We fixed our pass rules before testing (`team1_wip/ACCEPTANCE.md`): every seed must succeed, plus six safety
  gates S1 to S6. A faster version that failed a safety gate was rejected.
- Each change was a single switch, screened on six paired seeds, then validated on 24 runs (standard seeds 0-9,
  20 m hint error seeds 0-9, unseen seeds 10-13).
- The submitted agent is 25.2 s faster than our no-SLAM baseline (p 0.0005, paired Wilcoxon) and 18.6 s faster
  than the previous SLAM agent cfeb459b (p < 0.0001). Against cfeb459b all of the gain is at the shaft.
- What SLAM gives: map error at rescue median 1.2 m instead of 2.3 m, worst 4.9 m instead of 9.5 m; landing frame
  error under 0.1 m in every SLAM run with logs.
- We did not reach our own target of a 300 s median.

### A.3 Numbers to memorise

| what | value |
|---|---|
| course limit / our median lap | 500 s / 318.2 s standard, 318.8 s with 20 m hint error |
| fastest / slowest lap of the submitted agent | 294.6 s / 347.2 s |
| success | 24 of 24 (std 0-9, e20 0-9, unseen std 10-13) |
| unseen seeds 10-13 laps | 315.0, 308.6, 319.1, 329.6 (median 317.1) |
| worst single hit | 0.89 m/s (a touchdown, e20 seed 9); crash at 2.0 m/s |
| in-flight contacts | 2 in 2 runs (cfeb459b 4 in 4 runs, 944818d4 13 in 8 runs; 24 runs each) |
| touchdown contacts | 15 in 15 of the 20 runs (baseline 17 in 17) |
| landing distance from base | median 0.40 m std, 0.56 m e20; worst 1.71 m; limit 3 m |
| battery left, minimum | 0.65 |
| rescue time, median | 183.5 s std, 185.7 s e20 |
| time split | outbound 186-206 s, return + landing 133-138 s |
| return | about 360 m at 2.7 m/s mean |
| outbound | 430-470 m at 2.3-2.4 m/s |
| SLAM error at rescue (corrected) | median 1.2 m, worst 4.9 m (no SLAM: 2.3 / 9.5) |
| SLAM error at landing (corrected) | under 0.1 m in all 66 SLAM runs with logs |
| vs no-SLAM baseline 7d87055 | -25.2 s mean, faster on 15 of 20, Wilcoxon p 0.0005 |
| vs safe reference cfeb459b | -18.6 s mean, faster on 21 of 24, p < 0.0001 |
| vs fast reference 944818d4 | mean -9.5 s, median +0.9 s, faster on 11 of 24, p 0.24 (same speed, fewer contacts) |
| ledger | 67 versions (44 with code), 405 evaluator runs (345 successful), 4 accepted |
| survivor | (150, -237.3, 20): ~280 m straight line from base, 20 m up |
| base / entrance | (0, 0, 1.5) / (13.6, 0.1, 1.6) |

### A.4 Version names (you will be asked which is which)

| name | what it is | status |
|---|---|---|
| 7d87055 | first validated agent, no SLAM (odometry only) | frozen baseline; S3 reference |
| d61e8873 | SLAM + ROOF_BLOCK + LAND_HOLD | passes all gates since S1 = 1.34 |
| cfeb459b | d61e8873 + LEAN_FREE + SEARCH_FACE | "safe reference", submitted until 12-12 |
| 944818d4 | cfeb459b + FLOWN_UP | "fast reference", fails S1 (1.38) and S2 (13), accepted by exception |
| fa3ce59f | 944818d4 + MAP_BRAKE + SEARCH_NEAR | passes gates, no lap gain, not adopted |
| 264ebef8 | fa3ce59f + ROOF_CONFIRM | stopped at 21 of 24, S1 fail (1.37 touchdown) |
| 273e7238 | 264ebef8 + LAT_R 5.0 / LAT_LIFT 2.5 | validated 24/24, every gate passes, SUBMITTED |
| bf7a1d79 | 273e7238 with the helper renamed `team1_flight_control` | the file actually submitted; 24 identical flights |

Hashes are the first 8 hex digits of the sha256 of `team1.py`.

---

## Part B. The task and the simulator

### B.1 Rules (instructor's `docs/student_guide.md`, `maps/rescue_easy/map.json`)

- Map `rescue_easy` (DARPA SubT `simple_cave_01` tiles), one drone. Mission time 1200 s, battery 1200 s of hover.
- Rescue = within 3 m of the survivor with a clear line of sight (`update_rescue` in `cavesim/sim.py`; the line of
  sight goes to the survivor's position + 0.3 m in z).
- Return = land within 3 m horizontally of base after the rescue. Once landed you cannot take off again.
- Lap time = start to landing. Score keys: `lap_time_s`, `success`, `rescued_at_s`, `collisions`, `worst_hit_ms`,
  `out_of_course`, `battery_dead`, `final_drift_m`, `distance_m`.
- Failures: timeout, battery empty, crash (impact over 2.0 m/s or tilt over 75°), out of course for more than 1 s.
- Out of course (`check_course`): rays 30 m up and 30 m down. You are on course if rock is within 30 m below AND
  (you are inside the staging box OR rock is within 30 m above). This is why FLOWN_UP and LAT exist (part D.4).
- Forbidden: reading `maps/` files (truth, mesh, flyable grids, graph), simulator internals, copying the
  instructor's `agents/planner.py` (vDEMO). Helper files must be named `team1_*`.
- Grading example in the guide: basic success 40% (hidden 10 seeds), lap time 15% (median, ranking), 20 m error
  challenge 15%, report 25%, code 5%. vDEMO reference: 30/32 success, median 395 s (no error); 28/32, 445 s (20 m).

### B.2 `info` the agent gets

`target` (survivor hint), `target_error_m` (0 or 20), `entrance`, `entrance_route`, `staging_box`, `base`,
`home_radius` (3), `max_speed_xy` 3, `max_speed_z` 1.5, `detector_range` 6, `hover_endurance_s`, `mission_time_s`,
`agent_hz` 10, `rangefinder_max_range` 12.

### B.3 Sensors (`cavesim/config.py`, `cavesim/sensors.py`, `cavesim/api.py`)

| sensor | model |
|---|---|
| LiDAR | preset "lite" in all our runs: 16 channels x 256 azimuths, ±45° vertical, 10 Hz, 0.3-35 m. Per-column firing time (`lidar_t`) so motion smears a sweep. Returns drop with range (full detect to 8 m, 0.8 at 35 m), grazing angle, 1.5% dropout, a few cm of range noise. Rotor dust: false short returns below 1 m of floor. |
| LiDAR blind cone | the props sit 0.16 m above the sensor (mount z -0.13, props z +0.03) at 0.25 m radius: atan(0.16/0.25) ≈ 33°. Nothing above ~33° from horizontal is seen. |
| IMU | ADIS16448-like: noise, bias random walk, turn-on bias, 0.3% scale, misalignment, 108 Hz vibration, quantisation |
| range finder (down) | TFmini Plus, 0.1-12 m, 3 cm noise to 5 m; reads `inf` beyond 12 m and under 0.1 m |
| barometer | σ 0.1 m, drift 0.02 m/√s (we do not use it) |
| GPS | only with no rock within 200 m above (outside the cave); ~1 m horizontal / 2 m vertical wandering error (Gauss-Markov, 30 s) |
| odometry | `obs.pos`, `obs.yaw`: drifts (B.4) |
| survivor detector | 6 m range, 60° half field of view around the heading, needs line of sight, 0.2 m position noise |
| attitude | `obs.roll`, `obs.pitch`: no drift |

### B.4 Odometry drift (`update_odom` in `cavesim/sim.py`, default preset)

- Heading random walk: 0.0005 rad/√s.
- Heading noise per turn: 0.002 rad/√rad turned.
- Position noise: 0.01 m/√m flown, scale error σ 0.002.
- Degeneracy: from the scan's surface normals, the eigenvalues of mean(n nᵀ); in a direction no wall faces
  (straight smooth tunnel) the position noise is multiplied by up to 1 + 7 = 8 and a slow walk of 0.05 m/√s is added.
- Heading dominates: 1° of yaw error swings 150 m of later flight by 2.6 m sideways.

### B.5 Physics and disturbances (`cavesim/config.py`, `sim.py aero_disturbance`, `cavesim/onboard.py`)

- 1 kg quad, radius 0.2 m, thrust/weight 2.2, max tilt 25°, max 3 m/s horizontal, 1.5 m/s vertical, yaw rate 1.5 rad/s.
- Physics 240 Hz, agent 10 Hz. The agent sends a velocity (odometry frame) and yaw rate; an onboard PX4-style
  cascade flies it: velocity PI (KP 3, KI 1) → attitude P (Lee geometric, K 8) → rate PI (K 25) → mixer.
- Draft gusts σ 0.25 m/s², wall turbulence σ 1.5 m/s² within 1.2 m of rock (grows with closeness), ceiling suction
  up to 0.35 g within 0.8 m of the roof, ground effect up to 0.15 g within 0.6 m of the floor.
- Contacts: impact speed = velocity into the surface normal. Under 0.3 m/s ignored; 2.0 m/s or more = crash. A clean
  landing is a contact with a floor (normal z > 0.6) under 0.6 m/s while in landing mode.
- Landing mode (`cmd.land`): the sim descends at 0.5 m/s itself.
- Battery: drains 1/1200 per second of hover times (1 + 0.3 (speed/3)²), so full speed costs 30% more.

---

## Part C. The agent, one tick at a time

The whole agent is `TeamAgent.step()` (`agents/team1.py:1018`), called at 10 Hz. Draw this on a whiteboard:

```
 obs (odometry frame)
   │ dedust()                       drop rotor dust and own-airframe returns          :1325
   │ slam.update()                  keyframe? scan match, loop closure, optimise      team1_slam.py:245
   │ [entrance by GPS]              until GPS is gone at the last route point         :1026
   │ follow_graph()  correct()      new correction; move obs into corrected frame     :1354 :1348
   │ search triggers, stuck rule                                                      :1045 :1076
   │ integrate()                    log-odds map + blind column over us               :203
   │ remember()                     survivor sightings                                :943
   │ ROOF_BLOCK                     drop a goal above a confirmed roof                :1118
   │ battery/time budget, replan    plan(): course mask, cost, MCP, frontier score    :1131 :376
   │ follow_rescue()                PID toward a point 4 m ahead                      :765
   │ speed caps                     side, tube, closing, climb, blind, map brake      :1250-1284
   │ progress rule, yaw                                                               :1286 :1298
   ▼
 Command(vel = rot_z(-corr_yaw) @ v)   back to the odometry frame the autopilot flies in   :1322
```

### C.1 Start-up (`__init__`, around line 117)

- `rescue_target` = the hint. The map grid is sized from base and hint: 60 m margin below the smaller corner (30 m
  in z), 100 m beyond the larger (50 m in z). For the standard hint that is 620 x 796 x 198 cells of 0.5 m (about
  98 million cells; one int8 log-odds grid plus four bool grids is about 0.5 GB; a whole run needs about 1 GB).
- Follower PID: kp 1.4, ki 0, kd 0.6 (`self.flight`, line 132). Not the defaults of `team1_flight_control.PID`.

### C.2 Entrance (line 1026)

- Follows `entrance_route` with GPS position: v = 0.8·(goal - gps) - 0.2·v, at most 3 m/s; height held at 1.5 m
  over the ground by the range finder; yaw toward the goal (clipped 0.8 rad/s); `safe_velocity` brakes for rock.
- Ends when the last route point is within 2 m horizontally and GPS is gone (we are under rock).
- Maps and lays breadcrumbs during the entrance too.

### C.3 Modes

| mode | meaning | ends when |
|---|---|---|
| explore | outbound: frontier goals toward the hint; `searching` flag inside it | rescued (`all_seen`), battery/time short, nothing left to explore |
| return | fly home over the map or over breadcrumbs | within 0.6 m of the landing spot: hold |
| hold | hover over the spot | `must_hold()` false (a team rule; a single drone normally descends at once) |
| descend | sink and hand over to the sim's landing | `cmd.land`, then landed |

Battery/time budget (line 1131): home distance = map path cost or breadcrumb length; assumed home speed =
clip(0.9 x odometer / time, 0.8, 2.5) m/s; need = home / speed + 15 s. Go home if battery < need x 1.3 / 1200 + 0.06
or time + need > mission time - 10. Never triggered in validation (minimum battery left 0.65).

### C.4 Replanning (line 1142)

- Every 1.5 s (REPLAN_S), and earlier (at least 0.3 s after the last plan) when the path is used up to its last 8
  cells (about RESCUE_LOOK = 4 m; there the aim point would stop short and the PID slow down) or the search goal has
  already been seen (SEARCH_FACE).
- Return: replan every 3 s; if the map has no route, retrace breadcrumbs.
- Progress rule (line 1286): if the remaining path has not shrunk by 0.5 m in 8 s (PROG_S), blacklist that goal
  (explore) or switch to retracing breadcrumbs (return).
- Stuck rule (line 1076): 400 ticks (40 s) within 6 m and no headway to the hint for 40 s: mark the region spent,
  retrace 6 m of breadcrumbs for 20 s, then plan again.

---

## Part D. Mapping and planning

### D.1 Cleaning the scan (`dedust`, line 1325)

- Rotor dust (below 1 m of floor) answers single beams short of rock. Rock gives azimuth neighbours about the same
  range; dust is alone. A return under 2.2 m whose two nearest beam neighbours both differ by more than
  0.1 + 0.15 r is dropped.
- Above 1 m/s, returns under 0.45 m in the direction of motion are the airframe (the sweep starts 0.1 s earlier,
  where we were). Dropped. Rock beside or behind us at that range is kept (dropping it once let a shaft wall scrape).

### D.2 The occupancy map (`carve`, line 255; `integrate`, line 203)

- 0.5 m voxels (RES), log-odds stored as int8: hit +3, miss -1, clamped to [-6, 12]. A cell is rock when L > 0,
  free when known and L ≤ 0.
- Mapping uses 16 x 128 beams (MAP_BEAMS) out to 15 m (MAP_R): far returns are sparse.
- Each beam carves free cells up to 0.5 m short of its hit. A beam with no return carves nothing (it may be grazing
  rock or a dropout), so we never carve through a wall.
- The downward range finder adds a free ray and a floor hit.
- The cell we are in is set fully free (L_MIN): we are flying there.
- Surface points: a separate dictionary of hit points on 0.25 m keys (count up to 8, last tick). Recent points seen
  twice give the planner its fine clearance (D.5).
- Why log-odds: dust and dropouts give occasional wrong returns; one false hit does not make a cell rock, and
  free evidence is weaker (−1) than hit evidence (+3), so a real wall survives being crossed by a few beams.

### D.3 The blind column (`integrate`, lines 214-253)

- Straight up is the LiDAR's blind spot. Inside the cave on rescue maps, a 3 x 3 column over the roomiest spot within
  3 m is assumed free, weakly (L = -1, flag `assumed`): one LiDAR hit turns it back into rock.
- Height: min(roof gap - 1.5 m, 4 m, survivor height + 1 m - our height). Needs at least 1.2 m of room at that spot
  and at least 1 m of column. If room around us drops under 1 m, the assumed cells not yet measured go back to unknown.
- Why: without it a shaft is only "known" from cells seen from its walls, and seed 6 took 53 s to climb 8 m.

### D.4 The course mask (`plan`, lines 385-410; `flown_course`, line 321)

The referee fails you after 1 s off course, so the planner only uses cells it can show are on course:

- measured course: rock measured within 30 m below and within 30 m above (same as the referee's rays);
- on the way home, the staging box;
- cells we have flown and the assumed blind column;
- FLOWN_UP: every free cell straight above a flown cell, up to the next rock, with a floor measured within 30 m.
  Reason: where we flew, the referee's ray found rock within 30 m up, so a cell higher in the same column has that
  rock even nearer. In the tall lower shaft (roof ~33 m above its floor, out of the beams' sight) only flown cells
  were course, so paths from the top of a climb went 8-11 m back down and up again.
- LAT (LAT_R 5 m, LAT_LIFT 2.5 m): known free cells with a measured floor, within a 5 m box beside a FLOWN_UP column,
  from 2.5 m above that column's flown top. Argument: a roof rising less than half as fast as we move aside keeps
  rock within 30 m (LAT_LIFT ≥ LAT_R / 2). Not provable for every cave (a skylight breaks it), so the screen audited
  it against the referee's own rays.
- The mask is dilated one cell, because a straight aim line can clip a cell beside the path; the sim allows 1 s.

### D.5 Cost and search (`plan`, lines 411-480)

- Free cells: known with L ≤ 0, or flown (narrow gaps between stalagmites can be thinner than a voxel).
- Rock clearance: Euclidean distance transform of rock, lowered by the distance to recent surface points (within
  1.5 m). Cells closer than 0.28 m (near us) or 0.35 m to a surface point are blocked.
- Cost per cell: 1 + 6·max(1.5 - clearance, 0) + 20·max(1.2 - roof gap, 0), infinite where not free.
  1.5 m because under 1.1 m the side cap slows the drone; the roof term keeps paths out of the suction zone.
- `skimage.graph.MCP_Geometric` (minimum-cost path, Dijkstra on the 26-connected grid, geometric step lengths,
  vertical step weight Z_COST = 1.0) from our cell to all cells; traceback gives the path. The cost to the landing
  spot is computed every plan (`home_cost`).
- If our own cell is blocked (drift, quantisation), join a nearby finite-cost cell within 1.5 m only if the live
  scan shows the line free.

### D.6 Choosing the goal (`plan`, lines 482-592)

- Frontier = free cell next to three cells deep of never-seen space, with at least 9 unknown cells in its 3x3x3
  neighbourhood (a real unexplored face gives exactly 9; a hole between beams gives fewer). On rescue maps it must
  also be measured course, or the top of the assumed column.
- Not searching, the hint cell itself (or the nearest reachable cell within 3 m of it) is taken directly when reachable.
- Searching: candidates are unsearched floor cells (free with rock below) within max(12 m, error + 2% of distance
  flown) of the hint.
- Clusters under 3 cells are dropped; spent regions (8 m), blacklisted goals (2.5 m) and frontiers at or above a
  roof that stopped us are removed.
- Score (lower wins):
  - travel cost x 0.2 (TRAVEL_W);
  - + 2 x distance to the hint (z weighted 0.4); while searching with an error, distance outside the error ball only;
  - + 10 if the cluster has under 30 cells (LiDAR shadow on chamber floors, not tunnel mouths);
  - + 30 x max(1 - clearance, 0);
  - + 1.5 x trust x height given back from the survivor's level (trust = 1 - error/20, so 0 with a 20 m error);
  - - 4 for cells within 3 m of the current goal (hysteresis, HOLD_BONUS).
- The winning cell is moved to the most open cell of its frontier face within 3 m (paths along walls were 13% of
  outbound time within 0.8 m of rock).

### D.7 Breadcrumbs (`add_crumb`, `crumb_path`, lines 1372-1400)

- A crumb every 2 m; if we come within 2 m of an older crumb, the loop between is cut. Crumbs are stored relative to
  SLAM keyframes, so they move when the graph moves.
- Home path fallback: join the trail at the crumb in clear sight within 6 m that minimises distance + trail length.

---

## Part E. SLAM (`agents/team1_slam.py`)

### E.1 What it outputs

One correction `corr = (yaw, t)`: world ≈ rot_z(yaw)·odom + t (`Slam.corr`, line 348). The agent moves every
observation into this corrected frame (`correct`, team1.py:1348), keeps map, crumbs and plans there, and turns the
velocity command back into the odometry frame for the autopilot (team1.py:1322).

### E.2 Keyframes (`Slam.update`, line 245; `points`, line 228)

- Anchor: the scans of the first 5 s (ANCHOR_S), while odometry is still exact. Held fixed (prior 1e8 in the solver).
- Then a keyframe every 2 m flown (KEY_DIST) or 3 s (KEY_T), so hovering and turning still get matched.
- Each keyframe keeps the last 10 sweeps, every 4th return between 0.5 and 30 m, in its own frame.
- Deskew: every return is moved back along the velocity and turn rate to where it was fired, using the per-beam
  firing time + 5 ms (LIDAR_DT; matches turned 0.2% too far per radian without it).
- Voxelised: 0.2 m reference cloud with normals (PCA of 10 neighbours) and weights (flat patch 1, corner or rubble
  0.2), and a 0.35 m copy as the matched side.

### E.3 Edges (`add_key`, line 272)

| edge | to | kept when |
|---|---|---|
| odometry | previous keyframe | always; variance grows per edge, per metre, per second (position) and per second and radian turned (yaw) |
| sequential scan match | keyframes 1, 2, 4, 8 back (SEQ) | fitness ≥ 0.35, RMSE < 0.1 m, within 0.5 m and 0.05 rad of odometry |
| loop closure | the 2 nearest keyframes older than 30 s within 8 m (and 3 m in height), or the anchor within 25 m | fitness ≥ 0.5, RMSE < 0.1 m, correction < 0.2 rad and < 2 m + 5% of the distance flown between them, and confirmed by a second closure within 3 keyframes (0.5 m, 0.03 rad) |

Why match 1, 2, 4 and 8 back: far keyframes tie heading over more metres, so heading does not random-walk with
odometry's turning noise. Why the 0.5 m / 0.05 rad gate on sequential matches: odometry over a few metres is good
to centimetres, so a bigger disagreement means the match slid along a featureless wall.

### E.4 Scan matching (`match`, line 99; `_plane_terms`, line 136)

- Point-to-plane ICP over 4 unknowns (x, y, z, yaw). Residual r = n·(R(yaw)p + t - q), with q the nearest reference
  point and n its normal. Jacobian row [n, n·∂(Rp)/∂yaw].
- Gauss-Newton steps with gates shrinking 1.0, 0.6, 0.4, 0.3 m; Cauchy weights w = weight / (1 + (r/s)²) with
  s = gate/3 so a few wrong neighbours do not pull. Stops when the step is under 1e-4. Needs ≥ 100 matched points.
- Loop closures first run point-to-point steps (closed-form 2-D Procrustes yaw from the cross-covariance, then the
  translation between centroids) with gates 6, 4, 3, 2, 1.5 m, so several metres of drift still converge.
- Covariance = max(rmse, 0.02)² · H⁻¹ · (points / 80) + floor (3 cm, 3 cm, 3 cm, 0.002 rad). The factor 80
  (ICP_EFF) says neighbouring residuals are correlated, so about 80 independent returns per match. A direction no
  wall faces gets almost no information, so odometry carries it in the graph. This is how the SLAM handles the same
  degeneracy the simulator puts into the odometry.

### E.5 Optimisation (`Graph.optimize`, line 176)

- Sparse Gauss-Newton over (x, y, z, yaw) of every keyframe, up to 10 iterations, after every new keyframe.
  Residual of an edge: the measured relative pose minus the relative pose of the current estimates. Normal equations
  built with `scipy.sparse`, solved with `spsolve`.
- Loop-closure edges are robust: weight / (1 + χ²/9). After optimising, any closure with χ² > 30 is dropped and the
  graph optimised again (`check_loops`, line 337).
- Roll and pitch are not estimated: the simulator gives them without drift, from the attitude estimate.
- Self-test: `python -m agents.team1_slam` (ICP on a synthetic tunnel, a square loop with 3° per corner fixed by one
  closure).

### E.6 How the map follows the graph (`follow_graph`, team1.py:1354; `redraw`, :293)

- Every scan is stored with its keyframe index and its pose relative to that keyframe.
- When any keyframe has moved more than 1 m (yaw counted at 10 m per radian), in explore or return, at most once
  per 10 s: rebuild the whole grid from stored scans at their new poses (last 20 s in full, older thinned to ~400).
- If our own corrected position jumps by more than 0.5 m, plan again at once.

### E.7 What SLAM achieved (FINAL_REPORT section 4)

| | 7d87055 (no SLAM) | cfeb459b | 944818d4 | 273e7238 |
|---|---|---|---|---|
| corrected error at rescue, median | 2.3 m | 1.5 m | 1.4 m | 1.2 m |
| corrected error at rescue, worst | 9.5 m | 3.1 m | 3.3 m | 4.9 m |
| corrected error at landing, worst | 1.0 m | 0.07 m | 0.07 m | 0.09 m |
| raw odometry error at landing, median | 2.3 m | 4.2 m | 2.5 m | 2.3 m |

- Outbound: scan matching holds heading, but position along featureless tunnels still drifts until a loop closes.
- Return: flying back over the way out gives loop closures, and the anchor near home a final one. So landing is
  done in the SLAM frame; GPS only overrides it if they disagree by more than 3 m (line 1091). GPS was 0.21-2.07 m
  off at landing, our frame 0.06-0.79 m (15 runs, comment at line 1092).
- Worst case: standard seed 13, corrected frame 4.9 m off at rescue while raw odometry was 2.8 m off (correction
  made it worse there). 3 of 24 runs over 3 m at rescue. All still rescued and landed within 1 m. Cause not traced.
- No-SLAM worst (seed 2, 9.5 m): the exact hint, placed in the drifted frame, fell in rock; search only started via
  the 30 s rule; 44 s search; 391.7 s lap. With SLAM: 311.3 s (cfeb459b), 318.2 s (273e7238).

---

## Part F. Control: following the path and the speed caps

### F.1 The follower (`follow_rescue`, line 765)

- Aim point: the furthest path vertex within 4 m (RESCUE_LOOK) whose straight line is clear on the map.
- PID on the aim error e: v = 1.4 e - 0.6 v_measured (kd acts on measured velocity, ki 0). In steady state
  v = 1.4 e / 1.6 = 0.875 e, so a 4 m aim asks for 3.5 m/s and the 3 m/s cap rules in open tunnels.
- Speed = min(3 m/s, side cap), then the brakes below.

### F.2 The caps, in the order applied in `step` (lines 1250-1284)

The side cap is applied first, inside `follow_rescue`; the rest follow in `step` in this order.

| cap | formula | where | why |
|---|---|---|---|
| side cap | max(0.6, 1.2 + 3·(r − 0.5)) from the nearest rock beside/above (floor below −0.45 m ignored) | `side_cap` :814 | wall turbulence within 1.2 m; full speed from 1.1 m |
| avoid push | rock within 0.7 m: push 0.8 × closeness away from it (weighted mean direction; not while descending) | `avoid` :625 | keep off walls |
| climb cap | min(1.5, √(3·(roof gap − 1.2)), lean cap) on vertical speed | `climb_cap` :642 | stop 1.2 m below a roof at 1.5 m/s² (suction leaves little to brake with) |
| lean push | under a wall leaning over the climb, move out into the shaft, at most 0.5·(room − 0.8) (LEAN_FREE) | :1259 | creeping up along the rock got pushed into it |
| tube brake | along v, rock in a 0.3 m tube: √(2·3·(d − 0.6)) − 0.3 | `safe_velocity`, team1_flight_control.py:19 | stop before rock straight ahead; 3 m/s² ≈ 2/3 of g·tan 25° = 4.6 m/s² |
| closing brake | speed toward the nearest return ≤ max(0.4, √(2·3·(d − 0.5))) | `closing_brake` :826 | walls met at a slant, the outside of bends |
| roof suction exit | roof gap < 0.8 m: vz ≤ max(−1.2, 0.7 − range_down), i.e. descend at up to 1.2 m/s, not below 0.7 m over the floor | :1274 | leave suction before it pulls |
| vertical damping | roof gap < 2 m: vz += 1.5·min(vz − v_measured, 0) | :1276 | push back harder than the autopilot |
| floor guard | vz ≥ 0.7 − range_down; if floor unseen, sink at most 1.5 m/s (floor last seen > 2 m) or 0.5 m/s | :1280 | do not hit the floor; range finder blind beyond 12 m |
| blind climb | climbing > 25° above the body's horizon: speed ≤ 1.5 m/s | `blind_climb` :842 | LiDAR sees nothing above 33°: rock appears ~1 m off |
| map brake | in such a climb, first mapped rock in a 20° cone (9 rays, 0.5-2.0 m): speed ≤ max(0.4, √(2·1·(r − 0.5))) | `map_brake` :856 | the map saw that rock earlier, the LiDAR cannot now |
| overall | |v| ≤ 3 m/s | :1284 | airframe limit |

Stopping-distance logic in one line: from v = √(2 a d) you can stop within d at deceleration a. Every brake above
is that formula with a margin (0.5 to 1.2 m) and a floor speed (0.4 m/s, where a touch is harmless).

### F.3 Climb cap details (`climb_cap`, line 642)

- Roof estimate: returns more than 0.2 m above us and more than ~27° above the horizontal (horizontal distance
  < 2 × height). For each, fit a patch of up
  to 64 neighbours within 0.9 m (PCA). A ceiling patch is flat, two-dimensional and faces down (|n_z| > 0.6); its
  plane is projected over our head, but no lower than the patch itself minus 0.3 m.
- Map roof: first rock in the map column within 4 m over us (holds the roof seen earlier when it was ahead).
- Lean cap: for every return rising more than 0.2 (sine), √(3·(d − 0.8)) / rise; at least 0.5 m/s.

### F.4 Yaw (line 1298)

- Moving faster than 0.4 m/s horizontally: turn toward the velocity (gain 2).
- Creeping in explore: look at the goal.
- Exact hint within 12 m (and over 0.5 m away horizontally): point the camera at the hint, until 5 s after a search
  starts (spinning took 5-6 s to sweep over a survivor already within 3 m).
- Searching with a 20 m error (SEARCH_FACE): look at the floor cell being surveyed. Otherwise spin at 0.6 rad/s.

### F.5 Survivor (`remember`, line 943; lines 1227-1232)

- A detection's position (body → world) replaces the hint.
- While the survivor is visible, fly at 0.8 × its relative position, at most 2 m/s, at least 1.1 m above the floor.
- Rescued (our flag) when the detection is under 2 m away; then `all_seen` sends us home. The referee needs 3 m, so
  2 m leaves 1 m for the 0.2 m detector noise and our pose error.

### F.6 Hint search (lines 1045-1068; FINAL_REPORT 6.4)

- Start searching when within max(5 m, error) of the hint, or after 30 s within 5 m + 2% of distance flown (drift
  can put an exact hint inside rock), or with an error, 30 s within error + detector range (SEARCH_NEAR).
- With a 20 m error the hint is inside rock 6-20 m from any flyable space on seeds 0-9.
- Search goals: nearest unsurveyed floor within the error ball first (no pull inside it); floor outside costs 2 per
  metre. "Surveyed" = inside the camera cone (55° half angle, `SEARCH_FOV`) within 5 m (`mark_searched`, :362).
- Effect: 20 m error costs 0.6 s median lap, 11.2 s mean, rescue 2.2 s later. cfeb459b: 12 s. No SLAM: 28 s.

### F.7 Landing (lines 1164-1223)

- Return lands on the base position in the corrected frame (GPS check only). Last 3 m: straight in. Within 0.6 m:
  hold, then descend.
- Descend: vz = −min(1.2, max(0.25, 0.8·(floor − 0.4))) above 0.3 m, −0.2 below; under 1 m extra vertical damping;
  above 1 m pull toward the spot 0.8/s; under 1 m only brake drift (−0.5 × v) plus LAND_HOLD, a 0.25 m/s pull back
  to the spot between 1.0 and 0.3 m; horizontal command at most 0.5 m/s.
- Hand-over (`cmd.land`) under 0.3 m when slow sideways (< 0.25 m/s), on the floor, or after 2 s low.
- Why hand over at all: only the sim's landing mode counts as a landing. That mode descends at 0.5 m/s and counts a
  landing only under 0.6 m/s total, so floor gusts (1.3-1.75 m/s² this low) and ground effect produce touchdown
  contacts.

---

## Part G. Likely questions and model answers

### G.1 Overview

**Q. Summarise your system.** Part A.1. Then the pipeline: sensors → dedust → SLAM correction → log-odds map →
course-masked cost grid → frontier goal → 4 m aim PID → speed caps → autopilot.

**Q. What is new in your final version compared with earlier ones?** Five switches on top of cfeb459b: FLOWN_UP,
LAT (5 m / 2.5 m), MAP_BRAKE (2 m), ROOF_CONFIRM, SEARCH_NEAR. Each was screened alone on paired seeds first.

**Q. Did you use anything you were not allowed to?** No. The agent reads only `info` and `obs`. No map files, no
simulator internals, no vDEMO code. Validation ran on the instructor's unmodified `cavesim/` (`git checkout
origin/main -- cavesim` in a fresh worktree). bf7a1d79 was rerun in a clean copy of origin/main plus only our
`agents/team1*.py` and the evaluator, because the earlier file imported a helper not named `team1_*`.
Offline analysis in the report uses the true geometry, but only on stored trails, after the runs.

**Q. Why Python modules named team1_*?** The student guide takes `agents/<team>.py` plus helpers with the same
prefix. A clean copy failed with `ModuleNotFoundError: agents.flight_control`, so we renamed it and re-ran all 24
runs: identical flights (same score, trails and every progress row).

### G.2 SLAM

**Q. Why pose-graph SLAM and not an EKF?** Odometry error is mostly heading, which grows without bound; a filter
fixes only the current pose, while a graph re-optimises all past keyframes when a loop closes, so the whole map moves
with it (that is what `redraw` uses). The return over the way out gives many loop closures for free.

**Q. Why only x, y, z and yaw?** Roll and pitch come from the attitude estimate, which is gravity-referenced and does
not drift in this simulator. Yaw is the unobservable one and the dominant error. 4 DoF also makes ICP and the graph
smaller and better conditioned.

**Q. How do you avoid a wrong loop closure in a cave that repeats itself?** Five filters: fitness ≥ 0.5 and RMSE
< 0.1 m; correction under 0.2 rad and under 2 m + 5% of the distance flown between the two keyframes (drift grows
about 2%); a second closure within 3 keyframes must agree within 0.5 m and 0.03 rad; closures are robust-weighted in
the solver; any closure with χ² > 30 after optimisation is dropped and the graph re-solved.

**Q. What happens in a long straight tunnel?** ICP gets no information along the tunnel axis. The match covariance
comes from the plane normals it used, so that direction has huge variance, and the odometry edge carries it. The
error along the tunnel stays until a loop closure. This is the same degeneracy the simulator puts into odometry.

**Q. What is deskewing and why do you need it?** One sweep takes 0.1 s; at 3 m/s the drone moves 0.3 m during it.
Each return is moved back to the pose it was fired from using the per-beam time stamp, our velocity and turn rate.
We add 5 ms to the stamps: without it matches over-rotated by 0.2% per radian on seeds 2 and 7.

**Q. Why keyframes every 2 m or 3 s?** 2 m keeps consecutive keyframes overlapping heavily for ICP; 3 s means that
hovering or turning on the spot still produces matches (turning noise is a drift source).

**Q. How do you know SLAM works?** The evaluator logs the true pose; we compare the corrected frame with it in the
progress files. Median error at rescue 1.2 m vs 2.3 m without SLAM; under 0.1 m at landing in all 66 SLAM runs
with logs. Plus the self-test in `team1_slam.py`.

**Q. Why is your worst rescue error (4.9 m) larger than the references'?** Honest answer: on standard seed 13 the
correction made the frame worse than raw odometry (4.9 vs 2.8 m) at that moment. 3 of 24 runs were over 3 m at
rescue. All still rescued and landed within 1 m. We did not trace the cause; a likely candidate is a match that slid
along a degenerate stretch, but that is a guess.

**Q. Does the map get corrected too?** Yes. Scans are stored per keyframe; when the graph moves a keyframe by more
than 1 m, the grid is redrawn from all scans at their new poses (at most every 10 s). Breadcrumbs ride on keyframes.

**Q. How much does the SLAM cost computationally?** We did not profile it. A lap of ~320 s simulated takes about
15 minutes of wall time with two simulations running, but that includes the simulator's LiDAR ray casting and
240 Hz physics. It is Python, not tuned for real time.

### G.3 Mapping and planning

**Q. Why 0.5 m voxels?** Fine enough for the narrow rescue passages (the drone is 0.4 m across), coarse enough
that the grid (~98 M cells) and the distance transforms stay fast enough. Fine clearance comes from the 0.25 m
surface points, not the voxels.

**Q. Why log-odds with +3 / −1?** Dust, dropouts and noise give stray returns. Hit evidence is stronger than miss
evidence, so a wall stays a wall when a few beams pass near it, and one false hit is cleared by a few misses.
Clamping at −6 / 12 keeps the map able to change.

**Q. What is a frontier?** A free cell next to unseen space three cells deep, with at least 9 unseen cells in its
3x3x3 neighbourhood. The 9 separates a real unexplored face from a hole between beams.

**Q. How do you choose where to go?** Score = 0.2 × travel cost + 2 × distance to the hint + penalties (small
clusters, low clearance, giving back height) − hysteresis bonus. Then the most open cell of that frontier face.

**Q. Why MCP_Geometric?** It is a tested Dijkstra on an n-D cost array in scikit-image, gives all costs from one
start at once (we need the cost to every frontier and to home), and handles diagonal step lengths.

**Q. What is the "course" rule and why does the planner care?** The referee checks rays 30 m up and down; out of
course for 1 s is a failure. In a tall shaft the roof is out of the LiDAR's sight, so the measured map cannot prove
the air is on course. FLOWN_UP proves it for columns above where we flew: the referee's own ray found rock above us
there, and a higher cell in the same column is nearer to that rock. LAT extends it sideways at the top of a climb.

**Q. Isn't LAT unsafe? How did you check it?** The argument needs the roof not to rise too fast sideways, which a
skylight could break. So the screening run audited every added cell against the referee's ray test offline. Two path
points failed; we traced both: one 1.17 m behind a tunnel ceiling (map drift, inside rock, not reachable air), one
within 0.3 m of the ceiling. Neither was off-course air, the drone never went off course. But: our audit rule was
corrected after the first result (the first version could not fail, the second counted map errors in rock), we wrote
that down, and the 24-run validation on the unchanged gates decided.

**Q. Why 1.5 m clearance in the cost?** Under 1.1 m the side cap slows the drone; with 1.0 m paths took the bottom
of slots whose top was twice as wide (a 0.99 m/s hit, 15 s lost on two seeds).

### G.4 Control and safety

**Q. Why 3 m/s?** It is the airframe limit (`max_speed_xy`). Vertical is limited to 1.5 m/s.

**Q. Derive your tube brake.** To stop within distance s at deceleration a: v = √(2 a s). We use s = d − 0.6 m
(d = nearest return in a 0.3 m tube along the velocity), a = 3 m/s² (two thirds of the g·tan 25° = 4.6 m/s² that the
25° tilt limit gives), and subtract a 0.3 m/s margin. Returns closer than 0.6 m are ignored when under 1 m of floor
(dust), else closer than 0.25 m.

**Q. What is the blind cone and what do you do about it?** The props block the LiDAR above ~33° (atan(0.16/0.25)).
Rock up ahead in a steep climb appears only about 1 m away, too late at speed. So above 25° climb we cap speed at
1.5 m/s (blind climb) and brake for rock the map already saw (map brake, 2 m, 1 m/s²). Most hits above 1.2 m/s in
our history happened climbing into this cone.

**Q. What is the roof trap?** Ceiling suction pulls up to 0.35 g within 0.8 m. In tall chambers a frontier can sit
under a roof the LiDAR cannot see; climbing at 1-1.5 m/s the drone sees it at ~0.4 m, too late, and suction pins it
(hits 1.24-1.44 m/s in rejected variants). Defences: climb cap √(3·(gap − 1.2)), map roof memory, ROOF_BLOCK drops a
goal over a confirmed roof, ROOF_CONFIRM only trusts a roof the map also holds.

**Q. Why ROOF_CONFIRM?** In the shaft, 10 of 12 false roof firings had no rock in the map within 4 m: steep shaft
walls read as roof. Each sent the climb back down and around. Requiring map rock within 1 m above the roof gap
removed those.

**Q. What are in-flight versus touchdown contacts?** Any rock impact of 0.3 m/s or more that is not a clean landing.
Split at the switch to descend mode in the 10 s progress rows. Submitted agent: 2 in-flight in 2 runs, 15 touchdown
in 15 of the 20 runs. All touchdown contacts are low speed (worst 0.89 m/s).

**Q. Why so many touchdown contacts? Could you fix them?** We tried: eight landing rules on a 160-landing bench
(20 seeds each). The pass rule was at most 7 touchdown hits (the old rule had 11); none got there (8 to 14). The rate is set by the simulator's floor gusts and its
landing mode (fixed 0.5 m/s descent, the drone almost weightless at the floor), not by our hand-over. So we changed
the S3 gate to a significance test and stopped landing work.

### G.5 Speed, altitude, slope, hint (the four topics the professor named; FINAL_REPORT section 6)

**Q. Should you fly slower to map better?** In this simulator no. Odometry noise accumulates per metre, not per
second, so the per-distance error does not depend on speed; only the heading random walk grows with time (≈ 0.009
rad over 300 s, 1.3 m at 150 m), so flying slowly adds drift. LiDAR smear grows with speed but deskewing removes it.
Data: for 273e7238 raw error per metre shows no speed pattern (correlation −0.01), corrected error is lowest in fast
windows (0.3 m at ≥ 2.9 m/s, they are mostly on the return after closures), and per-run mean speed vs final error
correlation 0.05. The price of speed is safety near rock, which the caps handle. At 2 m/s the return would take
180 s instead of ~130 s.

**Q. High or low?** No altitude policy. Clearance cost and "most open cell of the face" put the drone mid-passage:
median 3.6 m above the floor out, 3.7 m back (p10-p90 1.4-6.0 m), 3.9 / 3.8 m below the ceiling. Both ends are
costly in this simulator: ceiling suction and the blind cone above, dust and ground effect below. Not an ablation.

**Q. Follow the slope down or hold altitude?** No explicit rule; the path decides. Outbound the drone follows 38% of
a floor drop (129 windows), return 54% (227 windows), limited by the 1.5 m/s vertical speed. Not an ablation.

**Q. How do you handle the 20 m hint error?** Parts F.6. Effect: +0.6 s median lap, +11.2 s mean. All error-20 runs
of every agent succeeded.

### G.6 Method and statistics

**Q. How did you decide that a change is better?** Rules fixed before the first run (ACCEPTANCE.md, 2026-12-04):
success on every seed plus S1-S6, then performance. Screening: six paired seeds against the parent's laps on the
same seeds, each with its own written pass rule. Only a pass earns the 24-run validation, judged by `gates.py`.

**Q. What are S1-S6?**
S1 every hit < 1.34 m/s (67% of crash speed); S2 in-flight contacts ≤ 9 in ≤ 8 runs over 20; S3 touchdown contacts
not significantly more frequent than the baseline's (one-sided permutation test, p < 0.05 fails); S4 every landing
≤ 3.0 m; S5 median landing ≤ baseline + 0.25 m (0.76 std, 1.01 e20); S6 battery ≥ 0.55 in every run.

**Q. Why did you change gates during the project?** Three changes, all recorded with the reason and the user's
decision: S4 1.5 m → 3.0 m (the course's own radius); S3 count ≤ 17 → permutation test (a candidate exactly as good
as the baseline failed the count half the time); S1 1.2 → 1.34 m/s. Honest point: the S3 and S1 changes were made
after some results were known; we wrote that down. The submitted agent's worst hit is 0.89, so it passes the old S1
of 1.2 too, and its S3 count (15) passes the old count rule (≤ 17). It would fail the old internal S4 of 1.5 m
(worst landing 1.71 m, std seed 6); the course's own limit, and our S4 since 2026-12-08, is 3 m.

**Q. Why the Wilcoxon signed-rank test?** Laps are paired by seed and hint (same seed = same noise and gusts), and
lap times are skewed (slow tails), so a paired non-parametric test fits. One-sided because the question is "faster".

**Q. Why a permutation test for S3?** Per-run touchdown counts are mostly 0 or 1, not normal; a permutation test of
the difference of means uses their own scatter. 200 000 resamples, seed 0, in `team1_wip/gates.py`.

**Q. You tried 67 versions. Isn't the final p-value cherry-picked?** Partly yes: screening used seeds from 0-9, the
same seeds as validation, so there is selection on those seeds. Two things argue against overfitting: unseen seeds
10-13, never used for tuning, gave 315.0, 308.6, 319.1, 329.6 (median 317.1, same as seen seeds), and every rejected
version stays in the ledger. The hidden grading seeds are the real test.

**Q. Is the simulation deterministic?** Yes for a given seed and code: bf7a1d79 reproduced 273e7238's 24 flights
exactly. That is also why screening uses paired seeds: a change that alters the route changes the whole outbound,
so two seeds never prove anything.

**Q. Why didn't you reach 300 s?** Time split: return ~130 s is near the limit (360 m at 2.7 m/s mean vs 3 m/s).
The outbound flies 430-470 m at 2.3-2.4 m/s because it explores, replans and climbs the shaft under the 1.5 m/s
vertical limit. Every route-level speed-up we tried (vertical cost, lifted climb cap, axis caps, shortcuts) led into
the roof trap or pockets and produced hits over 1.2 m/s.

**Q. What would you do next?** Trace the seed 13 SLAM error. The return is already near the speed limit, so the
lever is the outbound: its aim swings come from replans (SHORTCUT and COMMIT_M did not fix that), and the shaft climb
is held to 1.5 m/s by the blind cone; a way to see the roof before climbing under it would lift that. Test other
maps, noise presets and LiDAR presets.

### G.7 Things the professor may test you on directly in code

- "Show me where the speed is limited": `agents/team1.py:1250-1284` and the functions in F.2.
- "Show me the loop closure check": `agents/team1_slam.py:306` (`close_loop`) and `:337` (`check_loops`).
- "Show me the frontier": `agents/team1.py:482-490`.
- "Show me the cost function": `agents/team1.py:430`.
- "Where does the drift correction enter?": `team1.py:1043-1044` (follow_graph, correct) and `:1322` (back to odom).
- "Where is the survivor declared rescued?": `team1.py:948` (our 2 m), `cavesim/sim.py update_rescue` (referee 3 m).

---

## Part H. Self-test (answer aloud, then check the part named)

Simulator

1. What three conditions make a run fail apart from timeout? (B.1)
2. What exactly does the referee's course test check? (B.1, D.4)
3. Why is the LiDAR blind above about 33°? Compute it. (B.3)
4. Which odometry error term dominates and why? (B.4)
5. What happens to a drone within 0.8 m of the roof? Within 0.6 m of the floor? (B.5)
6. When does a touchdown count as a landing? (B.5)

SLAM

7. What does SLAM output and how does the agent use it? (E.1)
8. When is a keyframe made, and what is the anchor? (E.2)
9. Name the three edge types and one acceptance condition for each. (E.3)
10. Why match against keyframes 1, 2, 4 and 8 back? (E.3)
11. Write the point-to-plane residual. (E.4)
12. How is the match covariance computed and why does that matter in a tunnel? (E.4)
13. List the five defences against wrong loop closures. (G.2)
14. When is the map redrawn? (E.6)
15. Give the four SLAM error numbers for 273e7238. (E.7)

Map and plan

16. Log-odds hit and miss steps, clamps, voxel size. (D.2)
17. What is the blind column, how tall, and when is it cancelled? (D.3)
18. Define a frontier. (D.6)
19. Write the cell cost formula. (D.5)
20. What do FLOWN_UP and LAT add to the course, and what is the argument for each? (D.4)
21. Name four terms of the frontier score. (D.6)
22. What happens when no progress is made for 8 s? For 40 s? (C.4)

Control

23. PID gains, aim distance, and the steady-state speed they give. (F.1)
24. Write the tube brake, closing brake and side cap formulas. (F.2)
25. When does the blind-climb cap apply and what is it? (F.2)
26. What does MAP_BRAKE do differently from the tube brake? (F.2)
27. When is the survivor counted as rescued by us, and why not at 3 m? (F.5)
28. Three ways the search can start. (F.6)
29. Describe the landing from 3 m out to touchdown. (F.7)

Results and method

30. Median lap std and e20, slowest lap, worst hit, in-flight contacts. (A.3)
31. Paired difference and p-value against 7d87055, cfeb459b and 944818d4. (A.3)
32. S1 to S6 with thresholds. (G.6)
33. Which gates were changed after results were known, and what is your honest answer about it? (G.6)
34. Why is 944818d4 called "accepted by exception"? (A.4)
35. Where is the lap time spent, and why is 300 s hard? (A.3, G.6)
36. Answers to the professor's four topics in one sentence each. (G.5)

---

## Part I. Things we did not measure (say so if asked)

- Agent compute time per tick, separately from the simulator.
- A fixed high or low altitude policy against ours; a forced terrain-following rule. (Sections 6.2 and 6.3 describe
  behaviour only.)
- The cause of the 4.9 m SLAM error on standard seed 13.
- Whether the raw-error-per-metre pattern in cfeb459b / 944818d4 comes from speed or from route (smooth tunnels are
  both fast and degenerate). No test separated them.
- Other maps, other noise presets, other LiDAR presets, more than one drone.
- Six cfeb459b runs have no progress file, so its drift figures use 18 runs.

---

## Part J. Story of the project (for "how did you get here?")

1. 2026-11: PID agent on a recorded route, 528 s. First map explorers 650-920 s; fallback f91c059 averaged 608 s.
2. 2026-12-01/02: aim 4 m ahead, 3 m/s cap, dust filter, brakes, shaft column, breadcrumbs, hint error rules,
   landing in the corrected frame → 7d87055, 320.6 s median, 20/20 (no SLAM).
3. 2026-12-04: acceptance gates written. Lap-time push: eight controller/planner changes alone on identical seeds,
   none beat 7d87055 safely; five gave hits 1.24-1.44 m/s (the roof trap).
4. 2026-12-04 on: SLAM required by the course. SLAM alone failed screening (shaft hit 1.32 m/s under a false roof).
   ROOF_SEEN fixed the shaft but dropped real ceilings and failed validation. ROOF_BLOCK + LAND_HOLD (d61e8873) passed.
5. 2026-12-07/09: eight landing rules on a 20-seed bench, none good enough; landing work stopped; S3 made a test.
6. 2026-12-09: cfeb459b accepted (all gates). 2026-12-10: FLOWN_UP → 944818d4, ~15 s faster, fails S1 and S2,
   accepted by exception as the fast reference.
7. 2026-12-10/11: MAP_BRAKE + SEARCH_NEAR (fa3ce59f) safe but no gain; ROOF_CONFIRM (264ebef8) faster but a 1.37 m/s
   touchdown hit; SHORTCUT failed screening (6 contacts in a roof pocket).
8. 2026-12-11: LAT screened (with the audit correction disclosed), 273e7238 validated 24/24, every gate passes.
   Installed 2026-12-12. 2026-12-14: bf7a1d79 (helper renamed), 24 identical flights.

Lessons: two seeds never prove a change; the failures were in the roof, the shaft and the landing, not in mapping;
fixing the gates first let us reject faster but unsafe versions; check the checking code.

---

## Part K. Glossary

| term | meaning |
|---|---|
| std / e20 | standard hint (exact) / hint with 20 m error (`--target-error 20`) |
| seed | simulator random seed: noise, gusts, hint offset; same seed + same code = same flight |
| frontier | free cell on the edge of unexplored space |
| log-odds | occupancy as an integer score; positive = rock |
| keyframe | a stored pose + scan cloud in the SLAM graph |
| anchor | the first keyframe (first 5 s), fixed |
| ICP, point-to-plane | iterative closest point aligning two clouds; residual measured along the reference normal |
| loop closure | an edge between a new keyframe and an old one of the same place |
| pose graph | keyframe poses (nodes) and relative-pose measurements (edges), solved by least squares |
| Gauss-Newton | iterative least squares using the Jacobian of the residuals |
| Cauchy weight | robust weight 1/(1 + (r/s)²) that limits outliers |
| χ² of an edge | eᵀ Ω e, residual weighted by the edge's information |
| degeneracy | a direction no surface constrains (straight tunnel axis) |
| deskew | undo motion during a LiDAR sweep |
| corrected frame | rot_z(yaw)·odom + t from SLAM; where the agent maps and plans |
| course / out of course | the referee's 30 m ray test, 1 s grace |
| blind cone | LiDAR sees nothing above ~33° because of the props |
| roof trap / suction | ceiling pull 0.35 g within 0.8 m |
| FLOWN_UP, LAT_R | planner course rules over and beside flown columns |
| ROOF_BLOCK, ROOF_CONFIRM | drop a goal above a roof; only a roof the map confirms |
| MAP_BRAKE | brake in a steep climb for rock already in the map |
| SEARCH_NEAR, SEARCH_FACE | extra search trigger; point the camera at the floor being searched |
| LEAN_FREE | push out from under a leaning wall only as far as the room allows |
| LAND_HOLD | pull back to the spot during the last metre of descent |
| screening / validation | 6 paired seeds with a written rule / 24 runs judged by gates.py |
| S1-S6 | our safety gates (G.6) |
| in-flight / touchdown contact | contact before / after the switch to descend mode |

---

## Part L. Demo and reproduce

```powershell
# Fly the demo seed with the browser viewer (http://localhost:8000/viewer/?ws=8765)
python -m cavesim.run --agent agents.team1 --map rescue_easy --drones 1 --lidar lite --seed 3 --wait

# Evaluate (writes runs/*.json and *_progress.jsonl)
python -m agents.eval_rescue --agent agents.team1 --seeds 0 1 2 3 4 5 6 7 8 9
python -m agents.eval_rescue --agent agents.team1 --target-error 20 --seeds 0 1 2 3 4 5 6 7 8 9

# Judge a sweep against the gates (run from team1_wip: the baseline runs default to ../runs)
cd team1_wip; python gates.py <runs dir> bf7a1d79; cd ..

# SLAM self-test, unit tests
python -m agents.team1_slam
python -m pytest tests
```

The recorded demo is `report/demo/team1_demo_seed3.mp4`: seed 3 in the viewer, replayed at 3× (1 min 44 s, lap 294.6 s,
rescue at 164.9 s, the same flight as the validation run). The HTML report plays it in section 9, and slide 4 of
the deck embeds it.

Use `C:\Users\user\miniforge3\envs\cave-drone\python.exe` (the PATH python has no numpy). One lap takes about
15 minutes of wall time; run at most two at once.

Where things are: `agents/team1.py` (agent), `agents/team1_slam.py` (SLAM), `agents/team1_flight_control.py`
(PID, tube brake), `team1_wip/ACCEPTANCE.md` (gates), `team1_wip/NOTES.md` (dated log),
`team1_wip/REPORT.md` (every change tested), `team1_wip/history/` (ledgers), `report/FINAL_REPORT.md`,
`report/final_report.html`, `report/slides/team1_final_presentation.pptx`, `report/demo/` (demo video).

# Team 1 cave rescue drone: final report

Course project, cave drone simulator, map `rescue_easy`. Report date 2026-12-14. Code and slides are due 2026-12-18, the talk is on 2026-12-21.

Submitted agent: `agents/team1.py`, version 273e7238 (SLAM). The file itself hashes to bf7a1d79: 273e7238 with its helper renamed to `agents/team1_flight_control.py`, since the course takes only helper files with the team prefix. Repeated on 2026-12-14 in a clean copy of the instructor's repository, its 24 validation runs are identical to those of 273e7238. Two earlier SLAM versions serve as references: cfeb459b, the safe reference (submitted until 2026-12-12), and 944818d4, the fast reference. Comparison baseline: 7d87055, an earlier agent without SLAM.

Contents: 1 Summary, 2 Task, 3 Agent, 4 SLAM, 5 Results, 6 The four questions, 7 How we got here, 8 Limits, 9 Reproduce, 10 Files, Appendix.

## 1 Summary

The course asks for a rescue lap under 500 s on the easy map with SLAM in the agent. Our SLAM agent flew 24 of 24 validation runs to success. Its median lap is 318.2 s with the standard hint and 318.8 s with a 20 m hint error. Its slowest run took 347.2 s; the slowest of all 92 validation runs we report here took 418.1 s (944818d4).

The submitted version is the last of a line of changes to cfeb459b. It is as fast as the fast reference 944818d4 and touches rock as rarely as the safe reference cfeb459b, and it passes every one of our safety gates. Our own target was a median under 300 s. We did not reach it.

| agent | SLAM | std hint, seeds 0-9 (median) | 20 m error, seeds 0-9 (median) | unseen std 10-13 (median) | runs succeeded | worst single hit |
|---|---|---|---|---|---|---|
| 7d87055 | no | 320.6 s | 348.8 s | not run | 20 of 20 | 1.17 m/s |
| cfeb459b (safe reference) | yes | 328.8 s | 340.9 s | 331.0 s | 24 of 24 | 0.90 m/s |
| 944818d4 (fast reference) | yes | 310.1 s | 329.7 s | 318.8 s | 24 of 24 | 1.38 m/s |
| 273e7238 (submitted) | yes | 318.2 s | 318.8 s | 317.1 s | 24 of 24 | 0.89 m/s |

A frame breaks at 2.0 m/s, and an off-centre hit can flip the drone at less: an early version flipped after a 1.54 m/s hit (section 7.1). The submitted agent's worst hit was 0.89 m/s. Over 20 paired seeds against 7d87055, the submitted agent is 25.2 s faster on average and faster on 15 of 20 seeds (one-sided Wilcoxon p 0.0005); cfeb459b is 6.8 s faster (p 0.31) and 944818d4 15.1 s faster (p 0.14). Over all 24 paired runs, 273e7238 is 18.6 s faster than cfeb459b (21 of 24 seeds, p < 0.0001). Against 944818d4 the mean difference is -9.5 s but the median is +0.9 s and it is faster on only 11 of 24 seeds (p 0.24): the same speed, without 944818d4's slow tail and with 2 in-flight contacts instead of 13.

What SLAM bought is a smaller map error at rescue in the typical case and a near-exact frame at landing. The median corrected position error at rescue was 2.3 m without SLAM and 1.2 m for the submitted agent; the worst was 9.5 m without SLAM and 4.9 m for the submitted agent (section 4).

## 2 Task and simulator

The map is a DARPA SubT cave tile world. The base sits at (0, 0, 1.5) and the cave entrance at (13.6, 0.1, 1.6). The survivor is at (150, -237, 20), about 280 m from the base by straight line and 20 m above it. The route is a long, narrow system of tunnels with a vertical shaft of about 18 m just below the survivor.

A mission succeeds when the drone gets within 3 m of the survivor with a clear line of sight, then lands within 3 m of the base. The score is the lap time. The agent sees only what the simulator gives it: IMU, a 16-ring LiDAR with 256 columns at 10 Hz, a downward range finder, GPS outside the cave, a survivor detector and a location hint. The simulator adds drifting odometry, LiDAR dropouts, rotor dust, wall turbulence, a ceiling pull and a gust draft. A hard hit of 2.0 m/s or more breaks the frame.

Two hint settings are used. The standard hint gives the survivor position exactly. The 20 m case moves the hint exactly 20 m from the survivor in a random 3D direction, which puts it inside solid rock on every seed we checked.

Every validation run used the instructor's unmodified `cavesim/`, default noise, one drone, LiDAR lite, and the evaluator `python -m agents.eval_rescue`. The agent never reads the map files or the simulator state. Analysis in this report that uses the true cave geometry (section 6) runs offline on stored trails.

## 3 The agent

The architecture diagram is an interactive page, [figures/architecture_archify.html](figures/architecture_archify.html). It shows how a LiDAR sweep becomes a velocity command. The existing state diagram of the flight modes is in [docs/diagrams/team1-state-machine.html](../docs/diagrams/team1-state-machine.html).

Data flows through six stages.

1. Entrance. The drone follows the public entrance route using GPS for position and the downward range finder for height. Inside the cave it works in its own drift-corrected frame.
2. Mapping. LiDAR returns are cleaned (rotor dust and returns hitting the airframe are dropped), moved into the corrected frame, and added to a 0.5 m log-odds occupancy grid. The space straight above the drone, where the LiDAR is blind, is treated as weakly free so a vertical shaft can be climbed.
3. Planning. The planner searches the free cells of the map with a cost that keeps 1.5 m away from rock where the passage allows it. In explore mode the goal is a frontier, scored by travel cost and distance to the survivor hint. Targets sit on the most open cell of a frontier face.
4. Following. A PID aims at a point 4 m ahead on the path. Speed is the smallest of several caps, listed below.
5. Survivor. A detection alone is not trusted. The drone approaches within 2 m before turning home, which leaves margin for the referee's 3 m rule. Inside the hint's error ball it sweeps the nearest unsurveyed floor first.
6. Return and landing. The drone returns over the map, or over its own breadcrumbs if the map has no route. It lands on the base position in the corrected frame, flying the descent itself down to a 0.3 m rangefinder reading. Then it hands the touchdown to the simulator when a lull in the floor gusts brings its sideways drift under 0.25 m/s, on reaching the floor, or after 2 s, whichever comes first. GPS only checks the landing spot.

Speed caps, in the order they matter near rock:

| cap | value | why |
|---|---|---|
| cruise | 3 m/s | airframe limit |
| side clearance | 1.2 m/s with rock 0.5 m away, rising by 3 m/s per metre to full speed at 1.1 m, never below 0.6 m/s | wall turbulence is strong within 1.2 m |
| tube brake | sqrt(2 a (d - 0.6)) - 0.3 along the velocity, a = 3 m/s^2 | stop before rock straight ahead; a is about two thirds of what the 25 degree tilt limit gives |
| closing brake | sqrt(2 a (d - 0.5)), not below 0.4 m/s, applied to the speed toward the nearest return | rock met at a slant, which the tube brake misses |
| blind climb | 1.5 m/s when climbing steeper than 25 degrees above the body's horizon | the props hide everything above about 33 degrees from the LiDAR |
| map brake | in such a climb, brake for rock the map already holds within 2 m in a 20 degree cone ahead | the LiDAR cannot see it there, but the map saw it earlier |
| roof guard | descend out of suction when the roof is within 0.8 m | ceiling pull reaches 0.35 g at zero clearance |

Source of an idea: sizing the tube brake's deceleration from the tilt limit comes from the instructor's demo agent vDEMO (`stop_speed()` in `agents/planner.py`, 3.5 m/s², three quarters of g·tan 25°). We took the idea, not the code; our brake formula is the one in the table.

What the submitted version adds to cfeb459b, each change screened alone on paired seeds before it was kept:

- Flown columns (FLOWN_UP). Cells straight above a cell the drone has flown, up to the next rock, count as part of the course in rescue planning. The referee's course test casts rays up and down, and these cells pass it, so the planner may climb a shaft it has entered instead of searching around it.
- Beside flown columns (LAT_R 5 m, LAT_LIFT 2.5 m). From 2.5 m above the top of a flown column, known free cells up to 5 m to the side also count as course, so a climb can cross over to a ledge without dropping back under an overhang it has already seen.
- Map brake (MAP_BRAKE 2 m), the row in the table above.
- Roof confirmation (ROOF_CONFIRM). A roof seen over the drone drops a goal only when the map holds rock within 1 m above the roof gap. Steep shaft walls had read as false roofs.
- Near-hint search (SEARCH_NEAR). With a hint error, 30 s within the error plus the detector's range also starts the search, the same clock exact hints already had.

## 4 SLAM

The simulator gives the agent odometry (`obs.pos`, `obs.yaw`) that drifts. In the simulator code (`update_odom` in `cavesim/sim.py`) the error comes from four terms:

- a random walk of the heading, 0.0005 rad per square root of a second;
- extra heading noise that grows with the angle turned, 0.002 rad per square root of a radian;
- position noise of 0.01 m per square root of a metre flown;
- the same position noise multiplied by up to 8 along directions no wall constrains, such as a smooth straight tunnel, plus a slow walk of 0.05 m per square root of a second along those directions.

A small heading error swings every later metre sideways, so heading dominates. Our SLAM (`agents/team1_slam.py`) is a pose-graph LiDAR SLAM built only from `obs`. It outputs one correction, a yaw and a translation, and the agent works in the corrected frame. The SLAM code is the same in all three SLAM agents.

- Keyframes. The first 5 s of scans, while odometry is still exact, form a fixed anchor. After that a keyframe is added every 2 m flown or 3 s. Each keyframe keeps the last 10 sweeps, deskewed by the drone's velocity and turn rate so that motion smear does not enter the map.
- Edges. Each keyframe gets an odometry edge, sequential scan-match edges to keyframes 1, 2, 4 and 8 back, and loop closures against older keyframes or the anchor. A loop closure needs a second one to confirm it within the next three keyframes, because caves repeat themselves.
- Matching. Point-to-plane ICP over x, y, z and yaw. Directions no wall faces carry almost no information, so odometry carries them.
- Optimisation. Sparse Gauss-Newton over every keyframe after each new one. Closures the graph cannot explain are dropped.
- The map follows the graph. When any keyframe has moved more than 1 m, the occupancy grid is rebuilt from the stored scans at their new poses.

![Position error over time](figures/f4_drift_time.png)

*Figure 1. Median position error against time. Grey is raw odometry, the coloured line is the frame the agent works in. Without SLAM (left) the corrected frame matches odometry until the return. With SLAM the error stays at or below odometry's value on the outbound leg (about 1 to 1.5 m at rescue) and then falls to a few centimetres on the way home.*

Two things stand out. First, the outbound leg is where the map is built with the least help. Scan matching ties heading to the rock, but position along a featureless tunnel still drifts until a loop closes. Second, the return is where SLAM pays off: the way back over the way out gives loop closures, and the anchor near home gives a final one. The corrected error at landing stayed under 0.1 m in every SLAM run for which we have progress logs (66 of 72).

| | 7d87055 (no SLAM) | cfeb459b | 944818d4 | 273e7238 |
|---|---|---|---|---|
| corrected error at rescue, median | 2.3 m | 1.5 m | 1.4 m | 1.2 m |
| corrected error at rescue, worst | 9.5 m | 3.1 m | 3.3 m | 4.9 m |
| corrected error at landing, worst | 1.0 m | 0.07 m | 0.07 m | 0.09 m |
| raw odometry error at landing, median | 2.3 m | 4.2 m | 2.5 m | 2.3 m |

The raw odometry error at landing is not a measure of the agent. It is the simulator's drift and depends on the route. The 9.5 m case without SLAM is standard seed 2. The exact hint, placed in the drifted frame, fell inside rock, so the agent only started its search through the 30 s rule (section 6.4). It searched for 44 s and the lap took 391.7 s, the slowest of the baseline. With SLAM the same seed took 311.3 s (cfeb459b) and 318.2 s (273e7238).

The submitted agent's worst case at rescue is larger than the references'. It is standard seed 13, where the corrected frame was 4.9 m off while raw odometry was 2.8 m off, so the correction made it worse at that moment; 3 of its 24 runs were above 3 m at rescue, against 1 of 18 for cfeb459b and 2 of 24 for 944818d4. All three runs still found the survivor and landed within 1 m of the base. We have not traced the cause.

Six of the 24 cfeb459b runs have no archived progress file, so the SLAM error figures use 18 of them for that agent.

## 5 Results

![Lap times per seed](figures/f1_laps.png)

*Figure 2. Lap time per seed, standard hint (left) and 20 m error (right).*

Per agent, over the 20 runs (standard seeds 0-9 and error 20 seeds 0-9):

| | 7d87055 | cfeb459b | 944818d4 | 273e7238 |
|---|---|---|---|---|
| lap, median of 20 | 331.2 s | 331.8 s | 316.3 s | 318.2 s |
| lap, mean of 20 | 344.1 s | 337.3 s | 329.0 s | 318.9 s |
| fastest and slowest lap | 311.1 / 398.0 s | 304.7 / 381.9 s | 299.2 / 418.1 s | 294.6 / 347.2 s |
| rescue time, median std / e20 | 184.2 / 214.6 s | 196.8 / 209.4 s | 177.2 / 197.2 s | 183.5 / 185.7 s |
| paired lap difference vs 7d87055 | | -6.8 s, p 0.31 | -15.1 s, p 0.14 | -25.2 s, p 0.0005 |
| in-flight contacts (24 runs for SLAM agents) | 9 in 8 runs | 4 in 4 runs | 13 in 8 runs | 2 in 2 runs |
| touchdown contacts | 17 in 17 runs | 18 in 15 runs | 14 | 15 in 15 runs |
| worst single hit | 1.17 m/s | 0.90 m/s | 1.38 m/s | 0.89 m/s |
| landing from base, median std / e20 | 0.49 / 0.72 m | 0.74 / 0.49 m | 0.42 / 0.44 m | 0.40 / 0.56 m |
| landing from base, worst | 1.21 m | 1.60 m | 1.78 m | 1.71 m |
| battery left, minimum | 0.60 | 0.61 | 0.58 | 0.65 |

Landing distances are measured from the stored true trail. The course limit is 3 m. A contact is any rock impact of at least 0.3 m/s that is not a clean landing. Per-seed laps are in the appendix.

Where the time goes. Over the 20 runs the outbound leg takes 186 to 206 s on average per agent and the return with landing 133 to 138 s. The return is almost the same on every seed: 360 m flown at a mean 2.7 m/s against the 3 m/s limit. The outbound leg flies 430 to 470 m at 2.3 to 2.4 m/s, because it explores, replans, and climbs the shaft under the blind-climb cap. The submitted agent's gain is all on the outbound leg, 18 s less than cfeb459b, and all of it at the shaft. Both reach the shaft at 132 s on average; 273e7238 then climbs it in 21 s against 27.5 s and needs 33 s from the top to the survivor against 44 s, because the flown-column rules let it climb and cross to the ledge without searching under the overhang.

![Outbound and return](figures/f2_phases.png)

*Figure 3. Mean time split of the 20 runs per agent.*

Our own acceptance gates (file `team1_wip/ACCEPTANCE.md`, fixed before the SLAM tests began) were: every seed succeeds, no hit of 1.34 m/s or more (S1), at most 9 in-flight contacts in 8 runs (S2), touchdown contacts not significantly above the baseline's (S3), landing within 3 m (S4), median landing within 0.25 m of the baseline's (S5), battery at least 0.55 (S6). 273e7238 and cfeb459b pass all of them; for 273e7238, S3 gives p 0.88 against a fail threshold of 0.05. 944818d4 fails S1 (one hit at 1.38 m/s on error-20 seed 8, in a low pocket next to the shaft floor) and S2 (13 in-flight contacts in 8 runs). We accepted it as the fastest reference by exception and kept the misses on record.

Unseen seeds 10 to 13 (standard hint) were flown only for the validation, never for tuning. 273e7238: 317.1 s median, all four succeeded, worst hit 0.73 m/s. cfeb459b: 331.0 s, worst hit 0.90 m/s. 944818d4: 318.8 s, worst hit 1.03 m/s.

![Route of the submitted agent](figures/f3_route.png)

*Figure 4. Left: outbound (blue) and return (orange) of ten standard runs of 273e7238. Right: height and flyable space along one run. The shaft climb from about 5 m to 22 m takes place between 330 and 350 m of flight. The survivor is reached at 165 s.*

## 6 The four questions

The professor named these topics. For each we give what the agent does, why, and what our data shows. Data come from the 92 validation runs; floor and ceiling heights use the true flyable map offline, which the agent never sees.

### 6.1 Speed against mapping error

The idea is that flying fast gives a larger mapping error and flying slowly is accurate but too slow, so the speed has to follow how many obstacles are near.

What the agent does. It flies at the 3 m/s cap wherever the passage allows and slows only for rock. The clearance cap, the closing brake, the blind-climb cap and the map brake in section 3 all act on rock distance and on what the LiDAR can see. No cap reads the mapping error.

Why. In the simulator's odometry model (section 4), the position noise accumulates per metre flown, not per second, so the distance error does not depend on speed. The only terms that grow with time are the heading random walk and the walk along degenerate directions. Over a 300 s lap one standard deviation of the heading random walk is about 0.009 rad, which is 1.3 m of sideways error 150 m from the start. Flying slower adds time, so it adds that drift. The effect that does grow with speed is LiDAR smear: one sweep takes 0.1 s, so at 3 m/s the drone moves 0.3 m during a sweep. The SLAM front end removes that by deskewing each scan with the drone's velocity.

What the data shows.

![Speed against error](figures/f5_speed_error.png)

*Figure 5. For every 10 s window with at least 5 m of flight, grouped by mean speed. Left: median raw odometry error added per metre. Right: median error of the frame the agent works in.*

- Raw odometry error added per metre is higher in fast windows for cfeb459b and 944818d4: at most about 2 mm per metre below 2 m/s and 3.6 to 7.6 mm per metre above 2.5 m/s. For the submitted agent the pattern is gone: 2.2 mm per metre at 2.9 m/s and above, 4.3 at 2 to 2.5 m/s. The windows are not independent and the linear correlation is weak (0.13 for cfeb459b, 0.07 for 944818d4, -0.01 for 273e7238, -0.04 for 7d87055). The likely cause is the route, not the speed: the drone is fastest in long smooth tunnels, which are the degenerate case for scan matching. We did not run a test that separates the two.
- The error that remains after correction goes the other way: it is lowest in the fastest windows (0.3 m at 2.9 m/s and above for 273e7238, against 0.5 to 0.6 m below 2.5 m/s; 0.5 m against 1.0 to 1.3 m for cfeb459b). Many of those fast windows are on the return, when loop closures have already pulled the frame back.
- Across whole runs, mean speed and final corrected error have no relation (correlation 0.05 for 273e7238, -0.04 for cfeb459b, 0.10 for 944818d4).

Answer. In this simulator we saw no price in mapping accuracy for flying fast, and a price in time for flying slowly: at 2 m/s the 360 m return would take 180 s instead of about 130 s. The price of speed is control safety. The hits above 1 m/s came while climbing into the blind cone or while searching a low pocket, which is where the caps hold the speed down; the submitted agent had none. That matches the professor's remark to go fast where there are few obstacles.

### 6.2 Altitude from the entrance on

The question is whether to fly high or low, given that the terrain is known and has features.

What the agent does. It has no altitude policy. The planner picks free cells with 1.5 m of clearance from rock, and frontier targets sit on the most open cell of a face, so the drone ends up between floor and ceiling. A term in the first versions that kept the drone on its current level was removed because it held the drone on a floor while the way up to the survivor was already open.

![Height above floor](figures/f6_height.png)

*Figure 6. Share of flight time by height above the flyable floor (left) and room below the flyable ceiling (right), 273e7238, all runs.*

The data. The median height above the floor is 3.6 m on the way out and 3.7 m on the way back (10th to 90th percentile 1.4 to 6.0 m). The median room below the ceiling is 3.9 m and 3.8 m. The drone flies near the middle of the passage. The earlier versions flew the same way (cfeb459b: 3.5 m and 3.6 m above the floor).

Why this is a reasonable place to fly. Both ends of the range are costly in this simulator. Near the ceiling, suction pulls the drone up with up to 0.35 g inside 0.8 m, and the LiDAR cannot see above 33 degrees, so a roof can appear too late. Near the floor, rotor dust adds false returns below 1 m and ground effect lifts the drone within 0.6 m. About 3.5 m above a floor that the LiDAR sees well, with a ceiling still 4 m away, keeps clear of both. The one place where the drone has to be high is the shaft: the survivor is at z 20 and the route there climbs about 18 m.

Not tested. We did not compare a fixed high or low flight policy against this one, so we cannot say that the middle is better than either end. The statement is only that the agent flies there and what the simulator makes costly at each end.

### 6.3 Going down a slope

The question is whether the drone should follow the terrain down or hold its altitude.

What the agent does. The path planner has no term for either. A path goes where the cost is lowest, and the descent follows the path.

The data. We took 5 s windows where the floor under the drone drops by at least 1.5 m and the drone moves at least 3 m sideways, and compared how much the drone dropped.

![Terrain following](figures/f7_slope.png)

*Figure 7. Each dot is one 5 s window of 273e7238. A dot on the dashed line means the drone dropped as much as the floor.*

- On the way out the drone follows about 38 percent of the floor drop (median over 129 windows). It mostly holds its height while exploring and crosses ledges and pits at its own level.
- On the way back it follows about 54 percent (227 windows). A row of dots at 7.5 m is the shaft: the drone descends at the 1.5 m/s vertical limit for 5 s.
- On the return the drone comes down with the terrain, as fast as the vertical limit allows. On the outbound leg it follows only where the frontier goal pulls it down. cfeb459b showed the same split (27 and 67 percent).

Not tested. We have no run with a forced terrain-following or altitude-holding rule, so this is a description of behaviour, not an ablation.

### 6.4 The survivor hint and the 20 m error

The agent is given the survivor's position, either exactly or moved 20 m in a random 3D direction. With an exact hint the drone flies to the frontier nearest the hint. With a 20 m error the hint lies inside rock, 6 to 20 m from any flyable space on seeds 0 to 9, so the agent searches.

The rules in the agent:

- The search starts when the drone is within the stated error of the hint. A second trigger starts it after 30 s within 5 m plus 2 percent of the distance flown from the hint, which covers odometry drift that moves an exact hint into rock. With a hint error, 30 s within the error plus the detector's range also starts it (SEARCH_NEAR).
- During a search the drone sweeps the nearest unsurveyed floor first, because the survivor is as likely at the edge of the error ball as at its middle. Floor beyond the ball costs 2 points per metre.
- The detector range is 6 m. The agent approaches within 2 m before it turns home.

The effect. For the submitted agent a 20 m error costs 0.6 s of median lap (318.2 s against 318.8 s) and 11.2 s of mean lap (313.2 s against 324.4 s); the median rescue is 2.2 s later (183.5 s against 185.7 s). For cfeb459b the median lap was 12 s longer and the rescue 12.6 s later. Without SLAM the gap was 28 s. All 10 error-20 runs of every agent succeeded.

## 7 How we got here

The history ledger in `team1_wip/history/` lists every version of `team1.py`: 67 entries, 44 of them with a stored code copy. Four were accepted: 7d87055 as the first validated agent, cfeb459b, 944818d4 by exception, and 273e7238, which replaced cfeb459b as the submitted agent. The last entry, bf7a1d79, is 273e7238 with the helper renamed and flies the same. The others were rejected, superseded, or never run. The run ledger holds 405 evaluator runs, 345 successful. A run is never removed because it failed.

The main steps:

- First agents (2026-11): a PID agent that flew a recorded route finished in 528 s. The first map-based explorers took 650 to 920 s, and the fallback version f91c059 averaged 608 s.
- Speed (2026-12-01 to 02): aim point 4 m ahead, cap 3 m/s, dust filter, brakes that look at the right place, shaft column, breadcrumb return, hint error rules, landing in the corrected frame. This brought the median lap to 320.6 s with 20 of 20 successes (7d87055). Two frozen versions failed on the way: one flipped in the blind cone on seed 1, one never searched on seed 2 because drift hid the hint.
- Lap-time push (2026-12-04): eight controller and planner changes, each alone on identical seeds. None beat 7d87055 safely. Five produced hits of 1.24 to 1.44 m/s, because a faster route led into a tall chamber where the roof cannot be seen and ceiling suction pinned the drone.
- SLAM (2026-12-04 on): the course requires SLAM, so 7d87055 became a comparison baseline. SLAM alone failed screening on a shaft hit under a false roof, where steep shaft walls read as a ceiling. Several roof rules were tried. The ones that dropped real ceilings too failed validation. ROOF_BLOCK with a landing hold passed screening and later passed all hard gates.
- Landing (2026-12-07 to 09): eight landing rules were tested on a 20-seed bench. None met the rule of at most 7 touchdown hits against 11. The touchdown rate is set by the simulator's floor gusts and landing mode, so the work stopped.
- Acceptance (2026-12-09 to 10): cfeb459b passed all gates once S3 became a significance test. FLOWN_UP gave 944818d4 a median lap about 15 s shorter than cfeb459b, at the cost of S1 and S2.
- Safety on top of speed (2026-12-10 to 11): MAP_BRAKE and SEARCH_NEAR (version fa3ce59f) passed all six gates but gave no lap gain. A roof-confirmation rule (264ebef8) was faster but was stopped at 21 of 24 runs after a touchdown hit of 1.37 m/s. Neither was adopted on its own.
- Last round (2026-12-11 to 12): a string-pulling shortcut for explore routes failed screening (6 in-flight contacts in a roof pocket). The lateral course rule LAT on top of 264ebef8 passed screening and its 24-run validation (273e7238): every gate passes, the 1.37 m/s hit of its parent is gone (0.47 m/s on that seed), and it has the lap time of 944818d4. It became the submitted agent on 2026-12-12.

Lessons we would give another team:

- A change that helps on two seeds usually does nothing on twenty, because every route-changing variant flies a different outbound leg. We screened on six paired seeds and validated on twenty plus unseen seeds.
- The failures were in the roof, the shaft and the landing, not in mapping. Most contacts above 1.2 m/s happened while climbing into the LiDAR's blind cone.
- Writing down the acceptance gates before running anything let us reject versions that were faster on average.
- Check the checking code. The audit we wrote for the LAT screen first used a test that could not fail, then one that flagged rock behind a tunnel ceiling as a violation. We corrected it after the first result, said so in the notes, and let the 24-run validation decide.

### 7.1 Failure cases and their records

Each failure below was found in a stored run, and the same code and seed fly the same lap again (`--seed N`). The probe logs in `runs/diagnostics/` record, every 0.1 s, the true speed, each speed limiter's output and the aim point (`runs/diagnostics/README.md` explains the columns). Result files keep the trail for the viewer's replay (`docs/team1.md`, "Verification status"), and the 92 validation runs replay in this report's HTML page (section 5). The first seven cases are analysed in detail in `docs/team1.md`, "Second pass" and "Third pass".

| case (version, seed) | what the record shows | fix | record |
|---|---|---|---|
| flip in the blind cone (first frozen version, std 1) | crash at 156.2 s: after the goal switched at the shaft top, the path climbed at 34° and 2.9 m/s into the cone the LiDAR cannot see; rock showed 1.26 m away, the hit was 1.54 m/s and the drone flipped | steep climbs held to 1.5 m/s (the blind-climb cap) | `runs/diagnostics/seed1_blind_climb_flip.log` |
| drift hid the hint (second frozen version, std 2) | no rescue by 310 s, when the run was stopped: 9.3 m of odometry drift at the shaft top put the exact hint inside rock, and the drone circled the shaft top from 196 s | a second search trigger, 30 s within 5 m plus 2 percent of the distance flown | `runs/diagnostics/seed2_drifted_hint_no_rescue_progress.jsonl` |
| hint inside rock (intermediate version, error-20 seed 0) | no rescue, landed at 721 s: the hint lay 17 m above the survivor and the drone hovered 10 m above it, outside the detector's 6 m range, until it gave up at 590 s | search within the stated error, nearest unsurveyed floor first: rescue at 242.7 s | `runs/diagnostics/seed0_err20_before_search_fix.log` and `seed0_err20_after_search_fix.log` |
| ceiling suction (std 0) | at 87-88 s the roof estimate flickered to none, a climb started, and suction pulled the drone into the roof at 1.75 m/s against a zero climb command | the climb cap also takes the first rock the map holds straight overhead, within 4 m | `runs/diagnostics/seed0_ceiling_suction_hit.log` |
| leaning shaft wall (std 3) | at 149-150 s the climb cap stayed at 1.5 m/s while the nearest return fell from 1.17 to 0.51 m; wall turbulence took the drone to 2.15 m/s against a 0.9 m/s command, and it hit at 1.75 m/s | the climb brakes to stop 0.8 m short of any return more than 12° above level, and the held-back climb is flown sideways | `runs/diagnostics/seed3_leaning_shaft_wall.log` |
| out of course in the shaft (std 6) | the drone climbed the blind column past the survivor's level to the roof, was drawn into a crack by ceiling suction and left the course at 269 s | the column stops 1.5 m below any roof the steepest beams report and 1 m above the survivor's level | `runs/diagnostics/seed6_shaft_out_of_course.log` |
| trail home into the cave (std 6) | at 404 s, 8 m from base, the breadcrumb fallback turned the drone 50 m back into the cave: lap 468.9 s | join the trail at a crumb within 6 m, in clear sight, with the shortest way home | `runs/diagnostics/seed6_trail_back_into_cave.log` |
| unseen roof in a tall chamber (lap-time variants, 2026-12-04) | at 30-50 s, 8-11 m above the floor, the frontier goal sat under a roof the LiDAR cannot see; the drone climbed at 1-1.5 m/s, saw the roof at about 0.4 m and ceiling suction pinned it: hits of 1.24-1.44 m/s | none: escaping after capture did not work, so the variants were rejected | `team1_wip/REPORT.md`, "Hidden failure mode found" |
| false roof in the shaft (SLAM only, std 2) | a 1.32 m/s hit in the shaft: side walls 1-2 m away and tilted 40-50° read as a roof 0.3-1 m up | ROOF_BLOCK with a landing hold (d61e8873), later ROOF_CONFIRM | row `tsS_s2.npz` of `team1_wip/history/telemetry_runs.csv`; `team1_wip/NOTES.md`, 2026-12-04 22:15 |
| low pocket in the search (944818d4, error-20 seed 8) | six in-flight contacts between 160 and 190 s near the shaft floor, while the search reached for a goal in a low pocket; worst 1.38 m/s, lap 418.1 s | none in 944818d4, which fails gates S1 and S2; the submitted agent flew this seed in 307.4 s without a contact | `team1_wip/history/runs/team1_rescue_easy_err20_seed8_20261210_073931.json` |
| hard touchdown (264ebef8, error-20 seed 6) | a 1.37 m/s touchdown in descend mode; its parent fa3ce59f, with the same landing code, touched down at 0.73 m/s on this seed | none: the touchdown speed follows the floor gusts (the landing bench above); the submitted agent touched down at 0.47 m/s on this seed | `team1_wip/history/runs/team1_rescue_easy_err20_seed6_20261211_063745.json` |

## 8 Limits

- The team target of a median under 300 s is not met. The submitted agent's medians are 318.2 s and 318.8 s.
- The submitted agent is significantly faster than the no-SLAM baseline and than cfeb459b, but not than 944818d4. Its gain over 944818d4 is fewer contacts and no slow tail, not a shorter median.
- The fast reference touches rock harder (1.38 m/s at worst) and fails two of our own gates.
- The submitted agent's worst corrected error at rescue (4.9 m, standard seed 13) is larger than the references'. The cause is not traced.
- Touchdown contacts happen in most runs (15 in 15 of the 20 runs for 273e7238). They are low speed, and the simulator's floor gusts set their rate, but they are a real weakness.
- The LAT screen passed under an audit rule we corrected after its first result. The validation judged the version on the unchanged gates, but the screen alone would not have been a clean pass.
- Six of the 24 cfeb459b runs have no archived progress file, so the drift numbers use 18 runs for that agent.
- Everything was flown on one map with two hint settings and seeds 0 to 13. We did not test other maps, other noise presets, or other LiDAR types.
- The altitude and slope sections describe behaviour. They are not ablations.
- The analysis of height and floor uses the true flyable map offline. The agent does not use it.

## 9 Reproduce

Environment: the course's `cave-drone` conda environment. One simulation needs about 1 GB of RAM, and one lap takes about 15 minutes of wall time, so run at most two at once.

Fly the demo seed with the viewer:

```
python -m cavesim.run --agent agents.team1 --map rescue_easy --drones 1 --lidar lite --seed 3 --wait
```

`report/demo/team1_demo_seed3.mp4` is this flight, recorded from the viewer: lap 294.6 s, the same flight as the validation run (`docs/team1.md`, "Recording the demo video").

Evaluate on the instructor's simulator (a fresh worktree with the unmodified `cavesim/`):

```
git worktree add --detach ../stock-sim HEAD
cd ../stock-sim
git checkout origin/main -- cavesim
python -m agents.eval_rescue --agent agents.team1 --seeds 0 1 2 3 4 5 6 7 8 9
python -m agents.eval_rescue --agent agents.team1 --target-error 20 --seeds 0 1 2 3 4 5 6 7 8 9
```

Rebuild this report's data and figures:

```
python report/build_data.py
python report/analyze.py
python report/analyze_drift.py
python report/make_figures.py
```

These scripts need numpy, matplotlib and scipy, which the course environment does not carry. We ran them from a separate virtual environment.

The reference agents are kept as files: cfeb459b in `team1_wip/val_lfsf_cfeb459b/team1.py` and 944818d4 in `team1_wip/val_fu_944818d4/team1.py`. To fly one, copy it over `agents/team1.py` and copy `agents/team1_flight_control.py` to `agents/flight_control.py`: the references import the helper under its old name.

## 10 Files

| path | content |
|---|---|
| `agents/team1.py` | the agent (273e7238; the file hashes to bf7a1d79, see the top) |
| `agents/team1_slam.py` | pose-graph SLAM; `python -m agents.team1_slam` runs a self-test |
| `agents/team1_flight_control.py` | position PID and LiDAR braking used by the agent |
| `docs/team1.md` | long technical write-up with every pass of the tuning |
| `docs/diagrams/` | architecture and flight-mode diagrams |
| `team1_wip/ACCEPTANCE.md` | the gates, fixed before testing, and their amendments |
| `team1_wip/REPORT.md` | table of every change tested and its verdict |
| `team1_wip/NOTES.md` | dated log of all work |
| `team1_wip/history/` | run ledger and version ledger, every run kept |
| `report/` | this report: Markdown, HTML with demonstrations, Word file, figures, scripts, data |
| `report/demo/` | demo video `team1_demo_seed3.mp4` (seed 3 in the viewer, 3× replay), its run record and the scripts that made it |

## Appendix A: per-seed laps (seconds)

Standard hint:

| seed | 7d87055 | cfeb459b | 944818d4 | 273e7238 |
|---|---|---|---|---|
| 0 | 315.9 | 329.9 | 329.8 | 319.5 |
| 1 | 320.8 | 304.7 | 299.2 | 299.9 |
| 2 | 391.7 | 311.3 | 308.5 | 318.2 |
| 3 | 311.1 | 353.1 | 356.7 | 294.6 |
| 4 | 312.0 | 331.7 | 302.6 | 324.3 |
| 5 | 321.9 | 327.7 | 331.1 | 318.4 |
| 6 | 346.5 | 327.3 | 303.9 | 318.2 |
| 7 | 320.5 | 324.6 | 306.0 | 324.3 |
| 8 | 325.6 | 338.2 | 311.7 | 308.4 |
| 9 | 320.4 | 349.7 | 323.8 | 306.7 |
| median | 320.6 | 328.8 | 310.1 | 318.2 |

20 m hint error:

| seed | 7d87055 | cfeb459b | 944818d4 | 273e7238 |
|---|---|---|---|---|
| 0 | 349.4 | 320.9 | 364.4 | 316.0 |
| 1 | 329.6 | 362.6 | 340.4 | 345.1 |
| 2 | 325.3 | 314.8 | 340.9 | 313.8 |
| 3 | 398.0 | 337.6 | 304.7 | 305.9 |
| 4 | 393.4 | 344.1 | 313.6 | 321.5 |
| 5 | 345.2 | 381.9 | 395.6 | 347.2 |
| 6 | 348.2 | 380.0 | 303.4 | 331.5 |
| 7 | 385.1 | 322.2 | 319.0 | 342.5 |
| 8 | 332.9 | 331.9 | 418.1 | 307.4 |
| 9 | 388.2 | 351.3 | 306.8 | 313.6 |
| median | 348.8 | 340.9 | 329.7 | 318.8 |

Unseen standard seeds 10 to 13 were flown for 273e7238 (315.0, 308.6, 319.1, 329.6 s; median 317.1 s), cfeb459b (median 331.0 s) and 944818d4 (median 318.8 s).

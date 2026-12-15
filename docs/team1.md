# Team 1 rescue agent

The autonomous implementation is `agents/team1.py`, adapted from the owner's earlier
`viewer-upgrade` branch (commit `51104a8`).
It does not load a recorded route, map geometry, artifact truth, or the reference planner.
The recorded-route PID exercise remains separate in `agents/team1_pid.py`.

## Run

From the project directory, with the course's `cave-drone` conda environment active
(Windows, macOS or Linux):

```bash
python -m cavesim.run --agent agents.team1 --map rescue_easy --drones 1 --lidar lite --wait
```

Evaluate reproducibly without the browser:

```bash
python -m agents.eval_rescue --seeds 0 1 2 3 4 5 6 7 8 9
```

Each simulation needs about 1 GB of RAM and peaked at 2.2 GB, so on an 8 GB machine run at most
two evaluations in parallel (for example one per terminal with different `--seeds`). One lap takes
about 25 minutes of wall time with two running.

The evaluator uses the standard 1,200-second rescue rules, default sensor noise,
odometry and aerodynamic disturbances. It saves timestamped scores, trails and
10-second progress snapshots in `runs/`. Each result includes hashes of the agent
and shared flight controller. A failed mission produces a nonzero exit status;
an interrupted evaluation is marked `finished: false`.

The 20 m location-error challenge is:

```bash
python -m agents.eval_rescue --seeds 0 1 2 3 4 5 6 7 8 9 --target-error 20
```

### Recording the demo video

The submitted video is `report/demo/team1_demo_seed3.mp4` (1920×1080, 30 fps, 1 min 44 s). It shows seed 3
of the installed agent, flown by `cavesim.run` on the stock simulator and played back at 3× on the viewer's
replay bar. The flight matches the validation run exactly: lap 294.6 s against the 318.2 s median of standard
seeds 0-9, rescue at 164.9 s, no in-flight contact, one 0.56 m/s touchdown, and landing 0.18 m from base.
The scripts beside the video made it without a screen recorder (Windows with Edge, no ffmpeg needed). Run
them in a copy with the stock `cavesim/` and `viewer/` (`git checkout origin/main -- cavesim viewer`, as in
report section 9); this branch changes both:

```bash
python -m cavesim.run --agent agents.team1 --map rescue_easy --drones 1 --lidar lite --seed 3 --speed 0 --no-browser --record report/demo/demo_seed3.json
python report/demo/capture.py <frames dir> report/demo/demo_seed3.json    # once the mission is over, while that server stays up
python report/demo/encode.py <frames dir> report/demo/team1_demo_seed3.mp4
```

Slide 4 of the deck embeds the same file (`report/slides/build_slides.js`). Its poster frame, shown until Play, is
the video at 62 s (`python report/slides/make_poster.py`, writes `report/slides/demo_poster.png`).

`capture.py` opens the finished run in a headless Edge viewer and saves one frame per replay state (0.1 s of
sim time). `encode.py` turns the frames into H.264 with the browser's WebCodecs. `demo_seed3.json` is the
recorded run (score and trails); its score and both trails equal those of validation run
`team1_wip/history/runs/team1_rescue_easy_seed3_20261213_224313.json`.

To record a run by hand instead, use a machine with no other simulation running (each one takes a CPU core
and about 1 GB):

1. Start a screen recorder for the browser window (Windows: `Win+Alt+R` with the Xbox Game Bar, or OBS).
2. Run the seed shown in the demo (any seed works):

   ```bash
   python -m cavesim.run --agent agents.team1 --map rescue_easy --drones 1 --lidar lite --seed 3 --wait --record runs/demo_seed3.json
   ```

   The viewer opens at `http://localhost:8000/viewer/?ws=8765`; the mission starts when it connects
   (`--wait`). It runs at real time (about 295 s) if the machine keeps up; otherwise the viewer's
   clock is still simulated time.
3. Show, in order: the entrance by GPS, the LiDAR map growing in the cave, the shaft climb, the survivor
   detection (rescue time in the panel), the return, and the landing with the final score
   (`success: true`, lap time, landing within 3 m). The terminal prints the same score at the end
   (`mission over:`), and `--record` saves it with the trail.
4. Optionally repeat with `--target-error 20` to show the search in the hint's error ball.

A saved run can also be replayed without flying: start `python -m http.server 8000 --bind 127.0.0.1`
and open `http://127.0.0.1:8000/viewer/?record=/runs/<result>.json` (trail only, no LiDAR; see the
end of this file).

## Approach

1. Follow the public entrance route using outdoor GPS and downward range for height.
2. Integrate LiDAR and downward-range measurements into a 0.5 m log-odds occupancy grid.
3. Plan through observed free cells with `MCP_Geometric`, preferring clearance from rock.
   Choose unexplored tunnel frontiers using travel cost and distance to the supplied
   survivor location. Distinguish scan gaps from an unexplored face, and remember
   regions where the drone has stopped progressing. Exclusions use 3D distance so
   a failed search does not hide a passage on another level.
4. Follow the planned path with velocity commands, local steering, LiDAR braking and
   ceiling/floor limits. Outside measured LiDAR coverage only one region is assumed free: the
   blind column straight overhead in a shaft (weakly, until a beam sees it), and climbs steeper
   than the LiDAR can see ahead are held to 1.5 m/s.
5. Use the survivor detector to refine the goal. A sighting alone is insufficient:
   approach within 2 m before returning, leaving margin for the referee's 3 m rule.
   Within the stated hint error of the hint, sweep the nearest ground outside the camera's
   recorded coverage.
6. Return using the map or the drone's own breadcrumbs. Match scans to earlier
   keyframes on return and to the takeoff scans near home, and land on base in that corrected
   frame (reacquired GPS only checks it), handing the touchdown to the autopilot in a lull of the
   floor gusts.

## SLAM: how the agent keeps its map and position consistent

The drone only gets odometry (`obs.pos`, `obs.yaw`), which drifts: the simulator adds a heading random
walk plus a heading error proportional to how much the drone has turned, and a smaller
position error per metre flown (`update_odom` in `cavesim/sim.py`). Heading error dominates,
because a small yaw error swings every later metre sideways. The agent never sees the true
position; the evaluator logs it only for scoring.

[`agents/team1_slam.py`](../agents/team1_slam.py) is a pose-graph LiDAR SLAM built from `obs`
alone. Its output is one correction `corr = (yaw, t)`: the agent's belief of the world is
`rot_z(yaw) @ odom + t`. `correct()` moves every observation into that frame, so the map,
breadcrumbs and plans all live in it; velocity commands are turned back into the odometry frame
the autopilot flies in.

**Keyframes.** `Slam.update()` runs every tick. The scans of the first 5 s, while odometry is
still exact, form the first keyframe (the *anchor*), which the optimiser holds fixed. After that a
keyframe is added every 2 m flown or every 3 s, whichever comes first, so hovering and spinning
still get matched. A keyframe keeps the last 10 sweeps in its own frame: every 4th return between
0.5 m and 30 m, deskewed (each beam moved back along the velocity and turn rate to where it was
fired, plus `LIDAR_DT` = 5 ms), averaged into 0.2 m voxels with surface normals, and a 0.35 m copy
for the matching side. Flat patches weigh 1, corners and loose rubble 0.2.

**Edges.** Each new keyframe *j* gets:

| Edge | Against | Kept when |
| --- | --- | --- |
| Odometry | keyframe *j*−1 | always; its variance grows per metre flown, per second and per radian turned |
| Sequential scan match | keyframes *j*−1, *j*−2, *j*−4, *j*−8 | fitness ≥ 0.35, RMSE < 0.1 m, and within 0.5 m and 0.05 rad of odometry (a bigger disagreement means the match slid along a featureless wall) |
| Loop closure | the two nearest keyframes older than 30 s within 8 m (and 3 m in height), or the anchor within 25 m | fitness ≥ 0.5, RMSE < 0.1 m, a correction under 0.2 rad and under 2 m + 5% of the distance flown between the two, and a second closure within the next 3 keyframes that agrees to 0.5 m and 0.03 rad |

`match()` is point-to-plane ICP over x, y, z and yaw, with Cauchy weights and a matching gate
shrinking from 1.0 m to 0.3 m. Loop closures first run point-to-point steps with gates from 6 m
down to 1.5 m, so several metres of drift still converge. The match's covariance comes from the
planes it used: a direction no wall faces (a smooth straight tunnel) gets almost no information,
so odometry carries it. Caves repeat themselves, so a single loop closure only waits as
*pending*; both edges go into the graph when the next one confirms it.

**Optimisation.** `Graph.optimize()` runs sparse Gauss-Newton (up to 10 iterations) over x, y, z
and yaw of every keyframe after each new one; roll and pitch come from the attitude estimate,
which does not drift. Loop-closure edges are robust-weighted, and any the optimised graph cannot
explain (χ² > 30) is dropped and the graph optimised again. `corr()` compares the newest
keyframe's optimised pose with its odometry pose.

**The map follows the graph.** On each new keyframe `follow_graph()` in `team1.py` takes the new
correction. Every scan is stored with its keyframe and its pose relative to it. When the graph
has moved any keyframe by more than `REDRAW_M` = 1 m (yaw counted at 10 m per radian), in
explore or return mode and at most once per 10 s, `redraw()` rebuilds the occupancy grid from the
stored scans where their keyframes are now: the last 20 s in full, older scans thinned to about
400. Breadcrumbs are also kept relative to keyframes and move with them. If our own position
jumps by more than 0.5 m, the agent plans again at once.

What this fixes: sequential matching ties heading to the rock, so heading no longer walks with
odometry's turning noise, on the way out as well as back. What it leaves (position along
featureless tunnels, slow yaw walk between matches) is pulled back when a loop closes: the way
back over the way out, and the anchor near home. Outdoors, reacquired GPS is filtered (5% per
tick) into an offset from the corrected frame; landing stays in the frame unless that offset
exceeds 3 m, which means scan matching failed. `python -m agents.team1_slam` runs a self-test of
scan matching and graph optimisation on synthetic data.
`python -m agents.team1_drift_plot` draws raw-odometry error against corrected-frame error
from the evaluator's progress logs into [`docs/team1_drift.svg`](team1_drift.svg).

## Faster laps (2026-12-01)

Two changes cut the mean lap time by about 20%:

1. **Cruise speed.** The path follower aimed its PID at a point at most 2 m ahead. With
   `kp = 1.2`, `kd = 0.25` the commanded speed settles near `kp·e / (1 + kd) ≈ 0.96 × look-ahead`,
   so the drone cruised at about 1.5–2 m/s even in wide passages. The aim point is now 3 m
   ahead (`RESCUE_LOOK`) and the rescue-map cap 2.5 m/s (`V_RESCUE`). Near rock nothing
   changes: the clearance cap `0.6 + 1.5 × (rock distance − 0.5)` m/s and the LiDAR brake
   still limit the speed.
2. **Outbound detours.** Frontier scoring added 1 point per metre of height difference
   from the drone. That held the drone on whatever level it had dropped to; on seed 0 it
   spent about 60 s inspecting a LiDAR shadow on a chamber floor while the passage up to
   the survivor was already open. The height term is gone, and frontier clusters smaller
   than 30 cells (mostly floor shadows, not tunnel mouths) get a 10-point penalty.

Side effect: with no height penalty the drone switches levels more often in the vertical shaft
below the survivor, and scrapes its walls more. On the six seeds both versions finished, contacts
before landing rose from 4 to 11 (24 over all ten new runs). They are all slow (worst 1.17 m/s, while
a crash needs 2.0 m/s) and happen at commanded speeds under 1 m/s, where the speed change does not apply.

## Second pass: speed limits, the shaft, the trail home and the 20 m hint (2026-12-01)

Diagnosis used a per-tick probe (`runs/diagnostics/probe.py`, below) that wraps the agent's
speed limiters and logs, every 0.1 s, the true speed, each limiter's output, the aim point and
what stopped it. Truth is read only by the probe, for analysis; the agent still sees only `info`
and `obs`.

1. **Phantom rock.** The speed caps were reacting to returns that are not rock. Below 1 m of floor,
   rotor dust answers single beams short of the rock (documented in `cavesim/api.py`), and at speed
   the skewed sweep returns points 0.3 m from the sensor: its early beams leave from where the drone
   was 0.1 s before and meet the airframe. On seed 6, half the ticks above 2 m/s had a return at
   0.3 m with 0.8 m of air around the drone, which pinned the clearance cap near 1.2 m/s.
   `dedust()` drops returns within 0.45 m and short returns (< 2.2 m) whose two azimuth neighbours
   disagree in range; rock gives neighbours about the same range, a dust grain is alone.
   *Failure found:* a first version dropped every return within 0.45 m. That also hid rock the drone
   was touching from the side cap and the wall push (`avoid()`), and seed 4 scraped up a shaft wall at
   zero clearance for 6 s, faster than commanded (1.56 m/s hit). The sweep model (`cavesim/sensors.py`)
   says why the airframe shows up: a column fired 0.1 s earlier starts from where the drone was, so
   only beams fired along the motion, above ~1 m/s, can meet the frame. Near returns are now dropped
   only within 60° of the velocity and above 1 m/s.
2. **Brakes that look in the right place.** The clearance cap now ignores the floor below
   (`side_cap`: the height guards keep the drone off it) and allows 1.2 m/s at 0.5 m from rock
   instead of 0.6. *Failure found:* held at 1.2 m/s all the way to the wall, wall turbulence
   (1.5 m/s² within 1.2 m, 0.5 s gusts) pushed a seed 0 shaft climb 0.5 m/s past its command into
   the wall at 1.34 m/s. Closer than 0.5 m the cap keeps falling, to 0.6 m/s. Rock straight ahead is left to the LiDAR tube brake, whose deceleration is now a parameter:
   3 m/s² on rescue maps (`BRAKE_RESCUE`), about 2/3 of what the 25° tilt limit gives. The idea of
   sizing the brake from the tilt limit comes from vDEMO's `stop_speed()` in `agents/planner.py`
   (3.5 m/s², 3/4 of g·tan 25°); our tube cap stays `sqrt(2·a·(d − 0.6)) − 0.3` and no code was
   copied. Cruise: aim point 4 m ahead (`RESCUE_LOOK`), cap 3 m/s, the airframe's limit; the
   GPS entrance approach is capped at 2.5 m/s instead of 1.8. With item 1, the mean return-leg
   speed on seed 6 rose from 1.95 to 2.45 m/s.
3. **Roof detection.** `climb_cap()` fitted planes to the 8 nearest returns. Those all lie on one
   LiDAR ring, a line whose "normal" is arbitrary, so a shaft wall read as a roof 1.1 m up with
   21 m of open shaft above (seed 6). Patches now span 0.9 m and must be two-dimensional.
   *Failure found:* the stricter patches miss a real roof on some ticks. On seed 0 the roof 0.9–1.0 m
   up flickered to "none", a climb started, and ceiling suction (0.35 g within 0.8 m) took the drone
   from 0.4 to 2.0 m/s upward in one second against a zero climb command: a 1.75 m/s hit, against
   the 2.0 m/s that breaks the frame. The climb cap now also takes the first rock cell the map holds
   straight overhead (within 4 m), seen when that roof was still ahead of the drone. A second case:
   on seed 4 the drone hovered with zero command under a roof 0.5 m up and was pulled into it at
   1.28 m/s. Whenever the roof is within 0.8 m the agent now descends out of the suction (at most
   1.2 m/s, and never below 0.7 m over the floor).
   *Failure found:* the four hardest shaft hits (seeds 0, 2, 3, 4, up to 1.75 m/s) all sat on the
   shaft's south wall, which leans about 37° in over the climb (offline check of `flyable_30cm.npz`:
   the shaft narrows by 1.5 m on that side between z 10 and 12). The roof fit needs a normal within
   53° of vertical, so it missed the wall, and the beams cannot follow it into the blind cone. On
   seed 3 the climb cap stayed at 1.5 m/s while the nearest return fell from 1.2 to 0.5 m in 0.9 s.
   Wall turbulence then took the drone to 2.15 m/s against a 0.9 m/s command, and it hit at 1.75 m/s.
   The climb now also brakes to stop 0.8 m short of any return more than 12° above level, at the
   roof's 1.5 m/s² (vertical component), with 0.5 m/s left to creep past. Creeping cost time: seeds
   3 and 4 spent 20 s and 11 s at 0.3–0.6 m/s scraping along that wall. The climb the brake holds back
   (up to 1 m/s) is now flown sideways instead, away from the return that set the brake, out into the
   open shaft.
4. **The shaft.** Straight up is the LiDAR's blind spot (props, above ~33°). The planner only
   trusted cells it had seen, so a vertical shaft was climbed around through cells seen from its
   walls: 53 s for 8 m on seed 6, 117 s in the shaft on seed 7. `integrate()` now takes the
   never-seen 3×3 column over the drone as weakly free (one LiDAR hit makes it rock again) and its
   top as a frontier. Giving back height already gained toward the survivor's level now costs
   1.5 points per metre (while climbing the shaft, a floor pocket 7 m down had ranked third); moving
   toward that level costs nothing. Seed 7 found the survivor at 253.7 s instead of 323.5 s
   (lap 476.5 → 415.6 s).
   *Failure found:* one seed 6 run then climbed the shaft past the survivor's level to the roof, was
   drawn up into a crack by ceiling suction and left the course at 269 s (`out_of_course: [0]`). The
   column now stops 1.5 m below any roof the steepest beams report (suction acts within 0.8 m) and
   1 m above the survivor's level.
5. **Aim point clipped by the course check.** The aim point may only advance along a line the map
   shows free *and* inside the measured course (rock above and below within 30 m). Paths keep to the
   course, but the straight line from the drone to a later path point often clips a cell beside it.
   On seed 1 this held the aim point 0.5–1 m ahead for 70 s of the 230 s outbound, at 1.15 m/s
   against 2.63 m/s when free, including 21 s in the shaft at 0.5 m/s. The check now allows one cell
   of margin (the simulator allows 1 s off course; one cell is 0.5 m).
6. **Trail home led back into the cave.** When the map has no route home, the agent retraces its
   breadcrumbs from the newest one. On the way back the drone flies a few metres from its outbound
   track, so no loop is cut and the newest crumbs are the return leg itself. On seed 6 the map route
   failed at the cave mouth (404 s, 8 m from base) and the drone flew 50 m back into the cave before
   coming out again: a 469 s lap instead of about 405 s. `crumb_path()` now joins the trail at the
   crumb within 6 m, in clear sight on the map, with the shortest way home.
7. **20 m hint error.** The survivor search started only within 5 m of the hint. With 20 m of error
   the hint is inside rock: for seeds 0–9 it is 6–20 m from any flyable space (offline check against
   `flyable_30cm.npz`, not used by the agent), so the search never started. On seed 0 (hint 17 m above
   the survivor) the drone explored toward the hint, hovered 10 m above the survivor out of the
   detector's 6 m range, gave up at 590 s and landed at 721 s without a rescue. The search now starts
   within the stated error of the hint, and while searching with an error it sweeps the nearest
   unsurveyed floor first (the survivor is as likely at the edge of the error ball as at its middle).
   Seed 0 then rescued at 242.7 s, lap 397.6 s. Floor beyond the error ball costs 2 points per metre
   past it: before that, seed 2 passed 8 m from the survivor at 200 s, then spent 120 s sweeping floor
   32 m from the hint (inside the search radius only through its drift allowance), lap 508.1 s.
   With zero error these rules reduce to the old ones.

Logs of the failure cases above are in [`runs/diagnostics/`](../runs/diagnostics/).

## Third pass: where the outbound leg loses time, the shaft column, landing (2026-12-02)

**Method.** Each lap is split into phases from the probe log: base → x 75, → y −100, → y −150,
→ y −172, the shaft climb to z 22, shaft top → rescue, the return, and the landing. Variants were
flown on the same seeds (0 and 3) and compared phase by phase. A run is deterministic per seed until
two versions decide differently; after that the flight is chaotic and the lap moves ±20–30 s for
reasons unrelated to the change. So a change is judged on the phase it targets, and only kept if it
does not cost elsewhere.

This pass went in two rounds. Items 1–4, 6 and 7 below came first, each from a probe of the
committed version (the numbers are in each item). The phase table is of that intermediate version,
and it led to items 5 and 8 and to the rejected variants.

**Diagnosis** (intermediate version, seeds 0 and 3, laps 324.4 s and 327.1 s):

| Phase | Seed 0 | Seed 3 | What limited it |
| --- | ---: | ---: | --- |
| Outbound, base → rescue | 189.7 s, 457 m | 190.7 s, 467 m | about 100 m more path than the way back |
| of which the shaft climb (18 m up) | 35.2 s | 30.0 s | climbed along the east wall, 0.5–1.0 m clear |
| Return, rescue → over base | 128.0 s, 355 m | 128.2 s, 367 m | close to 3 m/s throughout |
| Landing | 6.7 s | 8.2 s | |

The outbound leg loses about 60 s against the return over the same cave. 20–27 s of it is the
shaft and its top, 10–17 s the narrow section at x 18–34 (outbound flies it at z 4–6 beside the
rock, the return at z 6–7), and 8 s the junction at y −150…−172 (outbound takes a low channel, the
return a wide diagonal). The speed caps together cost about 35 s a lap against a flat 3 m/s.
Necessary margins (kept): the tube brake, the roof-suction guards and the slow creep within 0.5 m of
rock, which held every contact below 1 m/s on the seeds probed. Avoidable delays (changed in the
first round): paths hugging walls when the passage was wide, the side cap binding at 1.1–1.7 m from
rock, and the PID slowing as the aim point reached the end of a path about to be replanned. Left
after it: the shaft climbed beside its open middle (item 5), and the outbound route choice at the
junctions, where the frontier goal flips between near-equal candidates (the rejected momentum
term below).

**Changes kept** (each with the evidence that motivated it; source comments carry the details):

1. *Clearance in the path cost.* Rescue paths keep 1.5 m off rock where the passage allows it
   (was 1.0 m). With 1.0 m, paths took the bottom of a slot whose top is twice as wide.
2. *Open targets.* The chosen frontier cell sat on the rim of its face, 1.0–1.2 m from rock, so
   paths ran along walls (13% of outbound time within 0.8 m of rock). The target is now the most open
   cell of that face within 3 m.
3. *Side cap.* Full speed from 1.1 m of clearance instead of 1.7 m (it bound 100–170 s a lap).
   A *closing brake* replaces the margin: it limits only the speed toward the nearest return, so
   flying along a wall is not slowed but closing on it at a slant is.
4. *Replan before the path runs out.* The plan is refreshed before the 4 m aim point reaches the
   path's end, where the PID slows down (17–21 s per outbound leg at 1.3 m/s).
5. *The shaft column over the open middle.* The blind column overhead is assumed open only with
   1.2 m of room beside it, and over the roomiest spot within 3 m in clear sight, not over the drone.
   Seed 0 had climbed along the east wall (31 s) while the way back came down the middle 4 m west.
   Controlled on two seeds, each identical to its control up to the shaft bottom:

   | Seed | Shaft climb | Shaft top → rescue | Outbound | Rescue | Return | Landing | Lap |
   | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
   | 0 without | 38.1 s | 38.3 s | 240.7 s | 240.0 s | 129.6 s | 4.7 s | 375.0 s |
   | 0 **with** | **20.2 s** | **28.7 s** | **213.2 s** | **212.7 s** | 151.1 s | 17.4 s | 381.7 s |
   | 3 without | 30.0 s | 21.9 s | 190.7 s | 190.0 s | 128.2 s | 8.2 s | 327.1 s |
   | 3 **with** | **17.8 s** | 23.4 s | **180.0 s** | **179.7 s** | 124.5 s | 8.1 s | **312.6 s** |

   (Seed 3 "without" also has the landing code from before item 8.)

   The outbound gain (10.7 s and 27.5 s) is the change. After the rescue the two flights are
   different flights: seed 0 with the column came back along its own outbound trail through a
   low channel (+21.5 s) and its touchdown bounced for 12 s, both outside what the change touches
   (seed 3's return and landing did not move).
6. *Faster descents and climbs where safe.* With no rangefinder reading after a far one (floor beyond
   12 m) the drone descends at 1.5 m/s instead of 0.5; below a roof within 2 m it pushes back against
   upward drift harder than the autopilot does (seed 3 had been lifted at 1.8 m/s into a low roof).
7. *Survivor approach.* Within the exact hint, the camera is kept on it instead of spinning (the spin
   took 5–6 s to sweep a survivor already within 3 m); the final approach is capped at 2 m/s instead
   of 1.2 m/s, with all rock brakes still applied.
8. *Landing.* The landing spot is base in the drift-corrected frame, which was 0.06–0.79 m off at
   landing over 15 runs, against 0.21–2.07 m for GPS; GPS is used only if the two disagree by more
   than 3 m. The sim's own touchdown descends at 0.5 m/s and only counts a landing below 0.6 m/s, so a
   hand-over in a floor gust bounces and slides (1.3–3.0 m in 5 of 33 earlier runs, one ending 2.61 m
   from base). The agent now sinks at 0.2 m/s within 0.3 m of the floor, brakes drift instead of
   steering within 1 m of it, and hands over in a lull. A landing harness (fly out to the first
   entrance waypoint, return, land) measured the true distance from base:

   | Landing code | Seeds | Start of descent from base (mean) | Final, mean / median / max | Final over 1.5 m | Time |
   | --- | ---: | ---: | --- | ---: | ---: |
   | before (GPS spot, hand over at 0.3 m) | 0–7 | 0.79 m | 1.29 / 1.42 / 1.90 m | 4 of 8 | 16.2 s |
   | **kept** (frame spot, hand over in a lull) | 0–7 | 0.48 m | 0.52 / 0.35 / 1.32 m | 0 of 8 | 15.0 s |
   | **kept** | 0–15 | 0.49 m | 0.69 / 0.41 / 2.24 m | 2 of 16 | 15.5 s |

   The two long slides left (seeds 8 and 9 of the harness, 1.81 m and 2.24 m) are hand-overs at
   0.20–0.25 m/s drift that still bounced for 2.8 s. The harness truth is read by the harness only.

9. *No fast climbs into the blind cone* (found by the validation sweep). The first sweep of the
   frozen version (hash `480ceb4d…`) passed seed 0 and crashed on seed 1 at 156.2 s
   ([result](../runs/team1_rescue_easy_seed1_20261202_195650.json); per-tick probe
   `runs/diagnostics/seed1_blind_climb_flip.npz`). At the shaft top (z 21) the goal switched to a
   frontier 13 m south; the path dropped 10 m, turned north and climbed again toward a column assumed
   open 3–5 m to the side. That climb ran at 34° and 2.9 m/s (1.6 up, 2.4 across). The props hide
   everything above 33° from the LiDAR, so the tube brake along the velocity saw nothing; rock showed
   1.26 m off, 0.4 s before contact, and the closing brake could not shed 2.4 m/s in that time. A
   1.54 m/s hit tipped the airframe and a second touch flipped it. Climbing steeper than 25° above the
   body's horizon (one beam spacing under the cone) is now held to 1.5 m/s, the straight-climb speed
   the roof and wall brakes were built for. The probed laps spend 11–17 s that steep above 1.5 m/s,
   so this costs about 5–7 s a lap. The sweep was restarted on the fixed code (hash `c5cce6de…`).

10. *Search when odometry drift hides an exact hint* (found by the second validation sweep). On
    seed 2 the fixed code reached the survivor shaft's top at 196 s and never rescued: odometry had
    drifted 9.3 m by then, so the exact hint, placed in our own frame, sat inside rock. Nothing
    reachable came within 5 m of it, the search never started, and the drone circled the shaft top
    for over 130 s, replanning every few tenths of a second toward goals it could not reach (the
    run was stopped at 310 s; partial progress
    `runs/diagnostics/seed2_drifted_hint_no_rescue_progress.jsonl`). The agent now also starts the
    search after 30 s within 5 m + 2% of its distance flown from the hint, exactly as if the hint
    carried that much error. With a 20 m hint error the search already starts at 20 m, so this only
    changes laps whose odometry passes 750 m. Final hash `0adabf69…`.

**Rejected.**

- *Momentum in the frontier score* (penalise targets behind the current velocity, to stop the
  junction flip-flops): seed 0 333.1 s vs 324.4 s, seed 3 329.4 s vs 327.1 s, outbound paths 23–43 m
  longer. The reversal it targeted on seed 0 happened anyway.
- *Hand over only on the floor* (sink at 0.2 m/s until the rangefinder reads nothing, at most 3 s):
  seeds 0–4 mean final 0.88 m against 0.43 m. Sinking that slowly through the floor gusts let the
  drone drift further before touchdown than the bounce it was meant to avoid.
- *Hand over within 0.15 m of the floor below 0.3 m/s drift*: seeds 0–9 mean final 0.97 m (max
  2.24 m) against 0.82 m, and slower; its 3 s fallback handed over at 0.73 m/s drift on seed 8.

**Known remaining delays.** On seed 0 the drone twice stalled 6–12 s under a 1.1 m roof at
(57, −7, 5): a ledge frontier 2 m above it is free in the map but the roof forbids the climb, until
the 8 s no-progress rule gives the goal up. It is one spot on one seed; a faster give-up risked
dropping real shaft goals under leaning walls, so it was left. The return can follow the outbound
trail through a low channel when the map route is costlier (seed 0: 151 s instead of 128 s).
The agent turns home on a survivor detection within 2 m, while the simulator counts the rescue at
3 m with a clear line. Usually the two are a few seconds apart (the first `return` progress row
follows the rescue by 1–13 s on the 27 logged laps), but on standard seed 2 the simulator counted
the rescue at 220.1 s and the agent turned home only at 260–270 s. Detections carry 0.2 m noise per
axis, so a single reading under 2.5 m could come from 3 m away; turning home on it would need
several averaged readings. It was found during the final sweep and left unchanged rather than
restart the validation.

## Verification status

The submitted agent is 273e7238 with SLAM (file hash bf7a1d79), validated on 24 of 24 runs; its
per-seed results are in `report/FINAL_REPORT.md`, section 5 and appendix A. The tables below
validate 7d87055, the first validated agent, without SLAM, now the comparison baseline. That
version (agent hash `0adabf69…`, flight control `045129cb…`) was flown once per seed on
the course's **unmodified** simulator (`cavesim/` as in the instructor's repository, run on
Windows), with default noise and disturbances, one drone and LiDAR lite. Commands:
`python -m agents.eval_rescue --seeds 0 1 2 3 4 5 6 7 8 9` and the same with `--target-error 20`.
"Survivor reached" is the simulator's rescue time (within 3 m with a clear line); the landing
distance is from the stored true trail; contacts include any touchdown bump.

### Standard hint

| Seed | Result | Survivor reached | Lap | Landing from base | Battery left | Contacts / worst | Failure cause |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| [0](../runs/team1_rescue_easy_seed0_20261203_035630.json) | Pass | 177.9 s | 315.9 s | 0.27 m | 67.5% | 2 / 0.89 m/s | — |
| [1](../runs/team1_rescue_easy_seed1_20261203_043615.json) | Pass | 183.3 s | 320.8 s | 0.35 m | 67.1% | 1 / 0.76 m/s | — |
| [2](../runs/team1_rescue_easy_seed2_20261203_045653.json) | Pass | 220.1 s | 391.7 s | 0.90 m | 60.9% | 1 / 0.56 m/s | — |
| [3](../runs/team1_rescue_easy_seed3_20261203_041632.json) | Pass | 177.9 s | 311.1 s | 0.55 m | 68.0% | 0 / 0.00 m/s | — |
| [4](../runs/team1_rescue_easy_seed4_20261203_053404.json) | Pass | 178.0 s | 312.0 s | 0.16 m | 67.8% | 1 / 0.72 m/s | — |
| [5](../runs/team1_rescue_easy_seed5_20261203_055422.json) | Pass | 185.5 s | 321.9 s | 0.28 m | 67.1% | 0 / 0.00 m/s | — |
| [6](../runs/team1_rescue_easy_seed6_20261203_061758.json) | Pass | 214.8 s | 346.5 s | 0.43 m | 64.8% | 2 / 0.87 m/s | — |
| [7](../runs/team1_rescue_easy_seed7_20261203_064741.json) | Pass | 182.4 s | 320.5 s | 0.60 m | 67.1% | 1 / 0.90 m/s | — |
| [8](../runs/team1_rescue_easy_seed8_20261203_033521.json) | Pass | 188.7 s | 325.6 s | 0.65 m | 66.5% | 1 / 0.40 m/s | — |
| [9](../runs/team1_rescue_easy_seed9_20261203_071733.json) | Pass | 185.1 s | 320.4 s | 1.21 m | 67.1% | 2 / 0.86 m/s | — |

**10/10 pass.** Lap median **320.6 s**, mean 328.6 s (311.1–391.7 s); worst contact 0.90 m/s (a crash needs 2.0 m/s); landing 0.16–1.21 m from base (limit 3 m).

### 20 m hint error

| Seed | Result | Survivor reached | Lap | Landing from base | Battery left | Contacts / worst | Failure cause |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| [0](../runs/team1_rescue_easy_err20_seed0_20261203_064418.json) | Pass | 187.0 s | 349.4 s | 0.81 m | 64.6% | 1 / 0.52 m/s | — |
| [1](../runs/team1_rescue_easy_err20_seed1_20261203_070809.json) | Pass | 196.5 s | 329.6 s | 0.40 m | 66.3% | 1 / 0.90 m/s | — |
| [2](../runs/team1_rescue_easy_err20_seed2_20261203_075425.json) | Pass | 189.1 s | 325.3 s | 0.99 m | 66.5% | 1 / 0.60 m/s | — |
| [3](../runs/team1_rescue_easy_err20_seed3_20261203_075425.json) | Pass | 257.1 s | 398.0 s | 0.89 m | 60.2% | 3 / 1.17 m/s | — |
| [4](../runs/team1_rescue_easy_err20_seed4_20261203_033521.json) | Pass | 261.4 s | 393.4 s | 0.40 m | 60.3% | 1 / 0.44 m/s | — |
| [5](../runs/team1_rescue_easy_err20_seed5_20261203_041006.json) | Pass | 213.8 s | 345.2 s | 0.88 m | 65.1% | 2 / 0.78 m/s | — |
| [6](../runs/team1_rescue_easy_err20_seed6_20261203_043945.json) | Pass | 215.5 s | 348.2 s | 1.12 m | 64.6% | 2 / 0.87 m/s | — |
| [7](../runs/team1_rescue_easy_err20_seed7_20261203_051117.json) | Pass | 252.4 s | 385.1 s | 0.14 m | 61.0% | 2 / 0.50 m/s | — |
| [8](../runs/team1_rescue_easy_err20_seed8_20261203_054352.json) | Pass | 197.9 s | 332.9 s | 0.59 m | 65.9% | 0 / 0.00 m/s | — |
| [9](../runs/team1_rescue_easy_err20_seed9_20261203_060808.json) | Pass | 253.4 s | 388.2 s | 0.63 m | 61.0% | 2 / 0.72 m/s | — |

**10/10 pass.** Lap median **348.8 s**, mean 359.5 s (325.3–398.0 s); worst contact 1.17 m/s (a crash needs 2.0 m/s); landing 0.14–1.12 m from base (limit 3 m).

Every result in these tables has `finished: true`, `success: true`, `returned: [0]`, no crash, course
departure or exhausted battery. Two earlier frozen versions failed during validation (seed 1
flipped in the blind cone; seed 2 never searched because drift hid the exact hint) and were fixed,
items 9 and 10 above; every run in these tables was flown again on 7d87055's code.

### Previous validated version (fallback)

Commit `f91c059` (agent `1f35cf49…`, local tag `team1-fallback-f91c059`), standard hint only;
restore with `git checkout f91c059 -- agents/team1.py agents/flight_control.py`:

| Seed | Rescue | Lap | Landing from base | Battery left | Contacts (worst) | Old code lap |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| 0 | 423.8 s | 645.1 s | 1.58 m | 41.9% | 2 (0.95 m/s) | 770.8 s |
| 1 | 424.7 s | 637.9 s | 1.13 m | 42.4% | 4 (0.99 m/s) | 780.0 s |
| 2 | 307.1 s | 528.0 s | 1.14 m | 52.1% | 1 (0.45 m/s) | 765.4 s |
| 3 | 410.3 s | 678.2 s | 2.61 m | 39.3% | 4 (0.53 m/s) | 729.5 s |
| 4 | 317.2 s | 565.2 s | 1.12 m | 49.0% | 3 (0.51 m/s) | 649.6 s |
| 5 | 330.4 s | 563.8 s | 1.39 m | 49.0% | 2 (0.49 m/s) | — |
| 6 | 371.0 s | 615.5 s | 1.28 m | 44.8% | 2 (0.85 m/s) | 917.8 s |
| 7 | 399.1 s | 681.7 s | 1.92 m | 38.6% | 9 (1.17 m/s) | — |
| 8 | 378.4 s | 588.0 s | 1.08 m | 46.7% | 4 (0.79 m/s) | — |
| 9 | 362.8 s | 578.7 s | 1.53 m | 47.7% | 2 (0.78 m/s) | — |

Mean lap **608.2 s** over ten seeds. On the six seeds the older agent (`fa6a474a…`) also
finished, the mean lap had fallen from 768.9 s to 611.7 s; its seeds 5, 7 and 8 were not flown,
and its seed 9 run was killed by an out-of-memory error at 588 s (rescued at 484.9 s).

Drift and its correction over the fallback's ten runs ([`docs/team1_drift.svg`](team1_drift.svg)):
raw odometry is 0.7–9.2 m from the truth at landing, the corrected frame 0.22–0.72 m.
Corrected error at the rescue stays at the raw level (up to 6.7 m): that version only matched
scans against earlier keyframes and the home anchor, so it had nothing to correct against on the
way out. The pose graph above also matches each keyframe against the ones just before it.

![Odometry drift vs corrected frame, seeds 0-9](team1_drift.svg)

The [autonomous test report](../AUTONOMOUS_TEST_RESULTS.md) contains the progress history,
source hashes and result links. Portable recordings and results are published in the
[run archive](../runs/README.md). The local Python environment, tooling and large binary
debugging snapshots remain ignored by Git. Run the evaluator to create new results.

To view a saved trajectory, start a local HTTP server from the project directory:

```bash
python -m http.server 8000 --bind 127.0.0.1
```

Open `/viewer/?record=/runs/<your-result-file>.json` on that server.
The bottom replay controls scrub the recorded positions. Heading is reconstructed from
movement; full attitude, LiDAR and video were not recorded. At 16×, the replay takes about 40 s.

The original trajectory replay above shows an earlier successful agent version at
639.6 s. Its source is preserved in
[`runs/team1_first_success.py`](../runs/team1_first_success.py).

The latest manual recording, `runs/manual_20261105_221651.jsonl`, completed the mission
in 369.5 s, rescued at 195.4 s, had no collisions and landed 2.09 m from base.
Its full viewer history and score are saved in
[`runs/manual_20261105_221651_mission.json`](../runs/manual_20261105_221651_mission.json).
The separate recorded-route PID exercise (`agents/team1_pid.py`) flies that recording's route
and passes on seed 0: rescue 255.5 s, lap 528.1 s, landed 0.92 m from base, 4 contacts (worst
0.84 m/s). The first try on 2026-12-01 rescued at the same time but stalled on the return:
odometry drifted 1.9 m between laying a breadcrumb and flying back to it, which put the crumb
behind a rock edge, and the LiDAR brake then zeroed the command for good. The return now slides
round such edges (the turned heading with the most progress), counts a crumb it has passed as
reached, and skips a waypoint after 10 s without progress. `python -m agents.team1_pid_plot`
draws the tracking error from `runs/team1_pid_log.csv` into
[`docs/team1_pid_error.svg`](team1_pid_error.svg): the error shrinks on every one of the 666
waypoint legs (median 2.2 m when a waypoint becomes current, 1.3 m when it is reached).

Focused checks:

```bash
python -m pytest -q tests/test_team1_rescue.py tests/test_team1_pid.py tests/test_session.py
node tests/test_keyboard.mjs
node tests/test_recording.mjs
```

This branch also carries small `cavesim/` changes made for an older macOS PyBullet build
(smaller mesh chunks and ray batches) and a pause broadcast in `cavesim/run.py`. They do not
change geometry, scoring, battery, crash thresholds or sensor noise, and the agent does not need
them. The validation tables above were flown on the instructor's unmodified `cavesim/`, from a
separate worktree:

```bash
git worktree add --detach ../stock-sim HEAD
cd ../stock-sim && git checkout origin/main -- cavesim   # origin = the instructor's repository
python -m agents.eval_rescue --seeds 0 1 2 3 4 5 6 7 8 9
```

The third-pass diagnostics and ablations ran on this branch's `cavesim/`; they compare variants
on the same simulator, so the branch changes do not bias them. 7d87055's code was first flown on
this branch's `cavesim/` too: 18 of 18 runs passed (results in
[`runs/diagnostics/branch_sim/`](../runs/diagnostics/branch_sim/)). Twelve of those laps match the
unmodified simulator's to the 0.1 s. On the other six the two simulators part ways somewhere
along the lap (standard seed 8 only after the rescue), and the laps differ by 1.4–46.9 s (standard seed 5: 350.8 s on
the branch copy, 321.9 s unmodified; err20 seed 7: 338.2 s against 385.1 s).

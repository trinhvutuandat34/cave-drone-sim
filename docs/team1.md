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

Each simulation needs about 1 GB of RAM, and about 1.4 GB at peak while planning, so on an 8 GB
machine run at most three evaluations in parallel (for example one per terminal with
different `--seeds`).

The evaluator uses the standard 1,200-second rescue rules, default sensor noise,
odometry and aerodynamic disturbances. It saves timestamped scores, trails and
10-second progress snapshots in `runs/`. Each result includes hashes of the agent
and shared flight controller. A failed mission produces a nonzero exit status;
an interrupted evaluation is marked `finished: false`.

The optional location-error experiment is:

```bash
python -m agents.eval_rescue --seeds 0 1 2 --target-error 20
```

## Approach

1. Follow the public entrance route using outdoor GPS and downward range for height.
2. Integrate LiDAR and downward-range measurements into a 0.5 m log-odds occupancy grid.
3. Plan through observed free cells with `MCP_Geometric`, preferring clearance from rock.
   Choose unexplored tunnel frontiers using travel cost and distance to the supplied
   survivor location. Distinguish scan gaps from an unexplored face, and remember
   regions where the drone has stopped progressing. Exclusions use 3D distance so
   a failed search does not hide a passage on another level.
4. Follow the planned path with velocity commands, local steering, LiDAR braking and
   ceiling/floor limits. A direction outside measured LiDAR coverage is not assumed free.
5. Use the survivor detector to refine the goal. A sighting alone is insufficient:
   approach within 2 m before returning, leaving margin for the referee's 3 m rule.
   Near an inaccurate hint, visit nearby ground outside the camera's recorded coverage.
6. Return using the map or the drone's own breadcrumbs. Match scans to earlier
   keyframes on return, then use reacquired GPS for the landing approach.

## SLAM: how the agent keeps its map and position consistent

The drone only gets odometry (`obs.pos`), which drifts: the simulator adds a heading random
walk plus a heading error proportional to how much the drone has turned, and a smaller
position error per metre flown (`update_odom` in `cavesim/sim.py`). Heading error dominates,
because a small yaw error swings every later metre sideways. The agent never sees the true
position; the evaluator logs it only for scoring.

The agent keeps one correction `corr = (yaw, t)`: its belief of the world is
`rot_z(yaw) @ odom + t`. Every LiDAR scan is put into the occupancy grid through that
correction (`correct()`), so the map, breadcrumbs and plans all live in the corrected frame.
`track_drift()` updates the correction once per second:

| Where | Reference cloud | When |
| --- | --- | --- |
| Near home (within 25 m of the landing spot) | scans from the first seconds of the mission (the *anchor*), taken before any drift | return and landing |
| Elsewhere on the way out | keyframe clouds stored every 8 m, only ones older than 30 s | when exploration loops back past an old keyframe (loop closure) |
| Elsewhere on the way back | the nearest outbound keyframe | return |

`icp()` aligns the last second of scans (decimated) to the reference with a coarse-to-fine
point-to-point ICP: yaw about z plus a 3D shift, with the matching gate shrinking from 6 m to
0.5 m so several metres of drift still converge. Caves repeat themselves, so a fit is used
only if its median residual is below 0.3 m, it explains at least half of the scan and no less
than the current correction does, the yaw stays under 0.3 rad, and the scan centre moves less
than 2 m. Accepted fits are blended in at 20% per update, so one bad match cannot jump the map.
Outdoors, reacquired GPS sets the landing spot directly (filtered offset between GPS and odometry).

What this can and cannot fix: on the way out the drone mostly flies into new rock, with no
earlier scan to compare against, so outbound drift is unobservable and left alone; the map
stays locally consistent because it is built from the same drifting odometry. On the way back
every scan overlaps an outbound keyframe or the home anchor, which pulls the drone back into
the frame its map and breadcrumbs were drawn in, and that is what the return needs.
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

## Verification status

All ten seeds pass on the course's **unmodified** simulator (`cavesim/` as in the
instructor's repository, run on Windows), with default noise and disturbances, one drone,
LiDAR lite, and zero added target error:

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

Mean lap **608.2 s** over ten seeds. On the six seeds the old code also finished, the mean
lap fell from 768.9 s to 611.7 s. Every result has `finished: true`, `success: true`,
`returned: [0]`, no crash, course departure or exhausted battery, and the agent hash
`1f35cf49…`. Contact counts include the landing touchdown. Old-code laps are from the
previous agent (`fa6a474a…`) on the same unmodified simulator; its seeds 5, 7 and 8 were not
flown, and its seed 9 run was killed by an out-of-memory error at 588 s (rescued at 484.9 s),
when too many simulations ran at once. The optional 20 m target-error challenge remains untested.

Before this change, on the Mac-adjusted simulator, the agent passed seeds 0 and 1 in 640.6 s
and 720.6 s.

Drift and its correction over the same ten runs ([`docs/team1_drift.svg`](team1_drift.svg)):
raw odometry is 0.7–9.2 m from the truth at landing, the corrected frame 0.22–0.72 m.
Corrected error at the rescue stays at the raw level (up to 6.7 m), as expected without
revisits on the way out (see the SLAM section above).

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
them: the ten-seed table above was flown on the instructor's unmodified `cavesim/`.

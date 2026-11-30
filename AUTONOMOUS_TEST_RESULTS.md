# Autonomous rescue test progress and results

Report date: **2026-12-01, Asia/Seoul**. All mission times below are **simulated seconds**.

The current flight code completed **all ten seeds tested (0–9)** on the course's unmodified
simulator: it entered the cave, rescued the survivor, returned, and landed inside the required
base radius. Mean lap time **608.2 s**.

## Final autonomous results

| Seed | Result | Rescue time | Mission time | Landing distance | Battery remaining | Contacts / maximum impact |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| 0 | Pass | 423.8 s | 645.1 s | 1.58 m | 41.9% | 2 / 0.95 m/s |
| 1 | Pass | 424.7 s | 637.9 s | 1.13 m | 42.4% | 4 / 0.99 m/s |
| 2 | Pass | 307.1 s | 528.0 s | 1.14 m | 52.1% | 1 / 0.45 m/s |
| 3 | Pass | 410.3 s | 678.2 s | 2.61 m | 39.3% | 4 / 0.53 m/s |
| 4 | Pass | 317.2 s | 565.2 s | 1.12 m | 49.0% | 3 / 0.51 m/s |
| 5 | Pass | 330.4 s | 563.8 s | 1.39 m | 49.0% | 2 / 0.49 m/s |
| 6 | Pass | 371.0 s | 615.5 s | 1.28 m | 44.8% | 2 / 0.85 m/s |
| 7 | Pass | 399.1 s | 681.7 s | 1.92 m | 38.6% | 9 / 1.17 m/s |
| 8 | Pass | 378.4 s | 588.0 s | 1.08 m | 46.7% | 4 / 0.79 m/s |
| 9 | Pass | 362.8 s | 578.7 s | 1.53 m | 47.7% | 2 / 0.78 m/s |

All results have `finished: true`, `success: true`, `returned: [0]`, a recorded rescue time,
and empty `crashed`, `out_of_course`, and `battery_dead` lists. Contacts include the landing
touchdown; none came near the 2.0 m/s crash speed. Landing distances are calculated from the
final stored true positions, rather than drifting odometry positions.

Result files are `runs/team1_rescue_easy_seed<N>_<timestamp>.json` with a matching
`_progress.jsonl`; the [run archive](runs/README.md) links each one.

### Compared with the previous agent

The previous agent (hash `fa6a474a…`, the 2026-11-05 version) was flown on the same unmodified
simulator for comparison:

| Seed | Previous lap | Current lap | Previous rescue | Current rescue |
| --- | ---: | ---: | ---: | ---: |
| 0 | 770.8 s | 645.1 s | 471.6 s | 423.8 s |
| 1 | 780.0 s | 637.9 s | 456.3 s | 424.7 s |
| 2 | 765.4 s | 528.0 s | 416.3 s | 307.1 s |
| 3 | 729.5 s | 678.2 s | 445.4 s | 410.3 s |
| 4 | 649.6 s | 565.2 s | 374.7 s | 317.2 s |
| 6 | 917.8 s | 615.5 s | 405.0 s | 371.0 s |
| Mean | 768.9 s | 611.7 s | 428.2 s | 375.7 s |

The speed-up comes from a longer PID look-ahead (cruise 2.5 m/s instead of about 1.5 m/s in
open passages) and frontier scoring that no longer holds the drone on its current level; see
[the agent guide](docs/team1.md#faster-laps-2026-12-01). The cost is more slow contacts in
the survivor shaft: 11 before landing on these six seeds, against 4. The previous agent's seed 0
file records hash `f0294a0f…`, the same source with Windows line endings (hashed before the
evaluator normalised them). Its seed 9 run was killed by an out-of-memory error at 588 s
after rescuing at 484.9 s, and is not archived.

## Configuration and success criteria

| Setting | Value |
| --- | --- |
| Agent / evaluator | [`agents.team1`](agents/team1.py) / [`eval_rescue.py`](agents/eval_rescue.py) |
| Map / drones | `rescue_easy` / 1 |
| LiDAR | `lite` (16 channels, 256 azimuth steps) |
| Odometry, IMU and aerodynamic disturbances | Simulator defaults |
| Added target-coordinate error | 0 m |
| Mission limit | 1,200 simulated seconds |
| Rescue | Within 3 m of the survivor with clear visibility |
| Return | Land within 3 m horizontally of base |
| Required outcome | Rescue and return, with no crash, course departure or battery exhaustion |

The agent maps observed LiDAR free space at 0.5 m resolution, plans with
`MCP_Geometric`, corrects drift against earlier scans, and uses outdoor GPS again
for landing. It does not load archived routes or map truth as flight inputs.
See the [agent guide](docs/team1.md) and [course rules](docs/student_guide.md).

## Progress during development

These records cover different code versions. They are not pooled with the final
ten tests when reporting the final result.

| Stage / saved record | Observed result |
| --- | --- |
| [Recorded-route PID experiment](runs/team1_pid_rescue_easy_seed0.json) | Rescued at 479.7 s; exhausted the battery at 1,144.1 s without returning. |
| [Early live-mapping collision](runs/team1_rescue_easy_seed0_20261105_194505.json) | Completed failure: crashed at 128.7 s. |
| [Course-boundary experiment](runs/team1_rescue_easy_seed0_20261105_202132.json) | Completed failure: left the course at 436.9 s. |
| [Return-descent investigation](runs/team1_rescue_easy_seed0_20261105_205203.json) | Rescued at 463.5 s; interrupted at 793.8 s after the return stalled. `finished: false`. |
| [First complete autonomous mission, seed 0](runs/team1_rescue_easy_seed0_20261105_211109.json) | Completed success in 639.6 s using an earlier agent version. |
| [Earlier seed 1 attempt](runs/team1_rescue_easy_seed1_20261105_211109.json) | Returned and landed at 844.7 s without rescuing the survivor; mission failed. |
| [3D recovery revision, seed 1](runs/team1_rescue_easy_seed1_20261105_215030.json) | Rescued at 482.6 s; interrupted during return at 564.4 s. Not a completed mission. |
| [Previous final seed 1](runs/team1_rescue_easy_seed1_20261105_220956.json) | Completed success in 720.6 s (Mac-adjusted simulator). |
| [Previous final seed 0](runs/team1_rescue_easy_seed0_20261105_223227.json) | Completed success in 640.6 s (Mac-adjusted simulator). |
| Previous agent on the unmodified simulator, seeds 0–4 and 6 | Six passes, mean lap 768.9 s; see the comparison table above. |
| Current agent, seeds 0–9 | Ten passes, mean lap 608.2 s. |

The changes leading to the final version included:

1. Fitting PyBullet mesh and ray batches to the Mac build's limits, without removing geometry.
2. Handing entrance navigation over to the map at the public entrance.
3. Bounding ceiling-plane extrapolation so distant sloping rock does not invent a low roof.
4. Allowing slow descent when the ground is beyond the downward rangefinder's 12 m reach.
5. Using 3D recovery exclusions so a failed search does not hide a passage above it.
6. Searching nearby ground outside recorded camera coverage when odometry makes the hint insufficient.
7. Using scan matching and reacquired GPS on return and landing.
8. A 3 m PID look-ahead with a 2.5 m/s cap, and frontier scoring without a height penalty (2026-12-01).

Interrupted records are retained for diagnosis. They count as neither completed
successes nor completed failures. Some legacy records lack a `finished` field;
the archive index identifies that missing completion metadata explicitly.

## Tested source identity

All ten final result files record the following SHA-256 values (computed with LF line
endings, so they are the same on Windows and macOS). They match the checked-in flight sources:

| File | SHA-256 |
| --- | --- |
| `agents/team1.py` | `1f35cf4964b0765b68e764a6b87d2d9122818d5ab8a3c4b050901c06c1764086` |
| `agents/flight_control.py` | `2bccf6e6e5f5172d96be3fb1541b77781c9f10cfa7519ebf3756a16a51f6c364` |

The previous agent's 2026-11-05 results record `agents/team1.py` as
`fa6a474a9b38d3f2044db313b6d9d2bcd4dbaff2b433cef23747f5a67c37d615` (commit `b469a98`).

The archive also has compatibility for
legacy progress metadata: older Python logs sometimes contain `roof_gap: Infinity`.
The viewer reads that sentinel as missing metadata; new evaluator exports use JSON
`null`. Original archived measurements, scores and trajectories remain unchanged.

## Manual reference flight

This manual flight is a separate reference, not part of the autonomous pass count.

| Mission time | Rescue time | Landing distance | Collisions | Result |
| ---: | ---: | ---: | ---: | --- |
| 369.5 s | 195.4 s | 2.09 m | 0 | Pass |

- [Manual observations and keyboard inputs](runs/manual_20261105_221651.jsonl).
- [Manual score, trajectories and original viewer history](runs/manual_20261105_221651_mission.json).

## Recorded-route PID exercise

`agents/team1_pid.py` follows the route from this manual recording with a PID controller.
On seed 0 it passes ([result](runs/team1_pid_rescue_easy_seed0_20261201_004751.json),
[progress](runs/team1_pid_rescue_easy_seed0_20261201_004751_progress.jsonl)):

| Mission time | Rescue time | Landing distance | Collisions | Result |
| ---: | ---: | ---: | ---: | --- |
| 528.1 s | 255.5 s | 0.92 m | 4 (worst 0.84 m/s) | Pass |

The first try with this route ([result](runs/team1_pid_rescue_easy_seed0_20261201_094155.json))
rescued at the same 255.5 s but stalled on the return and exhausted the battery at 1,168.6 s:
odometry drift between laying a breadcrumb and flying back to it put the crumb behind a rock
edge, and the LiDAR brake zeroed the command. See [the agent guide](docs/team1.md) for the fix
and the [tracking-error plot](docs/team1_pid_error.svg). Only seed 0, the seed the route was
recorded on, has been flown.

## Reproduce and inspect

After following the [environment setup](README.md), activate the environment and run:

```bash
conda activate cave-drone
python -m agents.eval_rescue --seeds 0 1 2 3 4 5 6 7 8 9
```

The evaluator writes timestamped scores and progress logs into `runs/` and returns a
nonzero exit status if a mission fails. To check the focused regressions:

```bash
python -m pytest -q tests/test_team1_rescue.py tests/test_team1_pid.py tests/test_session.py
node tests/test_keyboard.mjs
node tests/test_recording.mjs
```

To replay an archived autonomous trajectory:

```bash
python -m http.server 8000 --bind 127.0.0.1
```

Open [seed 0 replay](http://127.0.0.1:8000/viewer/?record=/runs/team1_rescue_easy_seed0_20261201_041518.json&main=map&inset=chase)
or [seed 2 replay](http://127.0.0.1:8000/viewer/?record=/runs/team1_rescue_easy_seed2_20261201_044350.json&main=map&inset=chase).
Press the bottom play button or scrub the timeline. At 16×, these replays take about
40 s and 33 s respectively. Autonomous headings are reconstructed from recorded
positions; full attitude, LiDAR and video were not recorded in these evaluations.

## Archive scope and limitations

The [runs folder](runs/README.md) includes scores, trajectories, progress logs, manual
recordings, routes, CSV output, small diagnostics and historical agent source snapshots.
The local `runs/env/` environment, `runs/tooling/`, and large `.pkl` / `.pkl.gz`
debugging snapshots stay local and can be regenerated when needed.

The final agent has been checked on seeds 0–9 with zero added target error, one drone and
LiDAR lite. The optional 20 m target-error challenge, other maps and multi-drone runs remain
unverified.

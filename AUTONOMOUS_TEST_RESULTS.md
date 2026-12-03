# Autonomous rescue test progress and results

Report date: **2026-12-03, Asia/Seoul**. All mission times below are **simulated seconds**.

**20 of 20 missions pass** with the final agent on the instructor's unmodified simulator: standard hint 10/10, median lap 320.6 s (the previous validated version averaged 608.2 s); 20 m hint error 10/10, median 348.8 s. Worst contact 1.17 m/s, every landing within 1.21 m of base. The 300 s median target was not reached.

## Final autonomous results (hash `0adabf69…`)

One run per seed, flown with `python -m agents.eval_rescue` on the course's unmodified simulator.
Landing distances are from the stored true trail (first point = base), not from odometry.
"Survivor reached" is the simulator's rescue time (within 3 m with a clear line); contacts include
any touchdown bump. This branch's own `cavesim/` carries macOS mesh-chunking changes, so these runs
were flown from a worktree with the instructor's `cavesim/` (see [Reproduce](#reproduce-and-inspect)).

### Standard hint (target error 0 m)

| Seed | Result | Survivor reached | Lap | Landing from base | Battery left | Contacts / worst | Failure cause |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| [0](runs/team1_rescue_easy_seed0_20261203_035630.json) | Pass | 177.9 s | 315.9 s | 0.27 m | 67.5% | 2 / 0.89 m/s | — |
| [1](runs/team1_rescue_easy_seed1_20261203_043615.json) | Pass | 183.3 s | 320.8 s | 0.35 m | 67.1% | 1 / 0.76 m/s | — |
| [2](runs/team1_rescue_easy_seed2_20261203_045653.json) | Pass | 220.1 s | 391.7 s | 0.90 m | 60.9% | 1 / 0.56 m/s | — |
| [3](runs/team1_rescue_easy_seed3_20261203_041632.json) | Pass | 177.9 s | 311.1 s | 0.55 m | 68.0% | 0 / 0.00 m/s | — |
| [4](runs/team1_rescue_easy_seed4_20261203_053404.json) | Pass | 178.0 s | 312.0 s | 0.16 m | 67.8% | 1 / 0.72 m/s | — |
| [5](runs/team1_rescue_easy_seed5_20261203_055422.json) | Pass | 185.5 s | 321.9 s | 0.28 m | 67.1% | 0 / 0.00 m/s | — |
| [6](runs/team1_rescue_easy_seed6_20261203_061758.json) | Pass | 214.8 s | 346.5 s | 0.43 m | 64.8% | 2 / 0.87 m/s | — |
| [7](runs/team1_rescue_easy_seed7_20261203_064741.json) | Pass | 182.4 s | 320.5 s | 0.60 m | 67.1% | 1 / 0.90 m/s | — |
| [8](runs/team1_rescue_easy_seed8_20261203_033521.json) | Pass | 188.7 s | 325.6 s | 0.65 m | 66.5% | 1 / 0.40 m/s | — |
| [9](runs/team1_rescue_easy_seed9_20261203_071733.json) | Pass | 185.1 s | 320.4 s | 1.21 m | 67.1% | 2 / 0.86 m/s | — |

**10/10 pass.** Lap median **320.6 s**, mean 328.6 s (311.1–391.7 s); worst contact 0.90 m/s (a crash needs 2.0 m/s); landing 0.16–1.21 m from base (limit 3 m).

### 20 m hint error (`--target-error 20`)

| Seed | Result | Survivor reached | Lap | Landing from base | Battery left | Contacts / worst | Failure cause |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| [0](runs/team1_rescue_easy_err20_seed0_20261203_064418.json) | Pass | 187.0 s | 349.4 s | 0.81 m | 64.6% | 1 / 0.52 m/s | — |
| [1](runs/team1_rescue_easy_err20_seed1_20261203_070809.json) | Pass | 196.5 s | 329.6 s | 0.40 m | 66.3% | 1 / 0.90 m/s | — |
| [2](runs/team1_rescue_easy_err20_seed2_20261203_075425.json) | Pass | 189.1 s | 325.3 s | 0.99 m | 66.5% | 1 / 0.60 m/s | — |
| [3](runs/team1_rescue_easy_err20_seed3_20261203_075425.json) | Pass | 257.1 s | 398.0 s | 0.89 m | 60.2% | 3 / 1.17 m/s | — |
| [4](runs/team1_rescue_easy_err20_seed4_20261203_033521.json) | Pass | 261.4 s | 393.4 s | 0.40 m | 60.3% | 1 / 0.44 m/s | — |
| [5](runs/team1_rescue_easy_err20_seed5_20261203_041006.json) | Pass | 213.8 s | 345.2 s | 0.88 m | 65.1% | 2 / 0.78 m/s | — |
| [6](runs/team1_rescue_easy_err20_seed6_20261203_043945.json) | Pass | 215.5 s | 348.2 s | 1.12 m | 64.6% | 2 / 0.87 m/s | — |
| [7](runs/team1_rescue_easy_err20_seed7_20261203_051117.json) | Pass | 252.4 s | 385.1 s | 0.14 m | 61.0% | 2 / 0.50 m/s | — |
| [8](runs/team1_rescue_easy_err20_seed8_20261203_054352.json) | Pass | 197.9 s | 332.9 s | 0.59 m | 65.9% | 0 / 0.00 m/s | — |
| [9](runs/team1_rescue_easy_err20_seed9_20261203_060808.json) | Pass | 253.4 s | 388.2 s | 0.63 m | 61.0% | 2 / 0.72 m/s | — |

**10/10 pass.** Lap median **348.8 s**, mean 359.5 s (325.3–398.0 s); worst contact 1.17 m/s (a crash needs 2.0 m/s); landing 0.14–1.12 m from base (limit 3 m).

### Failures found by the validation sweeps

The first frozen version of this pass (hash `480ceb4d…`) passed seed 0 (381.7 s) and then
**crashed on seed 1** at 156.2 s: at the top of the survivor shaft it climbed at 34° and 2.9 m/s
into the LiDAR's blind cone (above 33° the props hide everything), met rock 1.26 m off, hit at
1.54 m/s and flipped ([result](runs/team1_rescue_easy_seed1_20261202_195650.json),
[progress](runs/team1_rescue_easy_seed1_20261202_195650_progress.jsonl), per-tick probe
`runs/diagnostics/seed1_blind_climb_flip.npz`). Climbs steeper than 25° are now held to 1.5 m/s,
and every run above was flown again on the fixed code. See
[the agent guide](docs/team1.md#third-pass-where-the-outbound-leg-loses-time-the-shaft-column-landing-2026-12-02),
item 9. That sweep's seed 0 pass ([result](runs/team1_rescue_easy_seed0_20261202_192924.json))
is kept as evidence but not counted.

The second sweep (hash `c5cce6de…`) passed standard seeds 0 and 1 and err20 seeds 0–3, then
**failed to rescue on standard seed 2**: odometry had drifted 9.3 m by the shaft top, the exact
hint sat in rock in the agent's frame, nothing reachable came within the 5 m search radius, and the
drone circled the shaft top for over 130 s (stopped at 310 s, partial progress
`runs/diagnostics/seed2_drifted_hint_no_rescue_progress.jsonl`). The agent now starts the search
after 30 s within 5 m + 2% of its odometry of the hint (item 10 of the guide), and all twenty runs
above were flown on that final code.

## Previous validated version (fallback, hash `1f35cf49…`, commit `f91c059`)

Kept as the fallback (local tag `team1-fallback-f91c059`); restore it with
`git checkout f91c059 -- agents/team1.py agents/flight_control.py`.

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
| Added target-coordinate error | 0 m, and 20 m (`--target-error 20`) |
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
| Fallback agent (`1f35cf49…`, commit `f91c059`), seeds 0–9 | Ten passes, mean lap 608.2 s. |
| Early second pass (`35b4b2e1…`), seeds 0–5 and seeds 1–2 at 20 m error | Eight passes, laps 330.1–508.1 s; worst contact 1.99 m/s (seed 4), just under the 2.0 m/s crash threshold. Results in [`runs/diagnostics/superseded/`](runs/diagnostics/README.md#superseded-evaluator-runs). |
| Intermediate (`c2b9190a…`), seeds 0–4 and seeds 0–3 at 20 m error | Nine passes, laps 340.5–386.4 s; worst contact 1.75 m/s (seed 3 shaft). Results in [`runs/diagnostics/superseded/`](runs/diagnostics/README.md#superseded-evaluator-runs). |
| First frozen third-pass version (`480ceb4d…`) | Seed 0 pass (381.7 s); **seed 1 crash** at 156.2 s (steep blind climb). Sweep stopped and the code fixed. |
| Second frozen version (`c5cce6de…`) | Seeds 0 and 1 pass (313.0 s, 320.8 s), seeds 0–3 at 20 m error pass; **seed 2 no rescue** (drift hid the exact hint). Sweep stopped and the code fixed. Results in [`runs/diagnostics/superseded/`](runs/diagnostics/README.md#superseded-evaluator-runs). |
| Final agent (`0adabf69…`) on this branch's `cavesim/` | 18 of 18 pass; superseded by the unmodified-simulator runs ([`runs/diagnostics/branch_sim/`](runs/diagnostics/branch_sim/)). |
| Final agent (`0adabf69…`), seeds 0–9 and seeds 0–9 at 20 m error, unmodified simulator | See the final tables above. |

The changes leading to the final version included:

1. Fitting PyBullet mesh and ray batches to the Mac build's limits, without removing geometry.
2. Handing entrance navigation over to the map at the public entrance.
3. Bounding ceiling-plane extrapolation so distant sloping rock does not invent a low roof.
4. Allowing slow descent when the ground is beyond the downward rangefinder's 12 m reach.
5. Using 3D recovery exclusions so a failed search does not hide a passage above it.
6. Searching nearby ground outside recorded camera coverage when odometry makes the hint insufficient.
7. Using scan matching and reacquired GPS on return and landing.
8. A 3 m PID look-ahead with a 2.5 m/s cap, and frontier scoring without a height penalty (2026-12-01).
9. Second pass: speed limits that ignore dust and the airframe, roof and leaning-wall brakes in the shaft, the blind column overhead, the 20 m hint search (2026-12-01).
10. Third pass: clearance-seeking paths, a closing brake, the shaft column over the open middle, landing by the corrected frame, the steep-climb cap, and a search start that allows for odometry drift (2026-12-02).
    Ablations and the failure analysis are in [the agent guide](docs/team1.md#third-pass-where-the-outbound-leg-loses-time-the-shaft-column-landing-2026-12-02).

Interrupted records are retained for diagnosis. They count as neither completed
successes nor completed failures. Some legacy records lack a `finished` field;
the archive index identifies that missing completion metadata explicitly.

## Tested source identity

All twenty final result files record the following SHA-256 values (computed with LF line
endings, so they are the same on Windows and macOS). They match the checked-in flight sources:

| File | SHA-256 |
| --- | --- |
| `agents/team1.py` | `0adabf692d9d17a718a71b64679d8513f118aa39bcd0c21c3ce624b35567ef50` |
| `agents/flight_control.py` | `045129cba08bbc9fdd6dda499860c9f0ad155e7ac66d8510ee8f76d9b3553eea` |

The fallback version's ten results (commit `f91c059`) record `agents/team1.py` as
`1f35cf4964b0765b68e764a6b87d2d9122818d5ab8a3c4b050901c06c1764086` and
`agents/flight_control.py` as `2bccf6e6e5f5172d96be3fb1541b77781c9f10cfa7519ebf3756a16a51f6c364`.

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
python -m agents.eval_rescue --seeds 0 1 2 3 4 5 6 7 8 9 --target-error 20
```

The final tables were flown with this branch's agents on the instructor's unmodified `cavesim/`
(this branch's `cavesim/` carries macOS mesh-chunking changes); to do the same:

```bash
git worktree add --detach ../stock-sim HEAD
cd ../stock-sim && git checkout origin/main -- cavesim   # origin = the instructor's repository
```

Runs are deterministic per seed: the same source and seed reproduce the same lap to the 0.1 s
(seed 0 of the first frozen version gave 381.7 s both under the probe and under the evaluator).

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

The final agent has been checked on seeds 0–9 with zero and with 20 m added target error, one
drone and LiDAR lite. Other maps and multi-drone runs remain unverified.

Remaining limitations of the final agent, from the runs above:

- The standard median lap is 320.6 s, above the 300 s target. The known slow spots are a ledge
  stall under a low roof (seed 0), a return along the outbound trail when the map route is costlier,
  and a late turn for home: the agent turns home on a survivor detection within 2 m, while the
  simulator counts the rescue at 3 m (standard seed 2: rescue at 220.1 s, home turn at 260–270 s).
  See "Known remaining delays" in [the agent guide](docs/team1.md).
- With a 20 m hint error the laps are about 30 s longer (median 348.8 s); the slowest searches
  (seeds 3, 4, 7, 9) reach the survivor 252–261 s in.
- Laps are chaotic: one run per seed, and a tiny change anywhere moves later laps by tens of seconds
  (the same code on this branch's `cavesim/` gave laps up to 46.9 s apart on 6 of 18 runs, all passing).
- The drift-aware search assumes odometry drifts about 2% of the distance flown, as measured on
  these seeds; much larger drift would delay the search start.

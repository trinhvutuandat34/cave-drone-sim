# Diagnostic runs (2026-12-01)

Per-tick logs behind the failure analysis in [`docs/team1.md`](../../docs/team1.md), section
"Second pass". `probe.py` flies `agents.team1` headless and records, every 0.1 s, the true speed,
each speed limiter's output, and how far ahead the PID aim point sits and what stopped it
(`COLUMNS` and `STOPS` in the script). It reads the drone's true state for analysis; the agent does not.

```bash
python runs/diagnostics/probe.py 6 out.npz                     # fly seed 6
python runs/diagnostics/probe.py 0 out.npz --target-error 20   # with the 20 m hint error
python runs/diagnostics/probe.py --summary runs/diagnostics/seed1_err20_aim_point.npz
```

The archived runs were flown by intermediate versions of the agent while it was being fixed. Each
`.log` has a progress line every 50 s (true position, search state, target, goal) and the score at
the end; the seed 6 logs also list the frontier candidates chosen in the shaft (`C` lines).

| Run | Code | Outcome | What it shows |
| --- | --- | --- | --- |
| `seed0_err20_before_search_fix` | column over the drone, no course margin, no search fix | no rescue, landed at 721 s | Hint 17 m above the survivor, inside rock: the search never starts, the drone hovers 10 m above the survivor (out of the 6 m detector range) until it gives up at 590 s |
| `seed0_err20_after_search_fix` | + search within the hint's error, nearest floor first | rescue 242.7 s, lap 397.6 s | same seed after the fix |
| `seed1_err20_aim_point` | as the first row | rescue 226.8 s, lap 379.7 s | `--summary`: the course check stopped the aim point for 70 s of the outbound, at 1.15 m/s against 2.63 m/s when it is free |
| `seed6_shaft_out_of_course` | + one cell of course margin, column not capped | out of course at 269 s | climbing the blind column past the survivor's level to the roof, drawn into a crack there |
| `seed6_trail_back_into_cave` | + column capped below the roof and the survivor's level | lap 468.9 s | at 404 s, 8 m from base, the breadcrumb fallback turns the drone 50 m back into the cave |
| `seed0_ceiling_suction_hit` | + trail fix, search fix | lap 388 s, hit 1.75 m/s | `hits`/`last_hit` columns: at 87–88 s the roof estimate flickers to "none", a climb starts and ceiling suction pulls the drone into the roof at 1.75 m/s while its climb command is zero |
| `seed4_shaft_wall_scrape` | + mapped roof in the climb cap | lap 354.8 s, hit 1.56 m/s | 167–173 s: the drone scrapes the shaft wall at zero clearance, faster than commanded; the airframe filter was also dropping that rock from the side cap and wall push |
| `seed0_turbulence_wall_hit` | + airframe filter limited to the forward cone | lap 332.2 s, hit 1.34 m/s | 139 s, shaft climb: the side cap held 1.2–1.4 m/s at 0.05 m clearance and wall turbulence took the drone to 1.89 m/s, past its command, into the wall |
| `seed4_roof_suction_hover` | as the row above | lap 448.4 s, hits 1.28 and 1.38 m/s | 43.9 s: hovering at zero command under a roof 0.5 m up, suction pulls the drone into it at 1.28 m/s; 190 s: a side-wall hit at zero clearance |
| `seed3_leaning_shaft_wall` | + side-cap floor 0.6 m/s, suction descent | lap 340.6 s, hit 1.75 m/s | 149–150 s: climb cap 1.5 m/s with no roof found while the nearest return falls 1.17 → 0.51 m (the wall leaning over the climb); true speed 2.15 m/s against a 0.9 m/s command, hit at 1.75 m/s |

## Third pass (2026-12-02)

Behind section "Third pass" of [`docs/team1.md`](../../docs/team1.md). The probe now also logs the
current goal (`gx`, `gy`, `gz`) and takes `--variant <file>` to fly an edited copy of the agent.
`phases.py` splits each lap into the phases tabled there; `landing.py` is the landing harness
(fly to the first entrance waypoint, turn home, land with the agent's own code).

```bash
python runs/diagnostics/phases.py runs/diagnostics/seed*_before_third_pass.npz runs/diagnostics/seed*_with_shaft_column.npz
python runs/diagnostics/landing.py agents/team1.py 0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15
```

| Run | Code | Lap | What it shows |
| --- | --- | ---: | --- |
| `seed0_before_third_pass` | intermediate version before the shaft column and landing changes (its seed 0 track already differs from the final one at 14 s) | 324.4 s | outbound 189.7 s / 457 m against 128.0 s / 355 m back; shaft climb 35.2 s along the east wall |
| `seed3_before_third_pass` | as the final code without the shaft column and landing changes | 327.1 s | identical to the final code up to the shaft; shaft climb 30.0 s |
| `seed0_no_shaft_column_control` | the final code with the shaft column over the drone instead of the roomiest spot | 375.0 s | identical to `seed0_with_shaft_column` up to the shaft bottom; shaft climb 38.1 s against 20.2 s, rescue 240.0 s against 212.7 s |
| `seed0_momentum_rejected`, `seed3_momentum_rejected` | + momentum term in the frontier score | 333.1 s, 329.4 s | outbound paths 23–43 m longer; the seed 0 reversal at 28 s still happens |
| `seed0_with_shaft_column`, `seed3_with_shaft_column` | the first frozen version (`480ceb4d…`, same code; only comments and the module docstring differ), before the steep-climb cap | 381.7 s, 312.6 s | shaft climbs 20.2 s and 17.8 s; seed 0: 45–56 s stalled under a 1.1 m roof below a ledge frontier, return 151 s along its own outbound trail, landing bounced for 12 s and ended 1.6 m from base |
| `seed1_blind_climb_flip` | the first frozen version (`480ceb4d…`) | crashed at 156.2 s | 136–156 s: the goal switches at the shaft top, the path drops 10 m and climbs again at 34° and 2.9 m/s into the LiDAR's blind cone; rock shows 1.26 m off, hit at 1.54 m/s, flipped. Fixed by holding steep climbs to 1.5 m/s |
| `seed2_drifted_hint_no_rescue_progress.jsonl` | the second frozen version (`c5cce6de…`), standard seed 2 | no rescue, stopped at 310 s | Progress rows only (the sweep was stopped, so no result file). Odometry drift 9.3 m by the shaft top put the exact hint in rock; nothing reachable came within the 5 m search radius and the drone circled the shaft top from 196 s. Fixed by the drift-aware search trigger (`0adabf69…`) |
| `branch_sim/` | the final version (`0adabf69…`) on this branch's `cavesim/` (macOS mesh chunking) | 18 of 18 passed (standard seeds 0–9, 20 m error seeds 0, 1, 4–9) | Result files only. Flown before the validation moved to the unmodified simulator; 12 of 18 laps match it to the 0.1 s, the others differ by 1.4–46.9 s |
| `landing_before.log` | landing spot from GPS, hand-over at 0.3 m | — | seeds 0–7: final 0.40–1.90 m from base |
| `landing_kept.log` | landing spot from the corrected frame, hand-over in a lull (the final landing code) | — | seeds 0–15: final 0.21–2.24 m, median 0.41 m |
| `landing_floor_only_rejected.log`, `landing_15cm_rejected.log` | hand-over only on the floor / within 0.15 m | — | slower and further from base on the same seeds |

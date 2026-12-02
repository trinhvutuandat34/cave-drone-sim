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

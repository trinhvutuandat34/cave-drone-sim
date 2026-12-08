# Team1 test history

Every test run we have, successes and failures, in one place. Built 2026-12-08 by `build_history.py`.
Rule: a run is never deleted or left out because it failed. After each sweep run

```
python team1_wip/history/build_history.py
```

(conda env `cave-drone`). It is idempotent: it rescans everything, rewrites the CSVs (run rows and `versions.csv`) and copies new raw files.

## What is recorded

| file | content |
|---|---|
| `evaluator_runs.csv` | every evaluator run (`agents.eval_rescue`, cavesim): std / `--target-error 20` / PID, seeds 0-13. One row per distinct result file, plus a row for each progress file whose run never wrote a result (`fail: aborted, no result file`) and for a run still in progress (`running`). Columns: outcome, success, lap, rescue time, crash cause, contacts, worst hit, landing distance from the start, last battery, agent hash, where the copies were found. |
| `versions.csv` | every `team1.py` version, rejected ones included: hash, what it is, verdict and reason, where its code is saved (`team1_wip/<name>_<hash>/team1.py`), and how many evaluator / telemetry runs it has. Written from the `VERSIONS` table in `build_history.py`; the same `label` and `verdict` are copied onto every run row in the two run CSVs. The build prints any hash found in a run but missing from the table, so a new version cannot be left out silently. Switch-level verdicts (ROOF_MEM, Z_COST, WALL_BRAKE ...) are in `../REPORT.md` "Changes tested". |
| `telemetry_runs.csv` | every `telem.py` flight (screening and diagnosis of one change on one seed), from `team1_wip/*.npz`: seed, hint error, overrides (`ROOF_TEMP=10.0`), agent hashes, outcome. `stopped early (T_END)` is a deliberate cut, not a failure of the agent. |
| `other_npz.csv` | npz files that are recordings (`rec_*`, `prof_*`, ...), not flights. |
| `pytest_*.log`, `pytest_*.xml`, `pytest_results.csv` | the unit-test suite (`python -m pytest tests`, 72 tests), one saved log + JUnit XML per run, one CSV row per test per run. First run 2026-12-08 12:32 on HEAD `322c361` with `agents/` and `tests/` unmodified: 70 passed, 2 failed (`test_rescue_sensor_and_planning_contract`: `icp` no longer exists, the SLAM replaced it; `test_steep_climb_is_held_to_climb_speed`: `blind_climb` became an instance method). Both are `tests/test_team1_rescue.py`, last changed at 7d87055, before the SLAM agent. They are stale tests, not flight results. Second run 12:41 after the tests were updated to the SLAM agent (`icp` check replaced by `test_slam_scan_match_recovers_the_pose`, `blind_climb` called on an instance, stubs match the new `integrate`/`mark_searched` signatures): 73 passed, 0 failed. |
| `runs/` | raw result and progress files that existed only in scratchpad repo copies (temp folders that a cleanup can delete). Files already in `../../runs/` are not copied again. |

Outcomes: `success` = the evaluator's `success: true` (reached the survivor, then landed within 3 m of base).
Everything starting with `fail:` is a run that did not do that, with the crash cause where there is one.
`success` is only the minimum bar; the safety gates S1-S6 in `../ACCEPTANCE.md` are separate.

## Where the raw data lives

- `../../runs/`: the tracked archive (baseline 7d87055 validation, PID runs, the November sessions).
- `runs/` here: everything found only in scratchpad repo copies (SLAM validations `val_seen`, `val_rt`, `val_rb`,
  `val_land`, screening copies, the stock-sim copy with early failed runs).
- `../*.npz`: telemetry of the screening flights (large, 100+ MB, not committed).
- `../*.log`, `../*.err`: stdout/stderr of the jobs that produced them (not committed).

## Hashes

The evaluator result stores the raw-byte sha256 of `agents/team1.py` (CRLF checkout). `telem.py` stores the
LF-normalised sha256, which NOTES.md quotes. The same agent therefore shows two different prefixes, one per CSV. The
SLAM helper file is not hashed in the evaluator result; the `team1.py` hash identifies the version.
`label` and `verdict` come from `VERSIONS` in `build_history.py`; evaluator rows with no hash (44: PID, manual and fast-agent runs) are not `team1.py` versions. Add a `VERSIONS` line whenever a new version is built, and copy its `team1.py` to `team1_wip/<name>_<hash>/` (scratchpad worktrees live in Temp and get cleaned up). Code of the 2026-11-05 and 2026-12-01/02 working copies and of the overwritten lookahead candidate `24534741` was never saved; their runs are kept.

# Working on this repo

Follow `.agents/skills/karpathy-guidelines/SKILL.md` on every code change. In this project it means:

## 1. Think before coding
- Read the latest section of `team1_wip/NOTES.md` and `team1_wip/ACCEPTANCE.md` before touching the agent.
- State assumptions and the hypothesis (what should change, on which seeds) before any run. Ask when unclear.

## 2. Simplicity first
- One change at a time. A new behaviour goes in as one `# trial:` constant in `agents/team1.py`, default off,
  like the existing switches. No new helper files unless needed; helpers are named `team1_*`.

## 3. Surgical changes
- `agents/team1.py` is the installed, validated agent (bf7a1d79 = 273e7238 with the helper import renamed,
  ACCEPTANCE sections 12-13). Any edit voids its validation. Try changes in a scratchpad worktree, never in this
  checkout. The submission is `agents/team1.py` plus `agents/team1_*.py`: import no other agents/ module.
- `cavesim/` and `maps/` belong to the instructor. Validation runs on the stock simulator
  (`git checkout origin/main -- cavesim` in the worktree).
- Push only to remote `fork`, never `origin`. Commit and push only with the user's OK.

## 4. Goal-driven execution
- Fix the pass rule before the first run (NOTES "rule fixed before any run"). Success = the gates in
  `team1_wip/ACCEPTANCE.md`, checked with `team1_wip/gates.py <runs dir> <hash>`, not a single good lap.
- Python: `C:\Users\user\miniforge3\envs\cave-drone\python.exe` (the PATH python has no numpy).
  Tests: `python -m pytest tests`. At most 2 simulations at once.
- Every version, rejected ones too, goes in the ledger: a `VERSIONS` line in
  `team1_wip/history/build_history.py`, its code in `team1_wip/<name>_<hash>/team1.py`, then run
  `build_history.py`.

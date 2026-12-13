"""Rebuild the team1 test history: every evaluator run and every telem.py run found on disk, successes and failures.

python team1_wip/history/build_history.py [--dry]

Writes next to this file:
  evaluator_runs.csv   one row per distinct evaluator result (or progress-only file = aborted run), all repos
  telemetry_runs.csv   one row per telem.py npz (screening / diagnosis flights) with its own score
  other_npz.csv        npz files that are recordings, not flights (rec_*, prof_*, ...)
  pytest_results.csv   one row per test per saved pytest run (pytest_<ts>.xml / .log next to this file; save a new pair with
                       python -m pytest tests -rA -p no:cacheprovider --junitxml=team1_wip/history/pytest_<ts>.xml)
  runs/                raw result + progress files that exist nowhere else in the repo (copied from scratchpad repo
                       copies, which are temp folders); files already in runs/ are not copied again
Idempotent: run it after every sweep. Nothing is ever deleted, failed runs stay in.
Hash columns: evaluator results hold raw-byte sha256 of agents/team1.py (CRLF checkout), telemetry holds the LF sha256
(NOTES.md uses the LF one), so the same agent shows two different prefixes.
"""
import ast
import csv
import glob
import hashlib
import json
import re
import shutil
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
TEMP = Path.home() / "AppData/Local/Temp/claude"
DRY = "--dry" in sys.argv

# Every team1.py version NOTES.md names: hash prefix -> (what it is, verdict). Rejected versions stay in, with the reason.
# Hash = LF sha256 of agents/team1.py (equals the evaluator's raw hash for the LF worktrees). Switch-level verdicts
# (ROOF_MEM, Z_COST, WALL_BRAKE ...) are in REPORT.md "Changes tested"; runs of a switch carry it in `overrides`.
# Add a line here whenever a new version is built; the code copy is team1_wip/<name>_<hash>/team1.py.
VERSIONS = {
    "0adabf69": ("7d87055 baseline, no SLAM", "VALIDATED 20/20, fallback only (SLAM is required)"),
    "24534741": ("lookahead + KP 1.4 candidate, no SLAM (12-04)", "REJECTED laps +15..24 s; code overwritten 12-08, not recoverable"),
    "85970b00": ("ctrl: controller-trial dev copy (lookahead, KP, trials A-E), no SLAM", "REJECTED, see REPORT Changes tested"),
    "056414a1": ("7d87055 + trial switches incl. SAFE_CLIMB, no SLAM", "REJECTED 12-07 03:05, mean +28.4 s vs 7d87055"),
    "ad981424": ("SLAM only, trial switches off (q1)", "FAILED SCREENING 12-04 22:15 (s2 shaft hit 1.32); base of the roof-switch screenings"),
    "86349a64": ("q2 = q1 + ROOF_SEEN switch, off", "BASE of the ROOF_SEEN screening"),
    "be24f4e1": ("SLAM + ROOF_SEEN (val_seen)", "REJECTED 12-05 06:11: 24/24 but S1 1.36, 13 in-flight contacts, S4 2.28 m; still REJECTED 12-10 (S1 1.36 over 1.34, S2 13 in-flight, S5 std landing median 0.90)"),
    "32cd5963": ("q3 = ROOF_SEEN + LAND_HOLD switch", "REJECTED with its ROOF_SEEN base; LAND_HOLD validated on 7d87055 instead"),
    "c4abd417": ("7d87055 + LAND_HOLD=0.5, no SLAM (val_land)", "REJECTED as upgrade 12-07 01:15: hard gates pass, no gain"),
    "d61e8873": ("SLAM + ROOF_BLOCK + LAND_HOLD", "NOT PROMOTED 12-08 12:25 (S1 std 8 hit 1.24 over 1.2); RE-JUDGED 12-10: passes every hard gate under S1 = 1.34 (ACCEPTANCE section 10), std median 324.8 s, e20 349.2 s, in-flight 6 in 4 runs, touchdown 17 (p 0.62); per-seed flag std s0 +43.6 s"),
    "de615b40": ("d61e8873 + ROOF_TEMP switch, off (rb2)", "BASE of the ROOF_TEMP screening; ROOF_TEMP=10 rejected via 7dcfadbe"),
    "7dcfadbe": ("SLAM + ROOF_TEMP=10", "REJECTED 12-08 03:06: no lap gain, fails S1, S3, S4, S6; RE-JUDGED 12-10 under S1 = 1.34 (and S3 test, S4 3.0 m): still REJECTED, S6 e20 s7 battery 0.54"),
    "d3364ebd": ("7dcfadbe + LAND_TOUCH switch, off (lt)", "REJECTED 12-07 22:45 in landing screening"),
    "7f5056e8": ("7dcfadbe with LAND_TOUCH=5 as default (val_lt)", "NEVER RUN: prepared for a pass, LAND_TOUCH rejected"),
    "a4c3ca22": ("7dcfadbe + LAND_PUSH switch, off (lp)", "REJECTED 12-08 03:26 in landing screening"),
    "3652d7e5": ("d61e8873 + WALL_BRAKE / LEAN_FREE / SEARCH_FACE switches, off (wf)", "BASE; the three passed screening, combined 68b8ab27 rejected"),
    "3b9d7d28": ("wf + AIM_INTERP / COMMIT_M / TRAVEL_W switches, off (sm)", "BASE; all three switches FAILED screening"),
    "51cd4354": ("sm + LAND_LULL switch, off (ll)", "REJECTED 12-08 19:45 in landing screening"),
    "68b8ab27": ("d61e8873 + WALL_BRAKE=1.5 + LEAN_FREE + SEARCH_FACE (val_cf)", "REJECTED 12-09 07:40: 24/24, S1 e20 s8 hit 1.35, no lap effect; still fails S1 = 1.34 (12-10)"),
    "cfeb459b": ("d61e8873 + LEAN_FREE + SEARCH_FACE, WALL_BRAKE off (val_lfsf)", "ACCEPTED 12-09 19:48 as the final SLAM agent: 24/24, all hard gates pass once S3 is a significance test (18 vs 17, p 0.50; was NOT PROMOTED 16:55 on the old <= 17); the safe baseline from 12-10 (user, ACCEPTANCE section 11); agents/team1.py until 12-12, replaced by 273e7238 (ACCEPTANCE section 12), stays the safe reference"),
    "644d1c11": ("cfeb459b + CLIMB_KEEP=4 (no frontier back down mid-climb; scr_ck)", "REJECTED at screening 12-09 18:05: mean +2.7 s, in-flight 3 vs 2 (goal drops gone)"),
    "da2bd6ba": ("cfeb459b + LAND_SOFT switch (tapered sink, gap hand-over; with LAND_LULL=99; soft_da2bd6ba)", "REJECTED at landing bench 12-09 18:43: touchdown hits 11 / 10 at LAND_SOFT 0.10 / 0.06 (rule <= 7; old 11)"),
    "fa0cf9bb": ("da2bd6ba + LAND_TOUCH switch (sink on, hand over when the floor is ~0.1-0.2 s away; with LAND_LULL=99; touch_fa0cf9bb)", "REJECTED at landing bench 12-09 19:08: touchdown hits 9 / 10 at LAND_TOUCH 0.1 / 0.2 (rule <= 7; old 11)"),
    "840a8145": ("fa0cf9bb + LAND_DAMP switch (x speed damping in the last metre; with LAND_LULL=99 LAND_TOUCH=0.1; damp_840a8145)", "REJECTED at landing bench 12-09 19:22: touchdown hits 12 / 14 at LAND_DAMP 2.0 / 3.0 (rule <= 7); sideways brake unstable"),
    "a9622814": ("fa0cf9bb + LAND_DAMPZ switch (x vertical damping only in the last metre; with LAND_LULL=99 LAND_TOUCH=0.1; dampz_a9622814)", "REJECTED at landing bench 12-09 19:34: touchdown hits 12 / 8 at LAND_DAMPZ 2.0 / 3.0 (rule <= 7), median 0.49 / 0.42 (rule <= 0.41)"),
    "eb7203a3": ("cfeb459b + FLOOR_GUARD switch (planner cost on flown/assumed cells under an unmeasured roof near the floor; default off; fg_eb7203a3)", "REJECTED at screening 12-09 21:20 with AIM_INTERP=True FLOOR_GUARD=3.5 (ag_*): mean lap +12.9 s (rule <= +10; e20 s1 +60.5), in-flight 1 vs 2, none off course, outbound command steps -16%; each switch alone also loses 68-90 s on e20 s1, mostly a larger shaft dip (NOTES 22:20)"),
    "cb4e87a8": ("eb7203a3 with AIM_INTERP = True, FLOOR_GUARD = 3.5 as defaults (the screened setting; val_ag_cb4e87a8), built 12-09 20:12 for a 24-run validation", "NEVER RUN: the screening of the same setting (eb7203a3 with overrides) failed 12-09 21:20 before the validation started; code saved 12-13 from scratchpad val_ag"),
    "bcebd33f": ("944818d4 + ROOM2 switch, uncapped (explore paths pay ROOM2 per m of rock clearance under 2 m, on top of the 1.5 m term; homeward paths unchanged; default off; rm_bcebd33f)", "SUPERSEDED 12-10 14:05 before any run by 957f7282: uncapped, the term made 1-2 m slots 40-55% dearer against wide dead ends beside them (x 120)"),
    "957f7282": ("944818d4 + ROOM2 switch (explore paths pay ROOM2 per m of rock clearance under 2 m, at most 0.5 m, on top of the 1.5 m term; homeward paths unchanged; default off; rm_957f7282; 2a7151ad was the same code with an earlier comment, never run)", "REJECTED at screening 12-10 16:30 with ROOM2=2.0 (rm_*, std 3/2/8, e20 6; s9 and e20 s9 stopped once FAIL was certain; rule NOTES 14:00): std 8 in-flight hit 1.39 m/s (S1 1.34), mean lap +7.3 s vs 944818d4, start slot 13.1 vs 14.0 s (rule: 1.5 s under), NOTES 16:30"),
    "267973de": ("d1d5d204 (944818d4 + HINT_BAND switch) + SEARCH_NEAR switch (with a hint error, 30 s within error + detector range of the hint also starts the search, the 30 s clock exact hints already had; identical until then; default off; sn_267973de; 2e8c2665 was the same code with an earlier comment, never run)", "SCREEN PASS 12-10 15:49 with HINT_BAND=True SEARCH_NEAR=True on e20 s8 (sn_e20_s8, rule NOTES 14:56): lap 356.0 vs hb_e20_s8 528.0 and 944818d4 418.1, search from t 223.3 (hb 389.8), identical to hb until then, in-flight 0, landing 0.31 m; SEARCH_NEAR joins the final candidate, NOTES 15:49"),
    "bf7a1d79": ("273e7238 with its helper import renamed: agents.flight_control -> agents.team1_flight_control (same file content, 045129cb), for the course rule that submitted helpers carry the team1_ prefix; only line 32 differs; sub_bf7a1d79", "INSTALLED as agents/team1.py 12-14 (user: 'Yes, rename and rerun'; ACCEPTANCE section 13). REVALIDATED 12-14 04:46 in a clean copy of origin/main plus agents/team1*.py and eval_rescue.py (scratchpad clean_submit, 24 runs std 0-13 + e20 0-9): all 24 flights identical to 273e7238's val_lat runs (score, true and odom trails, every progress row; sub_bf7a1d79/cmp_same.py), gates.py: no hard-gate failure, same numbers as 273e7238; NOTES 12-14"),
    "273e7238": ("264ebef8 + LAT_R = 5.0, LAT_LIFT = 2.5 on by default, FLOWN_UP/LAT course code moved into TeamAgent.flown_course (same behaviour as 7bc8b475 with LAT_R=5.0, without SHORTCUT; self-check test_lat.py; fin_273e7238)", "INSTALLED as agents/team1.py 12-12 00:30 (user: 'Yes, install it'; ACCEPTANCE section 12); file replaced 12-14 by bf7a1d79, the same agent with the helper import renamed (ACCEPTANCE section 13). VALIDATED 12-11 23:35, PASSES EVERY GATE (scratchpad val_lat, 24 runs std 0-13 + e20 0-9, stock cavesim): 24/24 rescued and returned; S1 worst 0.89 m/s; S2 2 in-flight in 2 runs; S3 15 vs 17 p 0.883; S4 max 1.71 m; S5 0.40 / 0.56; battery min 0.65; std 0-9 median 318.2, e20 318.8, 24-run median 318.2 (944818d4 316.4, cfeb459b 331.8); paired mean -9.5 s vs 944818d4 (median +0.9, p 0.24), -18.6 s vs cfeb459b (p < 0.0001), -8.5 s vs 264ebef8 (p 0.030); B2 True, A/B1 False; NOTES 12-11 23:35"),
    "7bc8b475": ("b6228a38 (264ebef8 + SHORTCUT switch) + LAT_R switch (air beside a FLOWN_UP column, from LAT_LIFT 2.5 m over its flown top, counts as course within a LAT_R box: same layer, known free, measured floor within 30 m; default off; lat_7bc8b475)", "SCREEN PASSED 12-11 17:40 with LAT_R=5.0 under the audit rule corrected 16:50 (fails the rule as first written: 2 path points in added cells failed the referee ray test, both in rock behind a tunnel ceiling, none off-course air); lat_* std 4/1/9, e20 1/8/0 vs rc_* (264ebef8): mean lap -10.9 s (324.3, 299.9, 306.7, 345.1, 307.4, 316.0), in-flight 0 vs 2, worst 0.84, shaft dips >= 3 m on 1 of 6 laps vs 3; first pair lost to a PC crash 12:35 and rerun; behaviour carried into final candidate 273e7238 (NOTES 12-11 16:40, 16:50, 17:40)"),
    "b6228a38": ("264ebef8 + SHORTCUT switch (explore routes string-pulled into straight runs up to 12 m, never dearer, nearer rock or under a lower roof than the grid route; default off; sp_b6228a38)", "REJECTED at screening 12-11 12:30 with SHORTCUT=True after 2 of 6 runs (sp_s4 330.7 vs 342.8, sp_e20_s1 435.3 vs 351.5 with 6 in-flight contacts in a roof pocket at x 54; rule NOTES 11:00: in-flight <= base total 2, mean lap <= 0, step and zflip cut >= 20%; got in-flight 6, +35.8 s, -21% / -10%, reversals +128%), NOTES 12:30"),
    "264ebef8": ("da0b9792 with ROOF_CONFIRM = True as default (only that line differs; val_fin_264ebef8)", "VALIDATION STOPPED BY USER 12-11 07:44 at 21 of 24 runs (scratchpad val_rc; std 11-13 missing), NOT ADOPTED: S1 FAIL e20 s6 touchdown 1.37 m/s; S2 5 in-flight in 5 runs; S3 17 vs 17 p 0.607 (passes; 'fail' in the first entry was a misreading); A/B1/B2 False; 21/21 rescued and landed; same-seed mean lap vs fa3ce59f -9.3 s, vs 944818d4 -0.9 s (in-flight 5 vs 13), vs cfeb459b -9.7 s; std 0-9 median 330.8, e20 335.6; gains on false-roof seeds, losses on std s0/s3/s6; baselines unchanged, NOTES 12-11 07:47"),
    "da0b9792": ("fa3ce59f + ROOF_CONFIRM switch (ROOF_BLOCK counts a tick only when the map's roof over us, first rock cell up to 4 m, is within 1 m over the roof gap; default off = fa3ce59f behaviour; rc_da0b9792)", "SCREEN PASSED 12-11 03:03 with ROOF_CONFIRM=True (rc_*, std 1/4/9, e20 1/0/8, rule NOTES 12-11 01:42): mean lap -24.7 s vs fa3ce59f, shaft 62.2 vs 87.4 s on firing seeds, in-flight 2 vs 2, worst 0.72; validated as 264ebef8 (NOTES 12-11 03:05)"),
    "fa3ce59f": ("944818d4 + MAP_BRAKE 2.0 + SEARCH_NEAR = True (final candidate without ROOM2; val_fin_fa3ce59f)", "VALIDATED 12-11 00:45, NOT ADOPTED (scratchpad val_mh, 24 runs: std 0-13, e20 0-9, judge gates.py; first launch 12-10 16:31 lost to a power-off at 16:47, relaunched 18:44): S1-S6 pass (worst 1.27 m/s, S2 7 in-flight in 6 runs, S3 11 vs 17 p 0.993, battery min 0.58); performance A/B1/B2 False; per-seed checks std s1/s4/s9 and e20 s1 over +35 s vs 7d87055, all in the shaft; 24-run median 328.6 vs 944818d4 316.4 (mean +7.4 s) and cfeb459b 331.8 (mean -1.7 s), in-flight 8 vs 13 / 5; baselines unchanged, NOTES 12-11 00:45"),
    "882f71fc": ("fa3ce59f + ROOM2 = 2.0 (final candidate if the ROOM2 screen passes; fin_882f71fc)", "SUPERSEDED 12-10 16:30 unrun: ROOM2 failed its screen (957f7282)"),
    "8dee50c0": ("944818d4 + MAP_BRAKE 2.0 + HINT_BAND = True (the planned final validation build, scratchpad val_mh; mh_8dee50c0)", "SUPERSEDED 12-10 15:19 before any run: HINT_BAND failed its screen (d1d5d204); the final candidate became 944818d4 + MAP_BRAKE 2.0 + SEARCH_NEAR (+ ROOM2 if its screen passes)"),
    "eea1465a": ("8dee50c0 (944818d4 + MAP_BRAKE 2.0 + HINT_BAND) + BLIND_OPEN switch (lift the blind-climb cap to sqrt(3 (d - 1.5)) where a 30 deg cone is observed free for d m; default off; bo_eea1465a)", "REJECTED offline 12-10 13:20 before any sim run: in 934 capped climb ticks with a map-open 3 m cone, the true free run was < 1.5 m on 0.9% (min 0.50 m), 1-3 a lap, each a contact over S1 at the lifted speed (bo_truth.py, NOTES 13:20)"),
    "d1d5d204": ("944818d4 + HINT_BAND switch (height given back counts from the band the documented hint error allows, |z - hint z| <= error, instead of trust 0 at 20 m; identical at error 0; default off; hb_d1d5d204)", "REJECTED at screening 12-10 15:19 with HINT_BAND=True (hb_*, e20 0/2/3/8/9; s7 stopped once FAIL was certain; rule NOTES 12:22): mean lap +16.0 s vs 944818d4 (rule <= 0; s0 -58.6, s2 -31.8, s3 +17.9, s8 +109.9 = search-trigger gap, s9 +42.8), in-flight 0 vs 7, NOTES 15:19"),
    "cd72559c": ("944818d4 + MAP_BRAKE switch (in a climb > 25 deg, brake for known rock in a 20 deg cone along the command, 1 m/s^2 to 0.5 m short; default off; mb_cd72559c)", "SCREEN PASS 12-10 13:37 with MAP_BRAKE=2.0 (mb_*, e20 0/8/5/7, std 3/7; rule NOTES 12:10): mean lap -27.8 s vs 944818d4 (slow seeds -37..-103, ordinary +18/+52), in-flight 1 (1.27 m/s) vs 11, NOTES 13:37"),
    "944818d4": ("1493ffb1 with FLOWN_UP = True (val_fu_944818d4)", "ACCEPTED BY EXCEPTION 12-10 (user, ACCEPTANCE section 11) as the fastest baseline: 24/24, median 316.3 s over the 20 (std 310.1, e20 329.7, unseen 318.8), but fails S1 (e20 s8 hit 1.38 m/s in a low pocket near the shaft floor) and S2 (13 in-flight contacts in 8 runs); validation verdict alone was REJECTED 09:05 (NOTES 2026-12-10 09:05)"),
    "1493ffb1": ("cfeb459b + FLOWN_UP switch (cells straight over a flown cell count as course in rescue planning; default off; fu_1493ffb1)", "SCREEN PASS 12-09 23:42 with FLOWN_UP=True (fu_*, 6 runs): mean lap -28.8 s vs cfeb459b, shaft box 35.7 vs 60.4 s, in-flight 1 (0.60 m/s), NOTES 23:45"),
    "641295de": ("not named in NOTES: scratchpad stock_slam copy", "UNNAMED early copy"),
    "1f35cf49": ("not named in NOTES: scratchpad stock-sim copy", "UNNAMED early copy, its failed runs are in evaluator_runs.csv"),
}
# Older evaluator runs (raw hash, nothing in NOTES.md): matched to git by hashing every committed agents/team1.py, or
# dated from the run files. No commit holds these working copies, so their code is gone; the runs stay in the CSV.
VERSIONS.update({h: ("b469a98 first committed team1 agent (2026-11-05)", "OLD, superseded") for h in ("f0294a0f", "fa6a474a")})
VERSIONS.update({h: ("2026-11-05 session: uncommitted working copy of team1.py", "OLD, superseded; code not saved")
                 for h in ("232d1b65", "2ad76af2", "5033c18d", "52bf626f", "60198803", "737dec5d", "8903697e", "8c2c5c3e",
                           "9e6f01a3", "a4261184", "b0548507", "b93831b1", "c6e80488", "de932e23", "e19fda47")})
VERSIONS.update({h: ("2026-12-01/02 tuning: uncommitted working copy of team1.py, before 7d87055", "OLD, superseded; code not saved")
                 for h in ("35b4b2e1", "c2b9190a", "480ceb4d", "c5cce6de")})
NONE = ("", "")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def run_dirs():
    dirs = [REPO / "runs"]
    dirs += [Path(p) for p in glob.glob(str(TEMP / "*/*/scratchpad/*/runs"))]
    dirs += [Path(p) for p in glob.glob(str(TEMP / "*/*/scratchpad/runs"))]
    dirs += [Path(p) for p in glob.glob(str(HERE / "runs"))]
    # progress files of partial / branched runs kept outside any runs/ folder
    dirs += [Path(p) for p in glob.glob(str(TEMP / "*/*/scratchpad/partial"))]
    dirs += [Path(p) for p in glob.glob(str(REPO.parent / "cave-drone-sim-handoff/branch_sim_progress"))]
    return [d for d in dirs if d.is_dir()]


def outcome(s, finished):
    if s.get("success"):
        return "success"
    for k, what in (("crashed", "crashed"), ("out_of_course", "out of course"), ("battery_dead", "battery dead")):
        if s.get(k):
            return f"fail: {what} {s.get('crash_cause') or ''}".strip()
    return "fail: no lap (no rescue or not home)" if finished else "fail: unfinished"


def last_progress(pf):
    last = None
    if pf and Path(pf).exists():
        for line in open(pf, encoding="utf-8", errors="replace"):
            last = line
    try:
        return json.loads(last) if last else None
    except ValueError:
        return None


def evaluator_rows():
    seen = {}                                       # content sha -> row
    for d in run_dirs():
        for f in sorted(d.rglob("*")):
            if f.suffix not in (".json", ".jsonl") or not f.name.startswith(("team1_", "manual_")):
                continue
            if f.suffix == ".jsonl" and not f.name.endswith("_progress.jsonl"):
                continue
            h = sha(f)
            row = seen.setdefault(h, dict(path=f, hash=h, where=[]))
            row["where"].append(str(f.parent).replace(str(Path.home()), "~"))
    results, orphans = {}, {}
    for h, row in seen.items():
        f = row["path"]
        if f.name.endswith("_progress.jsonl"):
            orphans[h] = row
            continue
        try:
            r = json.load(open(f, encoding="utf-8"))
        except ValueError:
            continue
        if not isinstance(r, dict) or not isinstance(r.get("score"), dict) or "true" not in r:
            continue
        row["r"] = r
        results[h] = row
    # attach progress files (same stem, byte-identical copy anywhere) and find progress with no result
    prog_by_name = {}
    for h, row in orphans.items():
        prog_by_name.setdefault(row["path"].name, []).append(row)
    used = set()
    out = []
    for row in results.values():
        stem = row["path"].name[:-5]
        pr = prog_by_name.get(stem + "_progress.jsonl", [])
        row["progress"] = max(pr, key=lambda x: x["path"].stat().st_size) if pr else None
        if row["progress"]:
            used.add(row["progress"]["hash"])
        out.append(row)
    for h, row in orphans.items():
        stem = row["path"].name[:-len("_progress.jsonl")]
        if h in used or any(x["path"].name == stem + ".json" for x in results.values()):
            continue
        row["r"], row["progress"] = None, row
        out.append(row)
    return out


def running(row):
    """Progress file with no result that is still growing: a live run, not a record yet."""
    return row["r"] is None and time.time() - row["path"].stat().st_mtime < 1800


def describe(row):
    r, f = row["r"], row["path"]
    pg = last_progress(row["progress"]["path"] if row["progress"] else None)
    name = f.name
    seed = re.search(r"seed(\d+)", name)
    stamp = re.search(r"(\d{8}_\d{6})", name)
    if r is None:                                   # progress only, the run never wrote a result
        s, src, finished, true = (pg or {}).get("score") or {}, {}, False, None
        err = "err20" in name
    else:
        s, src, finished = r["score"], r.get("sources", {}), r.get("finished", True)
        true, err = r.get("true"), (r.get("target_error_m") or 0) > 0
    land = np.nan
    if true and true[0]:
        T = np.array(true[0])
        land = float(np.hypot(*(T[-1, :2] - T[0, :2])))
    col = lambda k: (s.get(k) or [None])[0] if isinstance(s.get(k), list) else s.get(k)
    team1 = src.get("team1.py", "")[:8]
    kind = ("pid " if "pid" in name else "") + ("e20" if err else "std")
    return dict(
        run=name.replace("_progress.jsonl", "").replace(".json", ""), kind=kind, seed=seed.group(1) if seed else "",
        started=stamp.group(1) if stamp else "", team1_hash=team1, flight_control_hash=(src.get("flight_control.py") or src.get("team1_flight_control.py", ""))[:8],
        label=VERSIONS.get(team1, NONE)[0], verdict=VERSIONS.get(team1, NONE)[1],
        outcome=outcome(s, finished) if r is not None else
        ("running (progress file written in the last 30 min)" if running(row) else "fail: aborted, no result file"),
        success=s.get("success", False), lap_s=s.get("lap_time_s"), rescued_at_s=json.dumps(s.get("rescued_at_s", {})),
        crashed=s.get("crashed"), crash_cause=json.dumps(s.get("crash_cause", {})), collisions=col("collisions"),
        worst_hit_ms=col("worst_hit_ms"), out_of_course=s.get("out_of_course"), battery_dead=s.get("battery_dead"),
        final_drift_m=col("final_drift_m"), distance_m=col("distance_m"), time_s=s.get("time_s"),
        landing_from_start_m=round(land, 2) if land == land else "",
        battery_last=(pg or {}).get("battery", ""), copies=len(row["where"]), found_in=" | ".join(sorted(set(row["where"]))))


def archive(rows):
    have = {f.name: sha(f) for f in (REPO / "runs").glob("*") if f.is_file()}
    new = []
    for row in rows:
        if running(row):
            continue                                # archive it once the run has finished
        for part in (row["path"] if row["r"] is not None else None, row["progress"]["path"] if row["progress"] else None):
            if part is None or have.get(part.name) == sha(part):
                continue
            dst = HERE / "runs" / part.name
            if dst.exists() and sha(dst) != sha(part):
                dst = dst.with_name(dst.stem + "_" + sha(part)[:6] + dst.suffix)
            new.append((part, dst))
    size = sum(p.stat().st_size for p, d in new if not d.exists())
    print(f"archive: {len(new)} files not in runs/, {size / 2**20:.1f} MiB to copy")
    if not DRY:
        (HERE / "runs").mkdir(exist_ok=True)
        for p, d in new:
            if not d.exists():
                shutil.copy2(p, d)


def telemetry():
    rows, other = [], []
    for f in sorted((REPO / "team1_wip").glob("*.npz")):
        try:
            z = np.load(f, allow_pickle=True)
            keys = list(z.keys())
            if "meta" not in z or "score" not in z:
                other.append(dict(file=f.name, mib=round(f.stat().st_size / 2**20, 2), keys=" ".join(keys)))
                continue
            m, s = json.loads(str(z["meta"].item())), z["score"].item()
            s = ast.literal_eval(s) if isinstance(s, str) else s     # telem.py stores str(score)
        except Exception as e:                     # a truncated npz is still a record: keep it, flag it
            other.append(dict(file=f.name, mib=round(f.stat().st_size / 2**20, 2), keys=f"unreadable: {e}"))
            continue
        ov = m.get("overrides", [])
        rows.append(dict(
            file=f.name, seed=m.get("seed"), target_error=m.get("target_error"), overrides=" ".join(ov),
            stopped_early=any(o.startswith("T_END") for o in ov),
            team1_sha256_lf=m.get("sha256_lf", {}).get("agents/team1.py", "")[:8],
            slam_sha256_lf=m.get("sha256_lf", {}).get("agents/team1_slam.py", "")[:8], cavesim_stock=m.get("cavesim_stock"),
            label=VERSIONS.get(m.get("sha256_lf", {}).get("agents/team1.py", "")[:8], NONE)[0],
            verdict=VERSIONS.get(m.get("sha256_lf", {}).get("agents/team1.py", "")[:8], NONE)[1],
            outcome="stopped early (T_END), not a full lap" if any(o.startswith("T_END") for o in ov) and not s.get("success")
            else outcome(s, True), success=s.get("success"), lap_s=s.get("lap_time_s"),
            rescued_at_s=json.dumps(s.get("rescued_at_s", {})), crashed=s.get("crashed"),
            collisions=(s.get("collisions") or [None])[0], worst_hit_ms=(s.get("worst_hit_ms") or [None])[0],
            time_s=s.get("time_s"), modified=np.datetime64(int(f.stat().st_mtime), "s").astype(str)))
    return rows, other


def pytest_rows():
    """One row per test per saved pytest run (pytest_<ts>.xml, written with --junitxml)."""
    import xml.etree.ElementTree as ET
    rows = []
    for f in sorted(HERE.glob("pytest_*.xml")):
        suite = ET.parse(f).getroot().find("testsuite")
        for tc in suite.iter("testcase"):
            bad = next((c for c in tc if c.tag in ("failure", "error", "skipped")), None)
            rows.append(dict(
                run=f.stem, started=suite.get("timestamp", "")[:19], test=f"{tc.get('classname')}::{tc.get('name')}",
                outcome="passed" if bad is None else {"failure": "FAILED", "error": "ERROR", "skipped": "skipped"}[bad.tag],
                seconds=tc.get("time"), message=(bad.get("message", "")[:160].replace("\n", " ") if bad is not None else "")))
    return rows


def version_rows(ev, tel):
    """One row per version in VERSIONS, plus any hash seen in a run that VERSIONS does not name (a gap to fill)."""
    rows = []
    seen = {d["team1_hash"] for d in ev} | {t["team1_sha256_lf"] for t in tel}
    for h in list(VERSIONS) + sorted(seen - set(VERSIONS) - {""}):
        label, verdict = VERSIONS.get(h, ("NOT IN VERSIONS: add it to build_history.py", ""))
        rows.append(dict(
            team1_hash=h, label=label, verdict=verdict,
            code_copy=" ".join(sorted(p.parent.name + "/team1.py" for p in (REPO / "team1_wip").glob(f"*_{h}/team1.py"))),
            evaluator_runs=sum(d["team1_hash"] == h for d in ev), evaluator_success=sum(d["team1_hash"] == h and bool(d["success"]) for d in ev),
            telemetry_runs=sum(t["team1_sha256_lf"] == h for t in tel)))
    return rows


def write(name, rows):
    with open(HERE / name, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    rows = evaluator_rows()
    ev = sorted((describe(r) for r in rows), key=lambda d: (d["started"], d["run"]))
    tel, other = telemetry()
    ok = sum(bool(d["success"]) for d in ev)
    print(f"evaluator runs {len(ev)}: success {ok}, failed {len(ev) - ok}")
    print(f"telemetry runs {len(tel)}: success {sum(bool(t['success']) for t in tel)}; other npz {len(other)}")
    archive(rows)
    if not DRY:
        write("evaluator_runs.csv", ev)
        write("telemetry_runs.csv", tel)
        write("other_npz.csv", other)
        vr = version_rows(ev, tel)
        write("versions.csv", vr)
        print(f"versions {len(vr)}; hashes in runs but not named: {[v['team1_hash'] for v in vr if v['label'].startswith('NOT IN')]}")
        py = pytest_rows()
        if py:
            write("pytest_results.csv", py)
            print(f"pytest rows {len(py)}: passed {sum(r['outcome'] == 'passed' for r in py)}, "
                  f"not passed {sum(r['outcome'] != 'passed' for r in py)}")

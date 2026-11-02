"""Batch headless runs in parallel, one row per mission, plus a lap-time summary.

    python -m agents.eval --agent agents.team1 --maps small_2 medium_1 --seeds 0 1 --odom default hard
    python -m agents.eval --agent agents.team1 --maps rescue_easy --drones 1 --lidar lite --seeds 0 1 2 --target-error 20

A run "finishes" only if every artifact was accepted and every drone landed home; its lap
time is the sim time when the last drone stopped. On a rescue course it finishes when the
simulator says success (survivor reached, then landed home), and its lap time is the simulator's.
Anything else is a DNF; rescue DNFs say why.
"""
import argparse
import statistics
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from cavesim.config import SimConfig
from cavesim.run import load_agent
from cavesim.sim import run_mission

ROOT = Path(__file__).resolve().parent.parent


def one(job):
    agent, map_name, odom, seed, n, lidar, aero, target_error = job
    t0 = time.time()
    s = run_mission(ROOT / "maps" / map_name, load_agent(agent), n_drones=n, odom=odom, seed=seed,
                    lidar=lidar, aero=aero, cfg=SimConfig(target_error_m=target_error))
    return job, s, time.time() - t0


def why(s):
    """Why a rescue run did not finish."""
    if s["crash_cause"]:
        return "crash: " + ", ".join(map(str, s["crash_cause"].values()))
    if s["battery_dead"]:
        return "battery"
    if s["out_of_course"]:
        return "out of course"
    return "not home" if s["rescued_at_s"] else "no rescue"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--agent", default="agents.explorer")
    ap.add_argument("--maps", nargs="+", default=["small_2", "medium_1"])
    ap.add_argument("--odom", nargs="+", default=["default"])
    ap.add_argument("--seeds", nargs="+", type=int, default=[0])
    ap.add_argument("--drones", type=int, default=3)
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--lidar", default="os0-32", help="os0-32, lite (about 4x faster) or ideal")
    ap.add_argument("--aero", default="default", help="off, default or hard")
    ap.add_argument("--target-error", type=float, default=0.0, help="rescue courses: m the given survivor position is off")
    args = ap.parse_args()

    jobs = [(args.agent, m, o, s, args.drones, args.lidar, args.aero, args.target_error)
            for m in args.maps for o in args.odom for s in args.seeds]
    print(f"{args.agent}: {len(jobs)} runs on {args.jobs} processes, lidar {args.lidar}, aero {args.aero}, "
          f"target error {args.target_error} m")
    print(f"{'map':<12}{'odom':<9}{'seed':>4}  {'lap s':>7}{'score':>8}{'found':>7}{'home':>6}"
          f"{'crash':>6}{'wrong':>6}{'drift':>7}{'wall s':>8}")
    laps = []
    with ProcessPoolExecutor(args.jobs) as ex:
        for (_, m, o, seed, n, *_), s, wall in ex.map(one, jobs):
            rescue = s.get("mission") == "rescue"
            if rescue:   # the simulator scores it: success, and the lap time in "score"
                done, lap = s["success"], s["lap_time_s"]
            else:
                done, lap = s["artifacts_found"] == s["artifacts_total"] and len(s["returned"]) == n, s["time_s"]
            laps.append(lap if done else None)
            score = "-" if s["score"] is None else f"{s['score']:.1f}"
            wrong = s.get("reports_used", s["artifacts_found"]) - s["artifacts_found"]   # rescue: no reports
            print(f"{m:<12}{o:<9}{seed:>4}  {lap if done else 'DNF':>7}{score:>8}"
                  f"{s['artifacts_found']:>4}/{s['artifacts_total']:<2}{len(s['returned']):>4}/{n}"
                  f"{len(s['crashed']) + len(s['battery_dead']):>6}{wrong:>6}"
                  f"{max(s['final_drift_m']):>7.2f}{wall:>8.0f}"
                  + (f"  {why(s)}" if rescue and not done else ""), flush=True)
    ok = [x for x in laps if x is not None]
    print(f"finished {len(ok)}/{len(laps)}"
          + (f", mean lap {sum(ok) / len(ok):.1f} s, median {statistics.median(ok):.1f} s" if ok else ""))


if __name__ == "__main__":
    main()

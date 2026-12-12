"""Per-tick log of team1's speed limiters, for diagnosis only (it reads the drone's true state; the agent never does).

python runs/diagnostics/probe.py <seed> <out.npz> [--target-error 20]
python runs/diagnostics/probe.py --summary <out.npz>
python runs/diagnostics/probe.py <seed> <out.npz> --variant path/to/team1_variant.py   # an edited copy of the agent

Every 0.1 s it stores one row (COLUMNS) and prints a progress line every 50 s. The aim-point columns say how far
ahead the PID aim point sits and what stopped it from going further along the path.
"""
import argparse
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

COLUMNS = ["gx", "gy", "gz", "t", "true_speed", "cmd_speed", "nearest_return", "follow_speed", "brake_in", "brake_out", "mode",
           "sim_clearance", "path_points_left", "roof_gap", "climb_cap", "x", "y", "z", "side_cap",
           "aim_dist", "aim_stop", "hits", "last_hit"]
MODES = {"explore": 0, "return": 1}
STOPS = ["path end", "4 m reached", "unmapped", "rock cell", "off course", "near surface"]


def aim_stop(a, p, q):
    """Why line_clear(p, q) fails (index into STOPS); mirrors TeamAgent.line_clear."""
    n = max(2, int(np.linalg.norm(q - p) / 0.2) + 1)
    points = np.linspace(p, q, n)[1:]
    cells = a.cell(points)
    if not a.inside(cells).all() or not a.known[tuple(cells.T)].all():
        return 2
    if not (a.L[tuple(cells.T)] <= 0).all():
        return 3
    if a.course_mask is not None:
        c = cells - a.course_lo
        if not ((c >= 0) & (c < a.course_mask.shape)).all() or not a.course_mask[tuple(c.T)].all():
            return 4
    return 5


def run(seed, out, target_error, variant):
    import importlib.util
    spec = importlib.util.spec_from_file_location("variant", variant)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    from cavesim.config import SimConfig
    from cavesim.sim import Simulator

    rec = {}
    safe_velocity, follow_rescue = mod.safe_velocity, mod.TeamAgent.follow_rescue

    def safe(obs, v, *args):
        w = safe_velocity(obs, v.copy(), *args)
        rec["brake_in"], rec["brake_out"] = float(np.linalg.norm(v)), float(np.linalg.norm(w))
        return w

    def follow(self, obs, v_cap):
        v = follow_rescue(self, obs, v_cap)
        rec["nearest_return"] = float(np.linalg.norm(obs.lidar, axis=1).min()) if len(obs.lidar) else np.inf
        rec["follow_speed"], rec["side_cap"] = float(np.linalg.norm(v)), float(self.side_cap(obs))
        P, k = self.path, min(self.path_i + 1, len(self.path) - 1)
        while k + 1 < len(P) and np.linalg.norm(P[k + 1] - obs.pos) < mod.RESCUE_LOOK and self.line_clear(obs.pos, P[k + 1]):
            k += 1
        rec["aim_dist"] = float(np.linalg.norm(P[k] - obs.pos))
        rec["aim_stop"] = 0 if k + 1 >= len(P) else 1 if np.linalg.norm(P[k + 1] - obs.pos) >= mod.RESCUE_LOOK \
            else aim_stop(self, obs.pos, P[k + 1])
        return v

    mod.safe_velocity, mod.TeamAgent.follow_rescue = safe, follow
    sim = Simulator(ROOT / "maps" / "rescue_easy", 1, mod.Agent, lidar="lite", seed=seed,
                    cfg=SimConfig(target_error_m=target_error))
    rows = []
    while True:
        rec.clear()
        running = sim.step()
        d, a = sim.drones[0], sim.agents[0]
        if d.error:
            raise RuntimeError(d.error)
        rec.update(t=sim.t, true_speed=np.linalg.norm(d.true_vel()), cmd_speed=np.linalg.norm(d.cmd.vel),
                   mode=MODES.get(a.mode, 2), sim_clearance=getattr(d, "clearance", np.nan),
                   path_points_left=len(a.path) - a.path_i if a.path else 0, roof_gap=a.roof_gap,
                   climb_cap=getattr(a, "climb", np.nan), hits=len(d.hits), last_hit=d.hits[-1] if d.hits else 0.0,
                   **dict(zip("xyz", d.true_pos())), **dict(zip(["gx", "gy", "gz"], a.target if a.target is not None else [np.nan] * 3)))
        rows.append([rec.get(c, np.nan) for c in COLUMNS])
        if sim.tick % 500 == 0:
            print(round(sim.t), a.mode, "true", np.round(d.true_pos(), 1).tolist(), "searching", a.searching,
                  "target", np.round(a.rescue_target, 1).tolist(),
                  "goal", None if a.target is None else np.round(a.target, 1).tolist(), flush=True)
        if not running:
            break
    print(sim.score(), flush=True)
    np.savez_compressed(out, rows=np.array(rows, float), columns=COLUMNS, score=str(sim.score()))
    sim.close()


def summary(path):
    z = np.load(path)
    R = dict(zip(z["columns"], z["rows"].T))
    print(z["score"])
    for m, name in enumerate(MODES):
        k = R["mode"] == m
        if not k.any():
            continue
        xyz = np.c_[R["x"], R["y"], R["z"]][k]
        print(f"\n{name}: {k.sum() * 0.1:.0f} s, mean true speed {R['true_speed'][k].mean():.2f} m/s, "
              f"path {np.linalg.norm(np.diff(xyz, axis=0), axis=1).sum():.0f} m")
        for s, label in enumerate(STOPS):
            j = k & (R["aim_stop"] == s)
            if j.any():
                print(f"  aim point stopped by {label:13s} {j.sum() * 0.1:6.1f} s, aim {np.median(R['aim_dist'][j]):.2f} m ahead, "
                      f"PID speed {R['follow_speed'][j].mean():.2f} m/s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("seed_or_file")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--target-error", type=float, default=0.0)
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--variant", default=str(ROOT / "agents/team1.py"))
    args = ap.parse_args()
    if args.summary:
        summary(args.seed_or_file)
    else:
        run(int(args.seed_or_file), args.out, args.target_error, args.variant)

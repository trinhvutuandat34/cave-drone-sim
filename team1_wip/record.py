"""Record one rescue run's raw observations plus ground truth (harness side), for offline SLAM tuning.

python record.py <repo> <seed> <out.npz> [target_error]
"""
import sys
from pathlib import Path

import numpy as np

repo, seed, out = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
err = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
sys.path.insert(0, str(repo))
from cavesim.sim import Simulator            # noqa: E402
from cavesim.config import SimConfig         # noqa: E402
import agents.team1 as team1                 # noqa: E402

sim = Simulator(repo / "maps" / "rescue_easy", 1, team1.Agent, lidar="lite", seed=seed,
                cfg=SimConfig(target_error_m=err))
rec = {k: [] for k in ("t", "pos", "vel", "rpy", "rd", "true_pos", "true_yaw", "n", "gps")}
pts, pt_t = [], []
info = None
while True:
    running = sim.step()
    d = sim.drones[0]
    o = d.last_obs
    if o is None:
        continue
    hit = np.isfinite(o.lidar_ranges)
    lt = np.asarray(o.lidar_t)
    assert len(lt) == len(o.lidar_ranges) and hit.sum() == len(o.lidar)
    sel = slice(None, None, 4)
    pts.append(np.asarray(o.lidar, np.float32)[sel])
    pt_t.append((lt[hit] - o.t).astype(np.float32)[sel])
    rec["n"].append(len(pts[-1]))
    rec["t"].append(o.t)
    rec["pos"].append(o.pos)
    rec["vel"].append(o.vel)
    rec["rpy"].append((o.roll, o.pitch, o.yaw))
    rec["rd"].append(o.range_down)
    rec["gps"].append(o.gps if o.gps is not None else (np.nan, np.nan, np.nan))
    rec["true_pos"].append(d.last_truth["pos"])
    rec["true_yaw"].append(d.last_truth["yaw"])
    if sim.tick % 300 == 0:
        print(round(sim.t, 1), d.status, np.round(o.pos, 1), flush=True)
    if not running or d.status == "landed":
        break
mount = np.asarray(sim.agents[0].info.get("lidar_mount", (0, 0, 0)) if hasattr(sim.agents[0], "info") else (0, 0, 0))
np.savez_compressed(out, pts=np.concatenate(pts), pt_t=np.concatenate(pt_t),
                    **{k: np.asarray(v, float) for k, v in rec.items()})
print("saved", out, len(rec["t"]), "ticks", sim.score())
sim.close()

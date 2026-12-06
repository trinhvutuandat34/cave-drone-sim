"""Replay a recorded run through agents.team1_slam and score the corrected frame against ground truth.

python replay.py <repo> rec_seed2.npz [rec_seed7.npz ...] [--set NAME=VALUE ...]
"""
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np

repo = Path(sys.argv[1])
sys.path.insert(0, str(repo))
import agents.team1_slam as S          # noqa: E402

files = [a for a in sys.argv[2:] if a.endswith(".npz")]
for a in sys.argv[2:]:
    if "=" in a:
        k, v = a.split("=")
        setattr(S, k, eval(v))
        print("set", k, "=", getattr(S, k))

for f in files:
    D = dict(np.load(f))            # an NpzFile decompresses the whole array again on every access
    off = np.r_[0, np.cumsum(D["n"].astype(int))]
    slam = S.Slam(stride=1)
    err_raw, err_fix, ts = [], [], []
    drawn, redraws, last_redraw = np.zeros((0, 4)), [], -1e9
    t0 = time.time()
    for k in range(min(len(D["t"]), getattr(S, "TICKS", 10**9))):
        o = SimpleNamespace(t=D["t"][k], pos=D["pos"][k], vel=D["vel"][k], roll=D["rpy"][k, 0],
                            pitch=D["rpy"][k, 1], yaw=D["rpy"][k, 2])
        n = off[k + 1] - off[k]
        o.lidar = D["pts"][off[k]:off[k + 1]].astype(float)
        o.lidar_ranges = np.ones(n)
        o.lidar_t = o.t + D["pt_t"][off[k]:off[k + 1]].astype(float)
        if slam.update(o):
            x = slam.g.x
            drawn = np.vstack([drawn, x[len(drawn):]])
            mv = np.linalg.norm(x[:, :3] - drawn[:, :3], axis=1) + 10 * np.abs(S.wrap(x[:, 3] - drawn[:, 3]))
            if mv.max() > 1.0 and o.t - last_redraw > 10:
                redraws.append(round(o.t))
                last_redraw, drawn = o.t, x.copy()
        yaw, t = slam.corr()
        fix = S.rot_z(yaw) @ o.pos + t
        err_raw.append(np.linalg.norm(o.pos - D["true_pos"][k]))
        err_fix.append(np.linalg.norm(fix - D["true_pos"][k]))
        ts.append(o.t)
    wall = time.time() - t0
    err_raw, err_fix, ts = map(np.array, (err_raw, err_fix, ts))
    # Final graph: every keyframe against the truth at its time.
    kt = np.array(slam.born)
    idx = np.searchsorted(D["t"], kt)
    kerr = np.linalg.norm(slam.g.x[:, :3] - D["true_pos"][idx], axis=1)
    print(f"== {Path(f).name}: {len(ts)} ticks, {wall:.0f} s wall ({1000 * wall / len(ts):.1f} ms/tick), {slam.stats}")
    print("   t    raw   live  (live corrected frame vs truth)")
    for tt in range(20, int(ts[-1]), 20):
        i = np.searchsorted(ts, tt)
        print(f"  {tt:4d}  {err_raw[i]:5.2f}  {err_fix[i]:5.2f}")
    print(f"  max live {err_fix.max():.2f} (raw {err_raw.max():.2f}); end live {err_fix[-1]:.2f} (raw {err_raw[-1]:.2f});"
          f" final graph keyframes max {kerr.max():.2f} mean {kerr.mean():.2f}; redraws at {redraws}")

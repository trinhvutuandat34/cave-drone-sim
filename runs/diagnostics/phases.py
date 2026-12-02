"""Phase times of rescue_easy laps from probe logs (diagnosis only: uses the probe's true positions).

python runs/diagnostics/phases.py a.npz [b.npz ...]

Phases: base -> x 75, -> y -100, -> y -150, -> y -172 (shaft bottom), shaft climb to z 22, shaft top -> rescue,
the return (mode "return") and the landing (descend). Path lengths are of the true track.
"""
import sys
from pathlib import Path

import numpy as np


def first(mask, n):
    j = np.flatnonzero(mask)
    return j[0] if len(j) else n - 1


for f in sys.argv[1:]:
    z = np.load(f)
    R = dict(zip(z["columns"], z["rows"].T))
    t, x, y, h, mode = R["t"], R["x"], R["y"], R["z"], R["mode"]
    out, n = mode == 0, len(t)
    i75, i100, i150 = first(out & (x > 75), n), first(out & (y < -100), n), first(out & (y < -150), n)
    ish, itop, iend = first(out & (y < -172), n), first(out & (y < -172) & (h > 22), n), np.flatnonzero(out)[-1]
    track = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.c_[x, y, h], axis=0), axis=1))]
    back, land = np.flatnonzero(mode == 1), np.flatnonzero(mode >= 2)
    s = str(z["score"])
    lap = s.split("'lap_time_s': ")[1].split(",")[0]
    hits = s.split("'collisions': [")[1].split("]")[0]
    worst = s.split("'worst_hit_ms': [")[1].split("]")[0]
    print(f"{Path(f).stem:12s} lap {lap:>6s} hits {hits} worst {worst} | x75 {t[i75]:5.1f} ->y-100 {t[i100] - t[i75]:4.1f} "
          f"->-150 {t[i150] - t[i100]:4.1f} ->-172 {t[ish] - t[i150]:4.1f} shaft {t[itop] - t[ish]:4.1f} "
          f"top->resc {t[iend] - t[itop]:4.1f} | out {t[iend]:5.1f} {track[iend]:4.0f} m | "
          f"back {len(back) * 0.1:5.1f} {track[back[-1]] - track[back[0]] if len(back) else 0:4.0f} m | land {len(land) * 0.1:4.1f}")

"""Is a point in air connected to a seed point (local flood fill of voxels >= 0.3 m from the mesh, box +-H around the
seed), on course by the referee's test, and how far from the mesh? python ptprobe.py <repo> seed_x,y,z pt_x,y,z [H]"""
import sys
from pathlib import Path
import numpy as np
from scipy import ndimage
repo = Path(sys.argv[1]); sys.path.insert(0, str(repo))
from cavesim.flyable import Course, R_FLY
s = np.array([float(v) for v in sys.argv[2].split(",")]); q = np.array([float(v) for v in sys.argv[3].split(",")])
H = float(sys.argv[4]) if len(sys.argv) > 4 else 8.0
co = Course(repo / "maps" / "rescue_easy")
ax = np.arange(-H, H + 0.01, 0.25)
g = np.stack(np.meshgrid(ax, ax, ax, indexing="ij"), -1) + s
free = (co.distance(g.reshape(-1, 3)) >= R_FLY).reshape(g.shape[:3])
lab, _ = ndimage.label(free)
k = lambda p: tuple(np.clip(np.round((p - s) / 0.25).astype(int) + int(round(H / 0.25)), 0, len(ax) - 1))
idx = np.argwhere(free); k0 = np.array(k(s))
seed = tuple(idx[np.argmin(np.abs(idx - k0).sum(1))])
print("point", q, "dist to mesh %.2f" % co.distance(q[None])[0], "on course", bool(co.on_course(q[None])[0]),
      "up hit within 30 / 200 m:", bool(co.hits(q[None], q[None] + [0, 0, 30.0])[0]), bool(co.hits(q[None], q[None] + [0, 0, 200.0])[0]),
      "down hit within 30:", bool(co.hits(q[None], q[None] - [0, 0, 30.0])[0]))
kq = k(q)
print("free voxel at point:", bool(free[kq]), "same component as seed:", bool(lab[kq] and lab[kq] == lab[seed]))
air = g[lab == lab[seed]]
on = co.on_course(air)
print("component around seed: %d voxels (0.25 m), off course %d" % (len(air), (~on).sum()))
if (~on).any():
    b = air[~on]; print("  off-course air z %.1f-%.1f, nearest to point %.2f m" % (b[:, 2].min(), b[:, 2].max(), np.linalg.norm(b - q, axis=1).min()))

"""Map the shaft-base hole: where the sim's out-of-course test fails (no cave rock within 30 m above, outside the
staging box) and where GNSS is given (no rock within 200 m above). Harness-side truth, analysis only.
python holemap.py <stock repo>"""
import sys
from pathlib import Path
import numpy as np
repo = Path(sys.argv[1]); sys.path.insert(0, str(repo))
from cavesim.sim import Simulator, CAVE_GROUP, ENCLOSED_M
from cavesim.config import SimConfig
from cavesim.api import Command

class Idle:
    def __init__(self, *a, **k): pass
    def step(self, obs): return Command()

sim = Simulator(repo / "maps" / "rescue_easy", 1, Idle, lidar="lite", seed=2, cfg=SimConfig(target_error_m=0.0))
pb = sim.pb
lo, hi = sim.staging_box
xs = np.arange(140.0, 158.01, 0.5); ys = np.arange(-186.0, -168.99, 0.5); zs = np.arange(0.5, 14.01, 0.5)
pts = np.array([(x, y, z) for z in zs for y in ys for x in xs])
def cast(P, dz):
    out = []
    for i in range(0, len(P), 5000):
        S = P[i:i + 5000]; E = S + [0, 0, dz]
        out += [h[0] in sim.caves for h in pb.rayTestBatch(S.tolist(), E.tolist(), collisionFilterMask=CAVE_GROUP)]
    return np.array(out)
above30, below30, above200 = cast(pts, ENCLOSED_M), cast(pts, -ENCLOSED_M), cast(pts, 200.0)
# in rock? a point inside solid: skip by a short ray test sideways is unreliable; use free-space check: ray from the
# point up 0.01 m hits a body that starts inside -> pybullet reports no hit from inside, so use closest points.
inside_box = np.all((pts >= lo) & (pts <= hi), axis=1)
out = below30 & ~(inside_box | above30)
gps = ~above200
print("staging box", lo, hi)
print(f"grid {len(pts)} pts; out-of-course (below rock, no rock within 30 m up): {out.sum()}; of those GPS: {(out & gps).sum()}; GPS anywhere: {gps.sum()}")
for z in zs:
    m = (pts[:, 2] == z) & out
    if m.any():
        P = pts[m]
        print(f"z {z:4.1f}: {m.sum():3d} cells x {P[:,0].min():.1f}..{P[:,0].max():.1f} y {P[:,1].min():.1f}..{P[:,1].max():.1f}; gps {int((gps & m).sum())}")
np.savez(str(Path(sys.argv[0]).with_name("holemap.npz")), pts=pts, out=out, gps=gps, above30=above30, below30=below30)
sim.close()

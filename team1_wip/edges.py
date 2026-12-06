"""Score every SLAM graph edge against ground truth: is scan matching better than odometry?

python edges.py <repo> rec.npz [TICKS=1200] [NAME=VALUE ...]
"""
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(sys.argv[1])))
import agents.team1_slam as S          # noqa: E402

for a in sys.argv[3:]:
    k, v = a.split("=")
    setattr(S, k, eval(v))
D = dict(np.load(sys.argv[2]))
off = np.r_[0, np.cumsum(D["n"].astype(int))]
slam = S.Slam(stride=1)
for k in range(min(len(D["t"]), getattr(S, "TICKS", 10**9))):
    o = SimpleNamespace(t=D["t"][k], pos=D["pos"][k], vel=D["vel"][k], roll=D["rpy"][k, 0], pitch=D["rpy"][k, 1],
                        yaw=D["rpy"][k, 2], lidar=D["pts"][off[k]:off[k + 1]].astype(float))
    o.lidar_ranges = np.ones(len(o.lidar))
    o.lidar_t = o.t + D["pt_t"][off[k]:off[k + 1]].astype(float)
    slam.update(o)
idx = np.searchsorted(D["t"], slam.born)
T = np.c_[D["true_pos"][idx], D["true_yaw"][idx]]
seen, rows = set(), []
for i, j, z, info, robust in slam.g.edges:
    kind = "loop" if robust else "seq" if j in seen else "odom"
    seen.add(j)
    e = z - S.between(T[i], T[j])
    e[3] = S.wrap(e[3])
    rows.append((kind, j - i, *e, *np.sqrt(np.diag(np.linalg.inv(info)))))
for kind in ("odom", "seq", "loop"):
    for gap in sorted({r[1] for r in rows if r[0] == kind}):
        R = np.array([r[2:] for r in rows if r[0] == kind and r[1] == gap])
        if not len(R):
            continue
        print(f"{kind:4s} gap {gap:3d} n {len(R):4d}  yaw err mean {1e3 * R[:, 3].mean():6.2f} sd {1e3 * R[:, 3].std():5.2f}"
              f" mrad (claimed sd {1e3 * R[:, 7].mean():5.2f})  xy err sd {np.hypot(R[:, 0], R[:, 1]).mean():.3f} m"
              f" (claimed {R[:, 4].mean():.3f})")
O = np.array(slam.odom)
print(" key    t   graph pos/yaw err      odom pos/yaw err   (m, mrad)")
for k in range(0, len(T), 10):
    print(f"{k:4d} {slam.born[k]:5.0f}   {np.linalg.norm(slam.g.x[k, :3] - T[k, :3]):5.2f} {1e3 * S.wrap(slam.g.x[k, 3] - T[k, 3]):7.1f}"
          f"        {np.linalg.norm(O[k, :3] - T[k, :3]):5.2f} {1e3 * S.wrap(O[k, 3] - T[k, 3]):7.1f}")
# Does the scan-match yaw error follow the turn between the keyframes, or tilt?
R = np.array([(r[1], r[5]) for r in rows if r[0] == "seq"])
J = np.array([j for i, j, *_ in [e for e in slam.g.edges] if True])
seqe = [(i, j) for (i, j, z, info, rb), r in zip(slam.g.edges, rows) if r[0] == "seq"]
turn = np.array([S.wrap(T[j, 3] - T[i, 3]) for i, j in seqe])
rp = np.array([D["rpy"][idx[j], :2] - D["rpy"][idx[i], :2] for i, j in seqe])
ey = R[:, 1]
for name, xv in (("turn rad", turn), ("d roll", rp[:, 0]), ("d pitch", rp[:, 1])):
    a = np.polyfit(xv, ey, 1)
    print(f"yaw err vs {name}: slope {a[0]:.4f}, corr {np.corrcoef(xv, ey)[0, 1]:.2f}, x sd {xv.std():.4f}")
rel = np.array([S.between(T[i], T[j]) for i, j in seqe])
X = np.c_[rel[:, 0], rel[:, 1], rel[:, 2], turn, np.ones(len(rel))]
coef, *_ = np.linalg.lstsq(X, ey, rcond=None)
print("yaw err (mrad) per m forward %.3f, per m left %.3f, per m up %.3f, per rad turn %.3f, const %.3f" % tuple(1e3 * coef))
print("mean move per edge: forward %.2f left %.2f up %.2f m" % tuple(rel[:, :3].mean(0)))

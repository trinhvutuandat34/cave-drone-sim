"""Causality check for agents.team1_slam on a recorded lap: feed obs objects holding only Observation fields the agent
receives (no truth), once cut at tick K and once to N > K, and require identical corrections for every tick < K.
Truth is used afterwards only to score.

python causality.py <repo> rec_seed2.npz K N
"""
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

repo, f, K, N = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
sys.path.insert(0, str(repo))
import agents.team1_slam as S          # noqa: E402

D = dict(np.load(f))
off = np.r_[0, np.cumsum(D["n"].astype(int))]


def run(n):
    slam, out = S.Slam(stride=1), []
    for k in range(n):
        p = D["pts"][off[k]:off[k + 1]].astype(float)
        # Exactly these Observation fields; reading any other attribute (truth included) raises.
        o = SimpleNamespace(t=D["t"][k], pos=D["pos"][k], vel=D["vel"][k], roll=D["rpy"][k, 0], pitch=D["rpy"][k, 1],
                            yaw=D["rpy"][k, 2], lidar=p, lidar_ranges=np.ones(len(p)),
                            lidar_t=D["t"][k] + D["pt_t"][off[k]:off[k + 1]].astype(float))
        slam.update(o)
        yaw, t = slam.corr()
        out.append(np.r_[yaw, t])
    return np.array(out)


a, b = run(K), run(N)
same = np.array_equal(a, b[:K])
fix = np.array([S.rot_z(c[0]) @ D["pos"][k] + c[1:] for k, c in enumerate(b)])
err = np.linalg.norm(fix - D["true_pos"][:N], axis=1)
raw = np.linalg.norm(D["pos"][:N] - D["true_pos"][:N], axis=1)
print(f"{Path(f).name}: corrections for ticks < {K} identical with and without ticks {K}-{N - 1}: {same}")
print(f"  live error at tick {N - 1} (t {D['t'][N - 1]:.0f} s): {err[-1]:.2f} m (odometry {raw[-1]:.2f} m)")
assert same

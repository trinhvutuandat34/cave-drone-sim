"""Landing harness (diagnosis only: reads truth). Fly the first entrance waypoint out, then home and land with the
agent in <repo> (stock cavesim there).

python landtest.py <repo> <seed> [<seed> ...] [NAME=VALUE ...]      NAME=VALUE sets agents.team1 constants
One line per seed: hand-over speeds, time from the final descent to landed, touchdown hits, distance from base.
"""
import sys
from pathlib import Path

import numpy as np

repo = Path(sys.argv[1])
sys.path.insert(0, str(repo))
from cavesim.sim import Simulator            # noqa: E402
import agents.team1 as team1                 # noqa: E402

seeds = [int(a) for a in sys.argv[2:] if "=" not in a]
for a in sys.argv[2:]:
    if "=" in a:
        k, v = a.split("=")
        assert hasattr(team1, k), k
        setattr(team1, k, eval(v))


class LandTest(team1.Agent):
    def __init__(self, i, n, info):
        super().__init__(i, n, dict(info, entrance_route=(info.get("entrance_route") or [])[:1]))
        self.rescued = True                  # straight home once out of the entrance phase


for seed in seeds:
    sim = Simulator(repo / "maps" / "rescue_easy", 1, LandTest, lidar="lite", seed=seed)
    base = np.asarray(sim.base[:2], float)
    t_desc = hand = None
    n0 = 0
    while sim.step() and sim.t < 150:
        d, a = sim.drones[0], sim.agents[0]
        if a.mode == "descend" and t_desc is None:
            t_desc, n0 = sim.t, len(d.hits)
        if d.status == "landing" and hand is None:
            v = d.true_vel()
            hand = (sim.t, np.hypot(*v[:2]), v[2], d.true_pos()[2])
        if d.status == "landed":
            break
    d = sim.drones[0]
    td = d.hits[n0:] if t_desc is not None else []
    print(f"seed {seed} {d.status} t {sim.t:5.1f} descend->end {sim.t - t_desc if t_desc else -1:4.1f} s"
          f" touchdown hits {len(td)} worst {max(td, default=0):.2f} all hits {len(d.hits)}"
          f" final {np.linalg.norm(d.true_pos()[:2] - base):.2f} m"
          + (f" | hand at {hand[0] - t_desc:4.1f} s vxy {hand[1]:.2f} vz {hand[2]:+.2f} z {hand[3]:.2f}" if hand else ""),
          flush=True)
    sim.close()

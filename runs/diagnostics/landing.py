"""Landing harness: fly to the first entrance waypoint, turn straight home and land with the agent's own code.

python runs/diagnostics/landing.py agents/team1.py 0 1 2 3      # or an edited copy of the agent

One line per seed: time, true distance from base when the final descent starts and at the end, how far the drone
slid in between, contacts, and (when the autopilot's touchdown took over before contact) the drift at hand-over and
what happened after it. Diagnosis only: it reads the true state and the base position; the agent does not.
"""
import importlib.util
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from cavesim.config import SimConfig  # noqa: E402
from cavesim.sim import Simulator  # noqa: E402

spec = importlib.util.spec_from_file_location("variant", sys.argv[1])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class LandTest(mod.TeamAgent):
    def __init__(self, i, n, info):
        super().__init__(i, n, dict(info, entrance_route=(info.get("entrance_route") or [])[:1]))
        self.rescued = True                  # straight home once out of the entrance phase


for seed in map(int, sys.argv[2:]):
    sim = Simulator(ROOT / "maps" / "rescue_easy", 1, LandTest, lidar="lite", seed=seed, cfg=SimConfig())
    base = sim.base[:2].copy()
    start = hand = None
    while sim.step() and sim.t < 90:
        d, a = sim.drones[0], sim.agents[0]
        if a.mode == "descend" and start is None:
            start = d.true_pos().copy()
        if d.status == "landing" and hand is None:
            hand = (sim.t, d.true_pos().copy(), np.linalg.norm(d.true_vel()), np.hypot(*d.true_vel()[:2]))
        if d.status == "landed":
            break
    d = sim.drones[0]
    p = d.true_pos()
    line = (f"seed {seed} status {d.status} t {sim.t:5.1f} start {np.linalg.norm(start[:2] - base) if start is not None else -1:.2f} "
            f"final {np.linalg.norm(p[:2] - base):.2f} slide {np.linalg.norm(p[:2] - start[:2]) if start is not None else -1:.2f} "
            f"hits {len(d.hits)} worst {max(d.hits, default=0):.2f}")
    if hand:
        line += f" | hand v {hand[2]:.2f} vxy {hand[3]:.2f} h->land {sim.t - hand[0]:4.1f}s slide {np.linalg.norm(p[:2] - hand[1][:2]):.2f}"
    print(line, flush=True)
    sim.close()

"""Landing trace (reads truth): landdiag.py's flight, plus one line per agent tick of the final descent once the true
floor gap is under 0.5 m: true gap, the agent's gap estimate, commanded and true vertical speed, true drift, the
air's vertical push, status, and floor contacts (as landdiag.py).

python landtrace.py <repo> <seed> [<seed> ...] [NAME=VALUE ...]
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
        self.rescued = True

    def step(self, obs):
        self.obs_z = obs.pos[2]
        return super().step(obs)


for seed in seeds:
    sim = Simulator(repo / "maps" / "rescue_easy", 1, LandTest, lidar="lite", seed=seed)
    events = []
    orig = sim.check_contacts

    def check(d, v_before, orig=orig):
        hits = list(d.hits)
        touching = bool(sim.pb.getContactPoints(bodyA=d.body))
        status = d.status
        orig(d, v_before)
        if touching:
            out = "landed" if d.status == "landed" else ("HIT %.2f" % d.hits[-1] if d.hits != hits else "touch")
            events.append(f"{status} |v| {np.linalg.norm(v_before):.2f} vz {v_before[2]:+.2f} {out}")
    sim.check_contacts = check
    t_desc, n0 = None, 0
    print(f"seed {seed}", flush=True)
    while sim.step() and sim.t < 150:
        d, a = sim.drones[0], sim.agents[0]
        if a.mode == "descend" and t_desc is None:
            t_desc, n0 = sim.t, len(d.hits)
        if t_desc is not None and d.floor_gap < 0.5:
            v = d.true_vel()
            est = a.obs_z - np.median(a.floor_z) - 0.09 if getattr(a, "floor_z", None) else float("nan")
            ev = "; ".join(dict.fromkeys(events))
            print(f"  {sim.t - t_desc:5.1f} {d.status:7s} gap {d.floor_gap:.3f} est {est:+.3f} cmd {d.cmd.vel[2]:+.2f}"
                  f" vz {v[2]:+.2f} vxy {np.hypot(*v[:2]):.2f} air {d.aero_acc[2]:+.2f} {ev}", flush=True)
        events.clear()
        if d.status == "landed":
            break
    d = sim.drones[0]
    print(f"end seed {seed} {d.status} touchdown hits {len(d.hits[n0:])}", flush=True)
    sim.close()

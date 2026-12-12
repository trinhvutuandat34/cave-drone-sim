"""Landing diagnosis (reads truth): landtest.py's flight, plus every floor contact of the final descent with the sim's
status at that physics step, so each touchdown hit is named: before the hand-over (flying) or after it (landing).

python landdiag.py <repo> <seed> [<seed> ...] [NAME=VALUE ...]
One line per seed as landtest.py, then one line per contact: t from descend, status, |v|, vxy, vz, impact, outcome.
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


for seed in seeds:
    sim = Simulator(repo / "maps" / "rescue_easy", 1, LandTest, lidar="lite", seed=seed)
    base = np.asarray(sim.base[:2], float)
    log, state = [], {"t0": None}
    orig = sim.check_contacts

    def check(d, v_before, orig=orig):
        status, hits = d.status, list(d.hits)
        touching = bool(sim.pb.getContactPoints(bodyA=d.body))
        orig(d, v_before)
        if state["t0"] is not None and touching:
            out = "landed" if d.status == "landed" else ("HIT %.2f" % d.hits[-1] if d.hits != hits else "touch")
            if out != "touch" or not log or sim.t - log[-1][0] > 0.05 or log[-1][1] != status:
                log.append((sim.t, status, float(np.linalg.norm(v_before)), float(np.hypot(*v_before[:2])),
                            float(v_before[2]), out))
    sim.check_contacts = check
    t_desc = hand = None
    n0 = 0
    while sim.step() and sim.t < 150:
        d, a = sim.drones[0], sim.agents[0]
        if a.mode == "descend" and t_desc is None:
            t_desc, n0, state["t0"] = sim.t, len(d.hits), sim.t
        if d.status == "landing" and hand is None:
            v = d.true_vel()
            hand = (sim.t, np.hypot(*v[:2]), v[2], d.true_pos()[2])
        if d.status == "landed":
            break
    d = sim.drones[0]
    td = d.hits[n0:] if t_desc is not None else []
    print(f"seed {seed} {d.status} t {sim.t:5.1f} descend->end {sim.t - t_desc if t_desc else -1:4.1f} s"
          f" touchdown hits {len(td)} worst {max(td, default=0):.2f} final {np.linalg.norm(d.true_pos()[:2] - base):.2f} m"
          + (f" | hand at {hand[0] - t_desc:4.1f} s vxy {hand[1]:.2f} vz {hand[2]:+.2f} z {hand[3]:.2f}" if hand else ""),
          flush=True)
    for t, status, v, vxy, vz, out in log[:12]:
        print(f"   contact {t - t_desc:5.2f} s {status:7s} |v| {v:.2f} vxy {vxy:.2f} vz {vz:+.2f} {out}", flush=True)
    sim.close()

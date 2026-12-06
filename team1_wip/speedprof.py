"""Fly one rescue lap with the agent unchanged, logging each speed-limiting stage per tick (harness side).

python speedprof.py <repo> <seed> <out.npz> [target_error]
"""
import sys
from pathlib import Path

import numpy as np

repo, seed, out = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
err = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
sys.path.insert(0, str(repo))
from cavesim.sim import Simulator            # noqa: E402
from cavesim.config import SimConfig         # noqa: E402
import agents.team1 as team1                 # noqa: E402

REC = {}                                     # this tick's stage speeds, filled by the wrappers below
_safe = team1.safe_velocity


def safe_velocity(obs, v, *a):
    REC["in_tube"] = np.linalg.norm(v)
    v = _safe(obs, v, *a)
    REC["tube"] = np.linalg.norm(v)
    return v


team1.safe_velocity = safe_velocity          # step() looks it up in the module at call time


class Probe(team1.Agent):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        upd = self.flight.update

        def update(*b):
            v = upd(*b)
            REC["pid"] = np.linalg.norm(v)
            return v
        self.flight.update = update

    def side_cap(self, obs):
        REC["side"] = super().side_cap(obs)
        return REC["side"]

    def follow(self, obs, v_cap=team1.V_MAX):
        v = super().follow(obs, v_cap)
        REC["follow"] = np.linalg.norm(v)
        return v

    def closing_brake(self, obs, v):
        v = super().closing_brake(obs, v)
        REC["close"] = np.linalg.norm(v)
        return v

    def blind_climb(self, obs, v, cap=1.5):
        REC["pre_blind"] = np.linalg.norm(v)
        v = team1.Agent.blind_climb(obs, v, cap)
        REC["blind"] = np.linalg.norm(v)
        return v

    def step(self, obs):
        REC.clear()
        cmd = super().step(obs)
        phase = ("landed" if obs.landed else "approach" if self.enter_i < len(self.approach)
                 else "search" if self.mode == "explore" and self.searching
                 else "outbound" if self.mode == "explore" else self.mode)
        survivor = self.mode == "explore" and any(d.type == "survivor" for d in obs.detections)
        LOG.append((obs.t, PHASES.index(phase), survivor, bool(self.path), np.linalg.norm(obs.vel),
                    np.linalg.norm(cmd.vel) if cmd.vel is not None else 0.0,
                    *(REC.get(k, np.nan) for k in STAGES)))
        return cmd


PHASES = ["approach", "outbound", "search", "return", "hold", "descend", "landed"]
STAGES = ["pid", "side", "follow", "in_tube", "tube", "close", "pre_blind", "blind"]
LOG = []
sim = Simulator(repo / "maps" / "rescue_easy", 1, Probe, lidar="lite", seed=seed, cfg=SimConfig(target_error_m=err))
while True:
    running = sim.step()
    if sim.tick % 3000 == 0:
        print(round(sim.t), sim.drones[0].status, flush=True)
    if not running or sim.drones[0].status == "landed":
        break
score = sim.score()
np.savez(out, log=np.array(LOG, float), cols=np.array(["t", "phase", "survivor", "has_path", "act", "cmd", *STAGES]),
         phases=np.array(PHASES), score=np.array(repr(score)))
print("saved", out, len(LOG), "ticks", score, flush=True)
sim.close()

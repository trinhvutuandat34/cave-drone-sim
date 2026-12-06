"""Fly one rescue lap and log controller telemetry per agent tick (harness side: truth is read here only).

python telem.py <repo> <seed> <out.npz> [target_error] [NAME=VALUE ...]

NAME=VALUE sets a module constant of agents.team1 (RESCUE_LOOK=3.0); KP=/KD= set the path PID gains.
"""
import sys
from pathlib import Path

import numpy as np

repo, seed, out = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
rest = sys.argv[4:]
err = float(rest.pop(0)) if rest and "=" not in rest[0] else 0.0
sys.path.insert(0, str(repo))
from cavesim.sim import Simulator            # noqa: E402
from cavesim.config import SimConfig         # noqa: E402
import agents.team1 as team1                 # noqa: E402

GAINS = {}
for a in rest:
    k, v = a.split("=")
    if k in ("KP", "KD"):
        GAINS[k.lower()] = float(v)
    else:
        assert hasattr(team1, k), k
        setattr(team1, k, eval(v))
    print("set", k, v, flush=True)

REC = {}
COLS = ["t", "phase", "survivor", "has_path", "path_id", "x", "y", "z", "vx", "vy", "vz", "cx", "cy", "cz",
        "ax", "ay", "az", "xte", "px", "py", "pz", "corr_yaw", "corr_x", "corr_y", "rd", "tx", "ty", "tz",
        "tvx", "tvy", "tvz", "clear", "hit", "rock", "side", "gx", "gy", "gz"]
PHASES = ["approach", "outbound", "search", "return", "hold", "descend", "landed"]
LOG = []


def polyline_dist(p, P):
    if len(P) < 2:
        return np.linalg.norm(p - P[0]) if len(P) else np.nan
    a, b = P[:-1], P[1:]
    ab = b - a
    s = np.clip(((p - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-9), 0, 1)
    return float(np.linalg.norm(a + s[:, None] * ab - p, axis=1).min())


class Probe(team1.Agent):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        for g, v in GAINS.items():
            setattr(self.flight, g, v)
        upd = self.flight.update

        def update(e, vel, dt):
            v = upd(e, vel, dt)
            REC["aim"], REC["pid"] = REC["pos"] + e, v
            return v
        self.flight.update = update
        self.path_obj, self.path_n = None, 0

    def correct(self, obs):
        o = super().correct(obs)
        REC["pos"], REC["vel"] = o.pos.copy(), o.vel.copy()
        return o

    def side_cap(self, obs):
        REC["side"] = super().side_cap(obs)
        return REC["side"]

    def follow(self, obs, v_cap=team1.V_MAX):
        v = super().follow(obs, v_cap)
        P = np.array(self.path[max(self.path_i - 2, 0):self.path_i + 15])
        REC["xte"] = polyline_dist(REC["pos"], P)
        return v

    def step(self, obs):
        REC.clear()
        cmd = super().step(obs)
        if self.path is not self.path_obj:
            self.path_obj, self.path_n = self.path, self.path_n + 1
        phase = ("landed" if obs.landed else "approach" if self.enter_i < len(self.approach)
                 else "search" if self.mode == "explore" and self.searching
                 else "outbound" if self.mode == "explore" else self.mode)
        d = sim.drones[0]
        tv = np.asarray(sim.pb.getBaseVelocity(d.body)[0])
        c = team1.rot_z(self.corr[0]) @ (cmd.vel if cmd.vel is not None else np.zeros(3))
        nan3 = [np.nan] * 3
        rock = np.linalg.norm(obs.lidar, axis=1).min() if len(obs.lidar) else np.inf
        LOG.append((obs.t, PHASES.index(phase), self.mode == "explore" and any(x.type == "survivor" for x in obs.detections),
                    bool(self.path), self.path_n, *REC.get("pos", nan3), *REC.get("vel", nan3), *c, *REC.get("aim", nan3),
                    REC.get("xte", np.nan), *REC.get("pid", nan3), self.corr[0], *self.corr[1][:2], obs.range_down,
                    *d.last_truth["pos"], *tv, d.clearance, 0.0, rock, REC.get("side", np.nan),
                    *(self.target if self.mode == "explore" and self.target is not None else nan3)))
        return cmd


T_END = float(__import__("os").environ.get("T_END", "inf"))    # smoke tests stop early
sim = Simulator(repo / "maps" / "rescue_easy", 1, Probe, lidar="lite", seed=seed, cfg=SimConfig(target_error_m=err))
hits = 0
while True:
    running = sim.step()
    d = sim.drones[0]
    if len(d.hits) > hits and LOG:
        row = list(LOG[-1])
        row[COLS.index("hit")] = max(d.hits[hits:])
        LOG[-1] = tuple(row)
        hits = len(d.hits)
    if sim.tick % 3000 == 0:
        print(round(sim.t), d.status, flush=True)
    if not running or d.status == "landed" or sim.t >= T_END:
        break
score = sim.score()
np.savez(out, log=np.array(LOG, float), cols=np.array(COLS), phases=np.array(PHASES), score=np.array(repr(score)))
print("saved", out, len(LOG), "ticks", score, flush=True)
sim.close()

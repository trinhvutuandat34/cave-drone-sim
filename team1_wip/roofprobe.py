"""Reconstruct a roof-suction approach: what the agent could observe vs the truth roof (harness side reads truth).

python roofprobe.py <repo> <seed> <t_end> <out.npz> [NAME=VALUE ...]     (NAME=VALUE sets agents.team1 constants)
"""
import sys
from pathlib import Path

import numpy as np

repo, seed, t_end, out = Path(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
sys.path.insert(0, str(repo))
from cavesim.sim import Simulator            # noqa: E402
import agents.team1 as team1                 # noqa: E402

GAINS = {}
for a in sys.argv[5:]:
    k, v = a.split("=")
    if k in ("KP", "KD"):
        GAINS[k.lower()] = float(v)
    else:
        assert hasattr(team1, k), k
        setattr(team1, k, eval(v))
COLS = ["t", "z", "vz", "cmd_z", "rd", "roof_true", "roof_gap", "climb", "lean", "above_measured", "above_assumed",
        "target_dz", "target_assumed", "n_steep", "max_elev", "near_above", "room", "hit"]
LOG = []


class Probe(team1.Agent):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        for g, v in GAINS.items():
            setattr(self.flight, g, v)

    def step(self, obs):
        cmd = super().step(obs)
        d = sim.drones[0]
        tp = np.asarray(d.last_truth["pos"])
        hit = sim.pb.rayTest((tp + [0, 0, 0.15]).tolist(), (tp + [0, 0, 15.0]).tolist())[0]
        roof_true = 0.15 + 14.85 * hit[2] if hit[0] >= 0 and hit[0] != d.body else np.inf   # from the drone's centre
        o = self.correct(obs) if hasattr(self, "corr") else obs
        c = self.cell(o.pos)
        meas = ass = 0
        if self.inside(c):
            col = [c + [0, 0, k] for k in range(1, 9)]
            for q in col:                       # contiguous free cells above us, measured vs only assumed
                if not self.inside(q) or not self.known[tuple(q)] or self.L[tuple(q)] > 0:
                    break
                if self.assumed[tuple(q)]:
                    ass += 1
                else:
                    meas += 1
        R = team1.body_rotation(obs.roll, obs.pitch, obs.yaw)
        p = obs.lidar @ R.T
        dist = np.linalg.norm(p, axis=1)
        elev = np.degrees(np.arctan2(p[:, 2], np.hypot(p[:, 0], p[:, 1]))) if len(p) else np.array([np.nan])
        above = p[(p[:, 2] > 0.2)] if len(p) else p
        tgt = getattr(self, "target", None)
        tc = self.cell(tgt) if tgt is not None else None
        LOG.append((obs.t, o.pos[2], obs.vel[2], self.cmd_z if hasattr(self, "cmd_z") else np.nan, obs.range_down,
                    roof_true, self.roof_gap, getattr(self, "climb", np.nan), getattr(self, "lean", np.nan), meas * team1.RES, ass * team1.RES,
                    (tgt[2] - o.pos[2]) if tgt is not None else np.nan,
                    float(self.inside(tc) and self.assumed[tuple(tc)]) if tc is not None else np.nan,
                    int((elev > 20).sum()), float(np.nanmax(elev)) if len(p) else np.nan,
                    float(np.linalg.norm(above, axis=1).min()) if len(above) else np.inf,
                    float(np.hypot(p[:, 0], p[:, 1])[(p[:, 2] > -0.3) & (p[:, 2] < 1.5)].min())
                    if len(p) and ((p[:, 2] > -0.3) & (p[:, 2] < 1.5)).any() else np.inf, 0.0))
        return cmd


sim = Simulator(repo / "maps" / "rescue_easy", 1, Probe, lidar="lite", seed=seed)
hits = 0
while sim.t < t_end:
    if not sim.step():
        break
    d = sim.drones[0]
    if len(d.hits) > hits and LOG:
        row = list(LOG[-1]); row[-1] = max(d.hits[hits:]); LOG[-1] = tuple(row); hits = len(d.hits)
np.savez(out, log=np.array(LOG, float), cols=np.array(COLS))
print("saved", out, len(LOG), flush=True)
sim.close()

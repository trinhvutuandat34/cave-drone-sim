"""Team 1 rescue agent (rescue_easy): reach the survivor, come home, land.

    python -m cavesim.run --agent agents.team1 --map rescue_easy --drones 1 --lidar lite

Built step by step (docs/student_guide.md, section 4). Done so far:

Step 2, entrance. Fly info["entrance_route"] leg by leg with the step-1 PID (agents.team1_pid),
then hold at the cave entrance. The legs are short and outdoors, where the odometry has not
drifted yet (centimetres over 14 m), so they are flown on obs.pos; the GPS fix (about 1 m off
horizontally, 2 m vertically, wandering) is the fallback with no odometry (--odom off). GPS
does its real job later, when it comes back outside the cave and re-anchors the landing.
"""
import numpy as np

from cavesim.api import Agent, Command
from agents.team1_pid import KD, KI, KP, PID, V_CAP

ACCEPT_R = 1.0        # m: this close to a route point, go on to the next
YAW_RATE_MAX = 0.8    # rad/s


class TeamAgent(Agent):
    def __init__(self, drone_id, n_drones, info):
        super().__init__(drone_id, n_drones, info)
        self.route = [np.array(p, dtype=float) for p in info.get("entrance_route") or []]
        self.i = 0                      # route point we are flying to; the last one is the entrance
        self.pid = PID(KP, KI, KD)
        self.vmax = np.array([info["max_speed_xy"], info["max_speed_xy"], info["max_speed_z"]])
        self.last_t = None
        self.mode = "entrance"

    def step(self, obs):
        pos = obs.pos if obs.pos is not None else obs.gps
        if obs.landed or pos is None or not self.route:
            return Command()
        dt = 0.1 if self.last_t is None else obs.t - self.last_t
        self.last_t = obs.t

        error = self.route[self.i] - pos
        if np.linalg.norm(error) < ACCEPT_R:
            if self.i < len(self.route) - 1:
                self.i += 1
                self.pid.reset()
                error = self.route[self.i] - pos
            else:
                self.mode = "at entrance"   # ponytail: hold here until step 3 maps the way in

        v = self.pid.update(error, dt, obs.vel)
        v *= min(1.0, V_CAP / max(np.linalg.norm(v), 1e-9))   # keep the direction, cap the speed
        v = np.clip(v, -self.vmax, self.vmax)
        return Command(vel=v, yaw_rate=self.face(error, obs.yaw))

    @staticmethod
    def face(error, yaw):
        """Yaw rate turning the nose toward error (xy), so the LiDAR and the FPV camera look ahead."""
        if np.hypot(error[0], error[1]) < 0.5:
            return 0.0
        turn = (np.arctan2(error[1], error[0]) - yaw + np.pi) % (2 * np.pi) - np.pi
        return float(np.clip(1.5 * turn, -YAW_RATE_MAX, YAW_RATE_MAX))

    def debug(self):
        if not self.route:
            return {"mode": self.mode}
        return {"path": [p.tolist() for p in self.route[self.i:]], "goal": self.route[self.i].tolist(), "mode": self.mode}


Agent = TeamAgent

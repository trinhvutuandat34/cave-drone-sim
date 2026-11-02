"""Team 1, step 1: fly a recorded keyboard route with a PID position loop (from agents/pid_follower.py).

    python -m agents.waypoints runs/manual_....jsonl            # writes runs/route.json
    python -m cavesim.run --agent agents.team1_pid --map rescue_easy --drones 1 --lidar lite

The route is a list of positions in the odometry frame (from agents.waypoints). The drone aims at
one waypoint at a time and moves on once within ACCEPT_R of it; after the last one it lands.

PID.update() turns the position error into a velocity command (the simulator's autopilot closes
the velocity loop): P pulls toward the waypoint, D damps with the measured velocity (smoother
than differencing a noisy error), I trims a steady offset such as sag under a gust.
Every tick goes to runs/pid_log.csv (time, waypoint, error, command) to plot and tune the gains.
"""
import csv
import json
from pathlib import Path

import numpy as np

from cavesim.api import Agent, Command

ROUTE = Path("runs/route.json")
LOG = Path("runs/pid_log.csv")
ACCEPT_R = 1.0        # m: this close to a waypoint, go on to the next
YAW_RATE_MAX = 0.8    # rad/s
KP, KI, KD = 1.0, 0.05, 0.15  # m/s per m of error; per m*s of integral; per m/s of velocity
V_CAP = 2.0           # m/s: most we command, whatever the error (rock touched under 2 m/s is no crash)


class PID:
    """Three-axis PID on the position error; returns a velocity command, m/s."""

    def __init__(self, kp, ki, kd, i_limit=2.0):
        self.kp, self.ki, self.kd = kp, ki, kd
        self.i_limit = i_limit          # m*s: cap on the integral, so it cannot wind up while blocked
        self.reset()

    def reset(self):
        self.integral = np.zeros(3)
        self.prev_error = None

    def update(self, error, dt, vel=None):
        """error: waypoint - position (3,), odom frame. dt: s since the last call.
        vel: measured velocity (obs.vel); given, the D term damps it instead of differencing the error."""
        p = self.kp * error
        self.integral = np.clip(self.integral + error * dt, -self.i_limit, self.i_limit)
        i = self.ki * self.integral
        if vel is not None:
            d = -self.kd * np.asarray(vel)
        elif self.prev_error is not None and dt > 0:
            d = self.kd * (error - self.prev_error) / dt
        else:
            d = np.zeros(3)
        self.prev_error = error
        return p + i + d


class PIDFollower(Agent):
    def __init__(self, drone_id, n_drones, info):
        super().__init__(drone_id, n_drones, info)
        route = json.loads(ROUTE.read_text())
        self.wps = np.array(route["waypoints"], dtype=float)
        self.i = 0
        self.pid = PID(KP, KI, KD)
        self.vmax = np.array([info["max_speed_xy"], info["max_speed_xy"], info["max_speed_z"]])
        self.last_t = None
        LOG.parent.mkdir(parents=True, exist_ok=True)
        self.log = csv.writer(LOG.open("w", newline="", buffering=1))   # line-buffered: rows land even if the server is still up or killed
        self.log.writerow(["t", "wp", "ex", "ey", "ez", "vx", "vy", "vz"])

    def step(self, obs):
        if obs.landed:
            return Command()
        dt = 0.1 if self.last_t is None else obs.t - self.last_t
        self.last_t = obs.t

        error = self.wps[self.i] - obs.pos
        if np.linalg.norm(error) < ACCEPT_R:
            if self.i == len(self.wps) - 1:
                return Command(land=True)
            self.i += 1
            self.pid.reset()
            error = self.wps[self.i] - obs.pos

        v = self.pid.update(error, dt, obs.vel)
        v *= min(1.0, V_CAP / max(np.linalg.norm(v), 1e-9))       # keep the direction, cap the speed
        v = np.clip(v, -self.vmax, self.vmax)
        self.log.writerow([round(obs.t, 1), self.i, *np.round(error, 3), *np.round(v, 3)])

        # Nose toward the waypoint, so the LiDAR and the viewer's FPV camera look where we go.
        want = np.arctan2(error[1], error[0])
        turn = (want - obs.yaw + np.pi) % (2 * np.pi) - np.pi
        yaw_rate = np.clip(1.5 * turn, -YAW_RATE_MAX, YAW_RATE_MAX) if np.hypot(error[0], error[1]) > 0.5 else 0.0
        return Command(vel=v, yaw_rate=yaw_rate)

    def debug(self):
        return {"path": self.wps[self.i:].tolist(), "goal": self.wps[self.i].tolist(), "mode": f"wp {self.i}/{len(self.wps)}"}


Agent = PIDFollower

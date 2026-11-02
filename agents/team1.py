"""Team 1 rescue agent (rescue_easy): reach the survivor, come home, land.

    python -m cavesim.run --agent agents.team1 --map rescue_easy --drones 1 --lidar lite

Built step by step (docs/student_guide.md, section 4). Done so far:

Step 2, entrance. Fly info["entrance_route"] leg by leg with the step-1 PID (agents.team1_pid),
then hold at the cave entrance. The legs are short and outdoors, where the odometry has not
drifted yet (centimetres over 14 m), so they are flown on obs.pos; the GPS fix (about 1 m off
horizontally, 2 m vertically, wandering) is the fallback with no odometry (--odom off). GPS
does its real job later, when it comes back outside the cave and re-anchors the landing.

Step 3, map. Every sweep goes into a log-odds voxel grid (odom frame, RES m): the cell a
return lands in gains HIT, cells a beam crossed on its way lose MISS. One stray return (rotor
dust, noise) is undone by the next beams through it; rock seen again and again saturates.
The grid is a fixed box around base and target. The viewer's "Agent map" shows its occupied
cells, sent every MAP_SEND_S.
"""
import math

import numpy as np

from cavesim.api import Agent, Command, body_rotation
from agents.team1_pid import KD, KI, KP, PID, V_CAP

ACCEPT_R = 1.0        # m: this close to a route point, go on to the next
YAW_RATE_MAX = 0.8    # rad/s

RES = 0.5                                 # m, voxel edge
MARGIN = np.array([60.0, 60.0, 40.0])     # m of grid around the box spanned by base and target (covers a 20 m target error)
HIT, MISS, L_MIN, L_MAX = 3, 1, -6, 12    # log-odds steps and clamps (int8)
OCC_L = 5                                 # occupied from here on: two returns more than misses
MAP_R = 15.0                              # m of each beam used: farther returns are sparse, and a ~1 deg attitude
                                          # error puts them r/60 off the rock
MAP_BEAMS = 4096                          # beams per sweep used for mapping (all of 'lite', 1/4 of os0-32)
MAP_SEND_S = 2.0                          # s between map snapshots for the viewer ...
MAP_SEND_MAX = 30_000                     # ... of at most this many cells


class VoxelMap:
    """Log-odds occupancy over a fixed box in the odom frame; 0 = never seen."""

    def __init__(self, lo, hi):
        self.lo = np.floor(np.asarray(lo, float) / RES) * RES
        self.shape = tuple(int(n) for n in np.ceil((np.asarray(hi, float) - self.lo) / RES))
        self.L = np.zeros(self.shape, np.int8)
        self.seen_lo = np.array(self.shape)   # box of the cells touched so far, so snapshots
        self.seen_hi = np.zeros(3, int)       # don't scan the whole grid

    def cells(self, pts):
        """Cell indices of odom points (N, 3), only those inside the grid."""
        c = np.floor((np.asarray(pts) - self.lo) / RES).astype(int)
        return c[np.all((c >= 0) & (c < self.shape), axis=1)]

    def centre(self, c):
        return self.lo + (np.asarray(c) + 0.5) * RES

    def integrate(self, origin, ends, hit):
        """origin (3,) and beam ends (N, 3), odom frame; hit (N,) True where the beam ended on rock.
        Each cell is updated once per sweep: HIT if a return is in it, else MISS if a beam crossed it."""
        d = ends - origin
        length = np.linalg.norm(d, axis=1)
        u = d / np.maximum(length, 1e-9)[:, None]
        t = np.arange(0.0, MAP_R, RES / 2)
        along = t[None, :] < (length - RES / 2)[:, None]          # stop short of the end cell
        hit_c = self.cells(ends[hit])
        free_c = self.cells((origin + u[:, None, :] * t[None, :, None])[along])
        hit_i = np.unique(np.ravel_multi_index(hit_c.T, self.shape))
        free_i = np.setdiff1d(np.ravel_multi_index(free_c.T, self.shape), hit_i)
        flat = self.L.reshape(-1)                                  # a view: writes land in self.L
        flat[free_i] = np.maximum(flat[free_i].astype(np.int16) - MISS, L_MIN)
        flat[hit_i] = np.minimum(flat[hit_i].astype(np.int16) + HIT, L_MAX)
        for c in (hit_c, free_c):
            if len(c):
                self.seen_lo = np.minimum(self.seen_lo, c.min(axis=0))
                self.seen_hi = np.maximum(self.seen_hi, c.max(axis=0))

    def occupied(self, limit=None):
        """Centres (K, 3) of the occupied cells, thinned evenly to at most `limit`."""
        lo, hi = self.seen_lo, self.seen_hi + 1
        if np.any(hi <= lo):
            return np.zeros((0, 3))
        c = np.argwhere(self.L[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]] >= OCC_L) + lo
        if limit and len(c) > limit:
            c = c[::math.ceil(len(c) / limit)]
        return self.centre(c)


class TeamAgent(Agent):
    def __init__(self, drone_id, n_drones, info):
        super().__init__(drone_id, n_drones, info)
        self.route = [np.array(p, dtype=float) for p in info.get("entrance_route") or []]
        self.i = 0                      # route point we are flying to; the last one is the entrance
        self.pid = PID(KP, KI, KD)
        self.vmax = np.array([info["max_speed_xy"], info["max_speed_xy"], info["max_speed_z"]])
        self.last_t = None
        self.mode = "entrance"
        corners = [info["base"]] + ([info["target"]] if info.get("target") is not None else [])
        self.map = VoxelMap(np.min(corners, axis=0) - MARGIN, np.max(corners, axis=0) + MARGIN)
        self.t = 0.0
        self.sent_map_t = -MAP_SEND_S

    def step(self, obs):
        self.t = obs.t
        if obs.pos is not None:         # no odometry, nothing to anchor the map to
            self.sense(obs)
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
                self.mode = "at entrance"   # ponytail: hold here until step 4/5 fly the way in

        v = self.pid.update(error, dt, obs.vel)
        v *= min(1.0, V_CAP / max(np.linalg.norm(v), 1e-9))   # keep the direction, cap the speed
        v = np.clip(v, -self.vmax, self.vmax)
        return Command(vel=v, yaw_rate=self.face(error, obs.yaw))

    def sense(self, obs):
        """Put this sweep into the map. Beams start at the sensor (lidar_mount), tilted with the body."""
        R = body_rotation(obs.roll, obs.pitch, obs.yaw)
        origin = obs.pos + R @ np.asarray(obs.lidar_mount, float)
        k = math.ceil(len(obs.lidar_ranges) / MAP_BEAMS)
        r, dirs = obs.lidar_ranges[::k], obs.lidar_dirs[::k]
        back = np.isfinite(r)                          # no return: nothing known along it (dropout or sky)
        r, dirs = r[back], dirs[back]
        self.map.integrate(origin, origin + (dirs * np.minimum(r, MAP_R)[:, None]) @ R.T, r <= MAP_R)

    @staticmethod
    def face(error, yaw):
        """Yaw rate turning the nose toward error (xy), so the LiDAR and the FPV camera look ahead."""
        if np.hypot(error[0], error[1]) < 0.5:
            return 0.0
        turn = (np.arctan2(error[1], error[0]) - yaw + np.pi) % (2 * np.pi) - np.pi
        return float(np.clip(1.5 * turn, -YAW_RATE_MAX, YAW_RATE_MAX))

    def debug(self):
        out = {"mode": self.mode}
        if self.route:
            out.update(path=[p.tolist() for p in self.route[self.i:]], goal=self.route[self.i].tolist())
        if self.t - self.sent_map_t >= MAP_SEND_S:     # the viewer keeps the last map it got
            self.sent_map_t = self.t
            out["map"] = np.round(self.map.occupied(MAP_SEND_MAX), 2).tolist()
        return out


Agent = TeamAgent

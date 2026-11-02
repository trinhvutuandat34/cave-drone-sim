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

Step 4, safe flight. Every velocity goes through safe(): it slows to what stops STOP_M short of
rock in the tube ahead (from the live LiDAR, which sees what the map has not confirmed yet) and
near walls (turbulence), pushes off rock closer than PUSH_M, keeps FLOOR_MIN over the floor
(rangefinder) and CEIL_M under the roof (map; the LiDAR is blind straight up, so unknown space
above is climbed into at CREEP only). Past the entrance the drone follows the open tunnel:
of the headings clear for CLEAR_M (map: rock or unknown blocks; LiDAR tube), the one most like
the last, leaning toward the target. Dead end: turn round.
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
DESKEW = True                             # undo the scan's smear from turning and moving (see sense())
MAP_SEND_S = 2.0                          # s between map snapshots for the viewer ...
MAP_SEND_MAX = 30_000                     # ... of at most this many cells

CRUISE = 1.5          # m/s in the cave (lap time comes later, step 7)
TUBE_R = 0.5          # m: rock this near the line we fly along counts as ahead (drone radius 0.2 + margin)
BRAKE = 2.0           # m/s^2 we count on to stop ...
STOP_M = 1.0          # ... this far short of rock
PUSH_M = 1.2          # m: rock closer than this pushes us off (wall turbulence reaches 1.2 m)
FLOOR_MIN = 0.6       # m over the floor, at least
CEIL_M = 1.1          # m under the roof, at least: the ceiling effect sucks the drone up from 0.8 m
CREEP = 0.3           # m/s we may climb into space above not mapped yet
LOOK_M = 8.0          # m the tunnel follower looks along each heading ...
CLEAR_M = 2.0         # ... and needs clear to take it
HEADING_K = 0.2       # share of each tick's chosen heading that goes into the way we keep going
UP = np.array([[0.0, 0.0, 1.0]])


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

    def free_along(self, origin, dirs, reach, unknown_blocks=True):
        """Distance (N,) along each unit direction (N, 3) to the first rock cell (or unknown one, or
        the grid's edge), at most reach. Starts 0.5 m out: the LiDAR does not see right around us."""
        t = np.arange(0.5, reach, RES / 2)
        c = np.floor((origin + dirs[:, None, :] * t[None, :, None] - self.lo) / RES).astype(int)
        inside = np.all((c >= 0) & (c < self.shape), axis=2)
        c = np.minimum(np.maximum(c, 0), np.array(self.shape) - 1)
        L = self.L[c[..., 0], c[..., 1], c[..., 2]]
        blocked = ~inside | (L >= OCC_L) | ((L == 0) if unknown_blocks else False)
        return np.where(blocked.any(axis=1), t[blocked.argmax(axis=1)], reach)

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
        self.base = np.array(info["base"], dtype=float)
        self.target = None if info.get("target") is None else np.array(info["target"], dtype=float)
        ahead = (self.route[-1] - self.base) * [1, 1, 0] if self.route else np.array([1.0, 0, 0])
        self.heading = ahead / np.linalg.norm(ahead)     # tunnel follower: the way we were going
        if not self.route:
            self.mode = "cave"

    def step(self, obs):
        self.t = obs.t
        if obs.pos is not None:         # no odometry, nothing to anchor the map to
            self.sense(obs)
        pos = obs.pos if obs.pos is not None else obs.gps
        if obs.landed or pos is None:
            return Command()
        dt = 0.1 if self.last_t is None else obs.t - self.last_t
        self.last_t = obs.t

        if self.mode == "entrance":
            error = self.route[self.i] - pos
            if np.linalg.norm(error) < ACCEPT_R:
                if self.i == len(self.route) - 1:
                    self.mode = "cave"
                else:
                    self.i += 1
                    self.pid.reset()
                    error = self.route[self.i] - pos
            v = self.pid.update(error, dt, obs.vel)
            v *= min(1.0, V_CAP / max(np.linalg.norm(v), 1e-9))   # keep the direction, cap the speed
        if self.mode == "cave":   # no odometry in the cave (--odom off): hover, nothing to fly by
            v = CRUISE * self.open_heading(obs) if obs.pos is not None else np.zeros(3)   # ponytail: step 5 swaps this for A*
        v = self.safe(obs, pos, v)
        return Command(vel=v, yaw_rate=self.face(v, obs.yaw))

    def open_heading(self, obs):
        """Heading through the open tunnel: of those clear for CLEAR_M, the one most like the last,
        then most open, leaning toward the target and level. None clear: turn round (and stop)."""
        az, el = np.meshgrid(np.radians(np.arange(-90, 91, 15)), np.radians([-40, -20, 0, 20, 40]))
        a = np.arctan2(self.heading[1], self.heading[0]) + az.ravel()
        e = el.ravel()
        dirs = np.stack([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)], axis=1)
        free = np.minimum(self.map.free_along(obs.pos, dirs, LOOK_M), self.free_ahead(obs, dirs))
        ok = free >= CLEAR_M
        if not ok.any():
            self.heading = -self.heading
            return np.zeros(3)
        to_target = np.zeros(3) if self.target is None else (self.target - obs.pos) / np.linalg.norm(self.target - obs.pos)
        score = free / LOOK_M + dirs @ self.heading + 0.3 * dirs @ to_target - 0.3 * np.abs(e)
        d = dirs[int(np.argmax(np.where(ok, score, -np.inf)))]
        # The way we were going follows slowly: a bend in the tunnel turns it within a second or two, a
        # swerve round a rock does not (two 90 deg swerves in a row once sent the drone back out).
        h = (1 - HEADING_K) * self.heading + HEADING_K * d * [1, 1, 0]
        self.heading = h / np.linalg.norm(h)
        return d

    def safe(self, obs, pos, v):
        """The last word on any velocity: slow for rock ahead and beside, push off rock too close,
        keep off the floor and the roof."""
        rock = np.linalg.norm(obs.lidar, axis=1).min() if len(obs.lidar) else np.inf
        s = np.linalg.norm(v)
        if s > 1e-6:
            free = self.free_ahead(obs, v[None] / s)[0]
            s = min(s, np.sqrt(2 * BRAKE * max(free - STOP_M, 0.0)), 0.6 + 1.5 * max(rock - 0.5, 0.0))
            v = s * v / np.linalg.norm(v)
        v = v + self.push_off(obs)
        if obs.range_down < FLOOR_MIN:
            v[2] = max(v[2], 0.5)
        if obs.pos is not None:
            up_rock = self.map.free_along(pos, UP, CEIL_M + 4.0, unknown_blocks=False)[0]
            up_known = self.map.free_along(pos, UP, CEIL_M + 4.0)[0]
            v[2] = min(v[2], -0.3 if up_rock < CEIL_M else max(np.sqrt(2 * 1.5 * max(up_known - CEIL_M, 0.0)), CREEP))
        return np.clip(v, -self.vmax, self.vmax)

    def free_ahead(self, obs, dirs):
        """Distance to the nearest LiDAR return within TUBE_R of the line along each odom direction (rows)."""
        if not len(obs.lidar):
            return np.full(len(dirs), self.info["lidar_max_range"])
        db = dirs @ body_rotation(obs.roll, obs.pitch, obs.yaw)          # each row R.T @ d: into the body frame
        proj = obs.lidar @ db.T
        lat2 = (obs.lidar ** 2).sum(axis=1)[:, None] - proj ** 2
        near = np.where((proj > 0.3) & (lat2 < TUBE_R ** 2), proj, np.inf).min(axis=0)
        return np.minimum(near, self.info["lidar_max_range"])

    def push_off(self, obs):
        """Away from rock closer than PUSH_M, as hard as the closest is close (not by how many returns)."""
        d = np.linalg.norm(obs.lidar, axis=1)
        close = d < PUSH_M
        if not close.any():
            return np.zeros(3)
        w = (PUSH_M - d[close]) / PUSH_M
        away = -(obs.lidar[close] / d[close, None] * w[:, None]).sum(axis=0)
        n = np.linalg.norm(away)
        return np.zeros(3) if n < 1e-9 else body_rotation(obs.roll, obs.pitch, obs.yaw) @ (2.0 * w.max() * away / n)

    def sense(self, obs):
        """Put this sweep into the map. Beams start at the sensor (lidar_mount), tilted with the body.
        Deskew: a beam fired dt before now saw the world from where we were then, turned back by
        yaw rate * dt and moved back by velocity * dt (turning at 0.8 rad/s smears a 15 m return 1.2 m)."""
        R = body_rotation(obs.roll, obs.pitch, obs.yaw)
        mount = np.asarray(obs.lidar_mount, float)
        origin = obs.pos + R @ mount
        k = math.ceil(len(obs.lidar_ranges) / MAP_BEAMS)
        r, dirs = obs.lidar_ranges[::k], obs.lidar_dirs[::k]
        back = np.isfinite(r)                          # no return: nothing known along it (dropout or sky)
        r, dirs = np.minimum(r[back], MAP_R), dirs[back]
        rel = (mount + dirs * r[:, None]) @ R.T        # body centre -> return, odom axes, as of now
        if DESKEW and obs.lidar_t is not None:
            dt = obs.t - obs.lidar_t[::k][back]
            a = -float(np.mean(obs.imu[:, 6])) * dt if len(obs.imu) else 0.0 * dt   # gyro z ~ yaw rate (near level)
            c, s = np.cos(a), np.sin(a)
            rel = np.stack([c * rel[:, 0] - s * rel[:, 1], s * rel[:, 0] + c * rel[:, 1], rel[:, 2]], axis=1)
            rel -= dt[:, None] * np.asarray(obs.vel)
        self.map.integrate(origin, obs.pos + rel, r < MAP_R)

    @staticmethod
    def face(error, yaw):
        """Yaw rate turning the nose toward error (xy), so the LiDAR and the FPV camera look ahead."""
        if np.hypot(error[0], error[1]) < 0.5:
            return 0.0
        turn = (np.arctan2(error[1], error[0]) - yaw + np.pi) % (2 * np.pi) - np.pi
        return float(np.clip(1.5 * turn, -YAW_RATE_MAX, YAW_RATE_MAX))

    def debug(self):
        out = {"mode": self.mode}
        if self.mode == "entrance":
            out.update(path=[p.tolist() for p in self.route[self.i:]], goal=self.route[self.i].tolist())
        if self.t - self.sent_map_t >= MAP_SEND_S:     # the viewer keeps the last map it got
            self.sent_map_t = self.t
            out["map"] = np.round(self.map.occupied(MAP_SEND_MAX), 2).tolist()
        return out


Agent = TeamAgent

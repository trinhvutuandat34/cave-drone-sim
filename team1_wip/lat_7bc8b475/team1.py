"""Team 1 rescue agent: map the cave with LiDAR, explore toward the survivor hint, return, land.

It uses only `info` and `obs`. Each tick (`step`) it:
1. follows the public entrance route by GPS, then works in its own drift-corrected frame;
2. folds the LiDAR scan into a 0.5 m log-odds voxel map (`integrate`), taking the blind column
   straight overhead as open over the roomiest spot nearby, so shafts can be climbed;
3. every 1.5 s plans the cheapest path (skimage MCP, clearance-weighted) to the frontier that best
   trades travel cost against distance to the hint (`plan`), searching the hint's error ball for the
   survivor once inside it;
4. tracks the path with a PID aim point 4 m ahead, capped by the rock around it: side clearance,
   a braking tube ahead, a closing brake, and the roof and walls over a climb (`follow_rescue`,
   `side_cap`, `closing_brake`, `climb_cap`);
5. once within 2 m of the survivor, flies home over the map (or its own breadcrumbs), realigning its
   frame to the scans it took on the way out and near home to the takeoff scans (`track_drift`), and
   lands on base in that frame, handing the touchdown to the autopilot in a lull of the floor gusts.

The same class still runs the multi-drone exploration missions (shared claims, coverage and
reports by radio); those parts are idle on the single-drone rescue course.

    python -m cavesim.run --agent agents.team1 --map rescue_easy --drones 1 --lidar lite --wait
    python -m agents.eval_rescue --seeds 0 1 2 3 4 5 6 7 8 9 [--target-error 20]
"""
from collections import deque
from dataclasses import replace

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree
from skimage.graph import MCP_Geometric

from cavesim.api import Agent, Command, body_rotation
from agents.flight_control import PID, safe_velocity
from agents.team1_slam import Slam, between, compose

RES = 0.5                                   # m per voxel: resolve the narrow rescue passages
ORIGIN = np.array([-40.0, -120.0, -30.0])   # odom-frame corner of the grid; fits the large preset
SHAPE = (240, 240, 60)
HIT, MISS, L_MAX, L_MIN = 3, 1, 12, -6      # log-odds steps and clamps
BLOCK = 4.0                                 # m, coarse cells shared as team coverage
SEARCH_R = 5.0                              # m, how far we trust the 6 m detector
SEARCH_FOV = np.radians(55)                 # detector half FOV is 60 deg
CLAIM_R = 8.0                               # m, radius around a teammate's claimed target
CLAIM_COST = 50.0                           # m-equivalent penalty for going there anyway
TEAM_COST = 30.0                            # m-equivalent penalty for a block a teammate already flew through
REPLAN_S = 1.5
V_MAX = 3.0
V_RESCUE = 3.0                              # m/s cap on rescue maps (the airframe's limit); rock ahead and beside slows it
RESCUE_LOOK = 4.0                           # m: PID aim point ahead on rescue maps; cruise settles near 0.875x this
LOOK_ADAPT = False                          # trial: steer at a speed-scaled aim point, take speed from the bends ahead
LOOK_MIN = 1.5                              # m aim point at a standstill...
LOOK_S = 0.8                                # ...plus this many seconds of our speed, up to RESCUE_LOOK
A_TURN = 2.0                                # m/s^2 sideways allowed through a bend of the path
Z_COST = 1.0                                # trial: planner cost of a vertical metre (climbs are capped at 1.5 m/s, 3 across)
HOLD_BONUS, HOLD_R = 4.0, 3.0               # score bonus for frontier cells within HOLD_R m of the current target
AXIS_CAP = False                            # trial: cap speed across (3 m/s) and up/down (1.5) apart, as the autopilot does
BLIND_MAP = 0.0                             # trial: m of mapped free air along a steep climb that lifts the blind-climb cap
ROOF_GUARD = False                          # trial: after the roof's suction catches us, no frontier at or above it nearby
LAND_GATE = 0.0                             # trial: m of floor gap under which a settled hand-over is allowed (0: old rule)
ROOF_MEM = 0.0                              # trial: s a roof seen over a spot is remembered there (0: this tick only)
ROOF_BLOCK = True                           # trial: drop a goal over us the (remembered) roof leaves no room to reach
ASSUME_TRIM = False                         # trial: assumed-open column cells above the (remembered) roof's limit are unknown again
LAND_HOLD = 0.5                             # 1/s pull back to the landing spot between 1.0 and 0.3 m floor gap (0: brake drift only)
WALL_BRAKE = 0.0                            # trial: m/s^2 the closing brake assumes near rock (0: BRAKE_RESCUE)
LEAN_FREE = True                            # trial: push out from under a leaning wall only as fast as the room that way allows
SEARCH_FACE = True                          # trial: with a hint error, point the camera at the floor being surveyed, not a spin
AIM_INTERP = False                          # trial: aim where the path leaves the look radius, not at the last grid vertex inside it
ROOF_CONFIRM = True                        # trial: the roof drops a goal over us only when the map holds rock within 1 m over it
SHORTCUT = False                           # trial: explore routes string-pulled into straight runs, never nearer rock than the grid route
MAP_BRAKE = 2.0                           # trial: m ahead the map is searched for rock in a steep climb (0: off)
SEARCH_NEAR = True                           # trial: with a hint error, 30 s within it plus the detector's range also starts the search
FLOWN_UP = True                             # trial: cells straight over a flown cell (no rock between) count as course
LAT_R = 0.0                                 # trial: m beside FLOWN_UP columns (LAT_LIFT over their flown top) that count as course (0: off)
LAT_LIFT = 2.5                              # trial: m over a column's flown top where its course starts spreading sideways
COMMIT_M = 0.0                              # trial: m of the current route an explore replan may run on from (0: replan from here)
LAND_LULL = 0.0                             # trial: m/s^2 of IMU-felt gust under which the last 0.2 m is flown and handed over (0: old rule)
TRAVEL_W = 0.2                              # frontier score per m of travel on rescue maps (pull to the hint: 2.0 per m)
BRAKE = 2.0                                 # m/s^2 assumed when limiting speed by free distance ahead
BRAKE_RESCUE = 3.0                          # m/s^2 on rescue maps: 2/3 of what 25 deg of tilt gives
V_HOME = 2.5                                # m/s, most we assume when budgeting the trip home
REDRAW_M = 1.0                              # m the SLAM graph may move mapped rock before we redraw the map
REDRAW_S = 10.0                             # s between redraws at most
REDRAW_N = 400                              # older scans redrawn (thinned); the last 20 s are redrawn in full
STALL_S = 20.0                              # s without getting closer to the landing spot before we land where we are
PROG_S = 8.0                                # s without the path getting 0.5 m shorter before we give up on that goal
MAP_R = 15.0                                # m, LiDAR range used for mapping (far returns are sparse)
MAP_BEAMS = (16, 128)                       # channels x azimuths used for mapping, whatever the LiDAR preset
LINK_GRACE = 1.5                            # s of base link before reporting, so a teammate's "already sent" reaches us
REPORT_WAIT = 8.0                           # s of base link before reporting away from home (teammates there may have sent it)
MATE_R = 6.0                                # m; a teammate this close (radio position): slow, keep right, split heights
LAND_R = 1.5                                # m from base to each drone's landing spot
SAME_R = 7.0                                # m; same-type sightings closer than this are one artifact (generator keeps 8 m)


def rot_z(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def merge(sightings, typ, pos, n):
    """Fold a sighting into a list of {type, pos, n}; same type within SAME_R is the same artifact."""
    for s in sightings:
        if s["type"] == typ and np.linalg.norm(s["pos"] - pos) < SAME_R:
            if n > s["n"]:
                s["pos"], s["n"] = np.array(pos, dtype=float), n
            return s
    s = {"type": typ, "pos": np.array(pos, dtype=float), "n": n}
    sightings.append(s)
    return s


class TeamAgent(Agent):
    def __init__(self, drone_id, n_drones, info):
        super().__init__(drone_id, n_drones, info)
        self.rescue_target = None if info.get("target") is None else np.array(info["target"], dtype=float)
        self.rescued = False
        self.beam_nb = None                  # each LiDAR beam's two azimuth neighbours (dust check)
        self.searching = False
        self.search_t = np.inf               # when searching began
        self.near_t = np.inf                 # when we first came within odometry drift of the hint
        self.approach = [np.array(p, dtype=float) for p in info.get("entrance_route") or []]
        self.enter_i = 0
        self.gps_offset = None
        self.motion = deque(maxlen=400)
        self.headway = (np.inf, 0.0)
        self.recover_until = 0.0
        self.spent_regions = []
        self.surface, self.surface_tree = {}, None
        self.course_lo, self.course_mask = None, None
        self.flight = PID(kp=1.4, ki=0.0, kd=0.6)
        self.origin, self.shape = ORIGIN.copy(), SHAPE
        if self.rescue_target is not None:
            base = np.array(info["base"])
            self.origin = np.floor(np.minimum(base, self.rescue_target) - [60, 60, 30])
            self.shape = tuple(np.ceil((np.maximum(base, self.rescue_target) + [100, 100, 50] - self.origin) / RES).astype(int))
        self.L = np.zeros(self.shape, np.int8)
        self.known = np.zeros(self.shape, bool)
        self.searched = np.zeros(self.shape, bool)
        self.flown = np.zeros(self.shape, bool)   # cells we flew through: passable whatever the 1 m map says
        self.assumed = np.zeros(self.shape, bool)  # blind cells over us taken as open (integrate)
        self.roof_gap = self.roof_map = np.inf    # roof_map: first rock in the map's column over us (4 m)
        self.roofs_seen = np.zeros((0, 4))    # x, y, roof z, time of each roof reading (ROOF_MEM)
        self.floor_seen = 0.0               # last rangefinder reading: none after a far one means past its 12 m
        self.lo = np.array(self.shape) - 1
        self.hi = np.zeros(3, int)
        self.mode = "explore"
        self.path, self.path_i, self.target = [], 0, None
        self.next_plan = 0.1 * (1 + 2 * drone_id)   # stagger first plans so claims reach teammates
        self.last_plan = -1.0
        self.home_cost = 0.0
        self.mine = []           # own sightings {type, pos (avg), n}
        self.team = []           # own + heard, for counting and reporting
        self.confirmed = []      # (type, pos) accepted by the base
        self.claims = []         # every target a teammate announced
        self.blocks, self.team_blocks = set(), set()
        self.mates = {}          # teammate -> (pos, time heard, mode)
        self.mate_msg = {}       # latest message from each teammate
        self.my_sent = []        # (type, pos) we reported ourselves
        self.link_t, self.hold_t = None, 0.0
        self.crumbs = []
        self.blacklist = []
        self.roofs, self.cmd_z, self.roof_n = [], 0.0, 0    # roofs: x, y, z, radius of each roof that blocked a goal
        self.prog = (np.inf, 0.0)           # shortest path left to the current goal, and when
        self.retrace = False                # returning along our own trail, the map route didn't work
        self.tick = 0
        self.odo, self.last_pos = 0.0, None   # m flown so far: our average speed budgets the trip home
        a = 2 * np.pi * drone_id / max(n_drones, 1)
        self.home = np.array(info["base"]) + (LAND_R * np.array([np.cos(a), np.sin(a), 0.0]) if n_drones > 1 else 0.0)
        self.land_spot = self.home.copy()
        self.calm_n = 0
        self.low_t = None                    # when the final descent got within 0.3 m of the floor
        self.floor_z = []                    # odometry height of the floor under the final descent (LAND_LULL)
        r = int(np.ceil(SEARCH_R / RES))
        g = np.stack(np.meshgrid(*[np.arange(-r, r + 1)] * 3, indexing="ij"), -1).reshape(-1, 3)
        self.cone = g[np.linalg.norm(g * RES, axis=1) <= SEARCH_R]
        self.cone_az = np.arctan2(self.cone[:, 1], self.cone[:, 0])
        self.cone_below = np.hypot(self.cone[:, 0], self.cone[:, 1]) <= 1
        C, A = info["lidar_channels"], info["lidar_azimuth_steps"]
        ch, az = max(1, C // MAP_BEAMS[0]), max(1, A // MAP_BEAMS[1])
        self.beams = (np.arange(0, C, ch)[:, None] * A + np.arange(0, A, az)[None]).ravel()
        self.why, self.stats = "", {}
        self.slam = Slam()
        self.corr = (0.0, np.zeros(3))       # drift estimate: world ~= rot_z(yaw) @ odom + t (newest keyframe)
        self.scans = []                      # (keyframe, pose in it, roll, pitch, mapping ranges, range down, tick, flown)
        self.drawn = np.zeros((0, 4))        # each keyframe's pose when its scans went into the map
        self.redrawn_t = -np.inf
        self.crumb_ref = []                  # each breadcrumb as (keyframe, offset in its frame)
        self.beam_dirs, self.mount = None, np.zeros(3)
        self.best = (np.inf, 0.0)            # closest we got to the landing spot while returning, and when

    # ---------------------------------------------------------------- map
    def cell(self, p):
        return np.floor((np.asarray(p) - self.origin) / RES).astype(int)

    def inside(self, c):
        return np.all((c >= 0) & (c < self.shape), axis=-1)

    def world(self, c):
        return (np.asarray(c) + 0.5) * RES + self.origin

    def integrate(self, obs, k=-1, rel=None, flown=False):
        """Fold this scan into the map. k, rel: the SLAM keyframe and our pose in its frame (rel is the
        odometry pose itself before the first keyframe), kept so the scan can be redrawn when the graph moves."""
        R = body_rotation(obs.roll, obs.pitch, obs.yaw)
        if self.beam_dirs is None:
            self.beam_dirs, self.mount = obs.lidar_dirs[self.beams], np.asarray(obs.lidar_mount, float)
        rng = obs.lidar_ranges[self.beams]
        self.carve(obs.pos, R, rng, obs.range_down, self.tick)
        self.scans.append((k, np.r_[obs.pos, obs.yaw] if rel is None else rel, obs.roll, obs.pitch,
                           rng.astype(np.float16), obs.range_down, self.tick, flown))
        here = self.cell(obs.pos)
        if self.rescue_target is not None and obs.gps is None:     # not under open sky
            # Straight up is the LiDAR's blind spot (props). Take the column over us as open up to the roof the
            # steepest beams report, at most 4 m, so a shaft is climbed where we are, not around through cells
            # seen from its walls (seed 6: 53 s for 8 m, with 16 m of open air overhead). Only never-seen
            # cells, and only weakly free: one LiDAR hit makes rock of them again. Not into the roof's 0.8 m
            # suction, and not above the survivor's level: seed 6 once climbed the shaft past it to the roof,
            # was drawn up into a crack there and left the course.
            # Only with room beside us: a ledge right over us stays out of the beams' sight until we touch it,
            # and in a crack the walls close in overhead. Seed 0 climbed such a column beside the open shaft at
            # 1.4 m/s into rock 0.7 m up (1.67 m/s hit, walls 0.8 m away). Where it narrows, what we only
            # assumed over us is unknown again, so the path goes round through cells we have seen.
            p = obs.lidar @ R.T
            p = p[(p[:, 2] > -0.3) & (p[:, 2] < 1.5)]
            room = float(np.hypot(p[:, 0], p[:, 1]).min()) if len(p) else np.inf
            g = np.stack(np.meshgrid([-1, 0, 1], [-1, 0, 1], np.arange(1, 9), indexing="ij"), -1).reshape(-1, 3)
            col = here + g
            col = col[self.inside(col)]
            top = int(min(self.roof_gap - 1.5, 4.0, self.rescue_target[2] + 1.0 - obs.pos[2]) / RES)
            if room < 1.0 or ASSUME_TRIM:
                # Seed 3: a tick without the roof assumed 3 m of open air through it, and the frontier on top
                # kept us climbing into it. Cells over the limit the roof now sets are unknown again.
                keep = room >= 1.0
                col = col[self.assumed[tuple(col.T)] & (self.L[tuple(col.T)] == -MISS)     # not since measured
                          & ~(keep & (col[:, 2] - here[2] <= max(top, 0)))]
                i = tuple(col.T)
                self.known[i], self.L[i], self.assumed[i] = False, 0, False
            # The column goes over the roomiest spot in sight within 3 m, not over us: seed 0 climbed the shaft
            # along its east wall (0.5-1.0 m clear, 0.5-1.5 m/s, 31 s) while the way back came down its middle
            # 4 m west (over 1.2 m clear, 2.2 m/s). The beams also see that column's sides up to its distance.
            off, open_ = self.roomiest(p)
            centre = self.cell(obs.pos + [off[0], off[1], 0.0])
            col = centre + g
            col = col[self.inside(col)]
            if open_ >= 1.2 and top >= 2:
                col = col[(col[:, 2] - centre[2] <= top) & ~self.known[tuple(col.T)]]
                if len(col):
                    i = tuple(col.T)
                    self.known[i], self.L[i], self.assumed[i] = True, -MISS, True
                    self.lo = np.minimum(self.lo, col.min(0))
                    self.hi = np.maximum(self.hi, col.max(0))

    def carve(self, pos, R, rng, range_down, tick, surface=True):
        """One scan's free space and rock into the log-odds map, from pose (pos, R); rng: the mapping beams."""
        origin = pos + R @ self.mount
        dirs = self.beam_dirs @ R.T
        rng = rng.astype(float)
        hit = rng <= MAP_R
        # No return is grazing rock, a dropout or far away: carve nothing rather than through a wall.
        reach = np.where(hit, rng - 0.5, np.where(np.isfinite(rng), MAP_R - 0.5, 0.0))
        ts = np.arange(0.25, MAP_R, RES * 0.7)
        free = (origin + dirs[:, None, :] * ts[None, :, None])[ts[None, :] < reach[:, None]]
        hits = origin + dirs[hit] * rng[hit, None]
        if np.isfinite(range_down):
            down = -R[:, 2]
            floor_ray = np.arange(0.25, max(0.25, range_down - 0.3), RES * 0.7)
            free = np.vstack([free, pos + floor_ray[:, None] * down])
            hits = np.vstack([hits, pos + range_down * down])
        if surface:
            keys, keep = np.unique(np.floor(hits / 0.25).astype(int), axis=0, return_index=True)
            for key, point in zip(keys, hits[keep]):
                key = tuple(key)
                old, count, _ = self.surface.get(key, (point, 0, tick))
                count = min(count + 1, 8)
                self.surface[key] = (old + (point - old) / count, count, tick)
        for pts, step in ((free, -MISS), (hits, HIT)):
            c = self.cell(pts)
            c = c[self.inside(c)]
            if not len(c):
                continue
            i = tuple(c.T)
            self.L[i] = np.clip(self.L[i].astype(np.int16) + step, L_MIN, L_MAX)
            self.known[i] = True
            self.lo = np.minimum(self.lo, c.min(0))
            self.hi = np.maximum(self.hi, c.max(0))
        here = self.cell(pos)
        if self.inside(here):
            self.L[tuple(here)] = L_MIN          # we are flying here, so it is free
            self.known[tuple(here)] = True

    def redraw(self):
        """The SLAM graph moved keyframes (a loop closed): draw every scan again from where its keyframe
        is now, so map, breadcrumbs and pose agree. Columns assumed open over us stay as they were."""
        x = self.slam.g.x
        self.L[:], self.known[:], self.flown[:], self.searched[:] = 0, False, False, False
        self.surface = {}
        self.lo, self.hi = np.array(self.shape) - 1, np.zeros(3, int)
        # A scan costs ~20-40 ms to draw: the last 20 s in full, older ones thinned to REDRAW_N in all (neighbouring
        # scans see the same rock 0.1 s apart).
        thin = max(1, len(self.scans) // REDRAW_N)
        for n, (k, rel, roll, pitch, rng, down, tick, flown) in enumerate(self.scans):
            pose = compose(x[k], rel) if k >= 0 else rel
            if n % thin == 0 or self.tick - tick < 200:
                R = body_rotation(roll, pitch, pose[3])
                self.carve(pose[:3], R, rng, down, tick, surface=self.tick - tick < 30)
            if flown:
                here = self.cell(pose[:3])
                if self.inside(here):
                    self.flown[tuple(here)] = True
                self.mark_searched(pose[:3], pose[3])
        col = np.argwhere(self.assumed & ~self.known)
        if len(col):
            i = tuple(col.T)
            self.known[i], self.L[i] = True, -MISS
            self.lo, self.hi = np.minimum(self.lo, col.min(0)), np.maximum(self.hi, col.max(0))
        self.drawn = x.copy()

    @staticmethod
    def roomiest(p, reach=3.0):
        """The horizontal offset within reach with the most room to the returns p (relative to us, world axes),
        and that room. Room over 2 m counts as 2 m, then the nearest spot wins. The straight line there must
        pass 0.3 m clear of every return, so a spot behind rock is never chosen."""
        h = p[:, :2]
        if not len(h):
            return np.zeros(2), np.inf
        g = np.stack(np.meshgrid(*[np.arange(-reach, reach + 1e-6, 0.25)] * 2, indexing="ij"), -1).reshape(-1, 2)
        dist = np.hypot(g[:, 0], g[:, 1])
        g, dist = g[dist <= reach], dist[dist <= reach]
        tree = cKDTree(h)
        room = tree.query(g)[0]
        steps = np.linspace(0.25, 1.0, 12)[:, None, None]
        line = tree.query((steps * g).reshape(-1, 2))[0].reshape(len(steps), -1)
        clear = ((line >= 0.3) | (steps[:, :, 0] * dist < 0.5)).all(0)       # our own spot may be tight
        score = np.where(clear, np.minimum(room, 2.0) - 0.1 * dist, -np.inf)
        k = int(np.argmax(score))
        return g[k], room[k]

    def mark_searched(self, pos, yaw):
        ok = (np.abs(wrap(self.cone_az - yaw)) <= SEARCH_FOV) | self.cone_below
        c = self.cell(pos) + self.cone[ok]
        c = c[self.inside(c)]
        self.searched[tuple(c.T)] = True

    def surveyed_goal(self):
        """SEARCH_FACE: the floor cell we were heading to survey has been seen; no need to fly on to it."""
        if not (SEARCH_FACE and self.searching and self.info.get("target_error_m", 0.0) >= SEARCH_R and self.target is not None):
            return False
        c = self.cell(self.target)
        return bool(self.inside(c) and self.searched[tuple(c)])

    # ---------------------------------------------------------------- planning
    def plan(self, obs, home=False):
        """Cheapest path to a search target (or home). Returns (path, target, home_cost)."""
        lo, hi = np.maximum(self.lo - 1, 0), np.minimum(self.hi + 2, self.shape)
        sl = tuple(slice(a, b) for a, b in zip(lo, hi))
        known = self.known[sl]
        # Gaps between speleothems can be narrower than a voxel; where we have flown, we can fly again.
        free = (known & (self.L[sl] <= 0)) | self.flown[sl]
        occupied = known & (self.L[sl] > 0)
        rock = ndimage.maximum_filter(occupied, size=(3, 3, 1))
        if self.rescue_target is not None:
            # One cell of lateral tolerance closes gaps between beams on a continuous surface.
            z = np.arange(free.shape[2], dtype=np.float32)
            floor = np.maximum.accumulate(np.where(rock, z, -np.inf), axis=2)
            ceiling = np.minimum.accumulate(np.where(rock, z, np.inf)[:, :, ::-1], axis=2)[:, :, ::-1]
            measured_course = ((z - floor) * RES < 30) & ((ceiling - z) * RES < 30)
            course = measured_course.copy()
            box = self.info.get("staging_box")
            if home and box is not None:
                axes = [(np.arange(a, b) + 0.5) * RES + o for a, b, o in zip(lo, hi, self.origin)]
                masks = [(v >= low) & (v <= high) for v, low, high in zip(axes, box[0], box[1])]
                course |= masks[0][:, None, None] & masks[1][None, :, None] & masks[2][None, None, :]
            course |= self.flown[sl] | self.assumed[sl]     # its roof is out of sight, not missing
            if FLOWN_UP:
                # The referee's test is a ray straight up and one straight down from the drone (sim.py
                # check_course). Where we flew, rock was within 30 m above, so every free cell over it, up to the
                # next rock, has that rock nearer still: on course too, given a floor measured within 30 m below.
                # In the tall lower shaft (roof ~33 m over its floor, out of the beams' sight) only flown and
                # assumed cells were course, so from the top of a climb the path to the incline went 8-11 m back
                # down to the flown track and up again (22 of 27 recent telemetry runs, ~20 s each).
                flown = self.flown[sl]
                over = flown.copy()
                passable = known & (self.L[sl] <= 0)
                lift = np.zeros(over.shape, np.int16)       # cells over the column's flown top
                for k in range(1, over.shape[2]):
                    over[:, :, k] |= over[:, :, k - 1] & passable[:, :, k]
                    lift[:, :, k] = np.where(flown[:, :, k], 0, lift[:, :, k - 1] + 1)
                floor_ok = (z - floor) * RES < 30
                course |= over & floor_ok
                if LAT_R > 0:
                    # The roof of a tall shaft stays out of the beams' sight; only the columns we flew under count,
                    # so from the top of a climb the path to a ledge 3-6 m aside went 8-12 m back down to where
                    # an overhang had been seen and up again (13 of 21 runs of 264ebef8 dipped, ~30 s each).
                    # Air beside such a column, LAT_LIFT or more over its flown top, shares its roof: a roof rising
                    # under half as fast as we move aside keeps the referee's ray within 30 m. Box, not disk.
                    r = int(round(LAT_R / RES))
                    src = over & ~flown & (lift * RES >= LAT_LIFT) & floor_ok
                    course |= ndimage.maximum_filter(src, size=(2 * r + 1, 2 * r + 1, 1)) & passable & floor_ok
            # Paths keep to the course; the straight line from where we are to a point on one may clip a
            # cell beside it. Without this margin the aim point stopped 0.5 m ahead for 70 s of seed 1's
            # 230 s outbound (21 s of them climbing the shaft at 0.5 m/s). The sim allows 1 s off course.
            self.course_lo, self.course_mask = lo, ndimage.binary_dilation(course, np.ones((3, 3, 3), bool))
            free &= course
        rock_clear = ndimage.distance_transform_edt(~(known & (self.L[sl] > 0))) * RES
        # Global occupancy preserves explored routes; recent returns determine local body clearance.
        points = np.array([p for p, n, tick in self.surface.values() if n >= 2 and self.tick - tick < 30])
        self.surface_tree = None
        if len(points):
            self.surface_tree = cKDTree(points)
            cells = np.argwhere(free)
            centres = self.world(cells + lo)
            gap = self.surface_tree.query(centres, distance_upper_bound=1.5)[0]
            rock_clear[tuple(cells.T)] = np.minimum(rock_clear[tuple(cells.T)], gap)
            margin = np.where(np.linalg.norm(centres - obs.pos, axis=1) < 1.5, 0.28, 0.35)
            free[tuple(cells[gap < margin].T)] = False
        height = np.arange(free.shape[2], dtype=np.float32)
        roof = np.minimum.accumulate(np.where(rock, height, np.inf)[:, :, ::-1], axis=2)[:, :, ::-1]
        roof_gap = (roof - height) * RES
        # Rescue paths keep 1.5 m off rock where they can: under 1.1 m the side cap slows us (32-37 s of a
        # 178 s outbound), and with 1.0 m paths took the bottom of a slot whose top is twice as wide (seed 0
        # hit 0.99 m/s there, seeds 0 and 3 lost 15 s against the way back).
        room = 1.5 if self.rescue_target is not None else 1.0
        cost = np.where(free, 1.0 + 6.0 * np.maximum(room - rock_clear, 0)
                        + 20.0 * np.maximum(1.2 - roof_gap, 0), np.inf)
        start = self.cell(obs.pos) - lo
        if not np.all((start >= 0) & (start < free.shape)):
            return [], None, np.inf
        # Quantisation/drift can put our centre in a blocked voxel. Join a nearby safe cell only
        # when the live scan certifies the short segment; never carve a passage through rock.
        if not np.isfinite(cost[tuple(start)]):
            cells = np.argwhere(np.isfinite(cost))
            places = self.world(cells + lo)
            distance = np.linalg.norm(places - obs.pos, axis=1)
            order = np.argsort(distance)
            for k in order[:40]:
                if distance[k] > 1.5:
                    break
                d = (places[k] - obs.pos) / max(distance[k], 1e-6)
                if self.free_ahead(obs, d[None])[0] > distance[k] + 0.25:
                    start = cells[k]
                    break
            else:
                return [], None, np.inf
            if not np.isfinite(cost[tuple(start)]):
                return [], None, np.inf
        starts, prefix = [tuple(start)], []
        if COMMIT_M > 0 and not home and self.mode == "explore" and len(self.path) > self.path_i + 1:
            # A second start COMMIT_M along the route we are on: the new route runs on from there unless starting
            # here saves more than that. 13-19 replans per outbound re-routed the first metres toward a goal in the
            # same direction and swung the aim >30 deg; a goal behind us still starts from here.
            P, j, run = self.path, self.path_i, 0.0
            while j + 1 < len(P) and run < COMMIT_M:
                run += float(np.linalg.norm(P[j + 1] - P[j]))
                j += 1
            cj = self.cell(P[j]) - lo
            if np.all((cj >= 0) & (cj < free.shape)) and np.isfinite(cost[tuple(cj)]) and tuple(cj) != tuple(start)                     and self.line_clear(obs.pos, P[j]):
                starts.append(tuple(cj))
                prefix = [np.array(q, float) for q in P[self.path_i:j]]
        mcp = MCP_Geometric(cost, fully_connected=True, sampling=(1.0, 1.0, Z_COST))
        acc, _ = mcp.find_costs(starts)

        def route(end):
            cells = mcp.traceback(tuple(end))
            if SHORTCUT:
                cells = self.shortcut(np.array(cells), cost, rock_clear)
            pts = [self.world(np.array(c) + lo) for c in cells]
            return prefix + pts if prefix and tuple(cells[0]) == starts[-1] else pts

        hc = self.cell(self.land_spot) - lo
        home_path, home_cost = [], np.inf
        if np.all((hc >= 0) & (hc < free.shape)) and np.isfinite(acc[tuple(hc)]):
            home_path = self.trace(mcp, hc, lo)
            home_cost = float(sum(np.linalg.norm(a - b) for a, b in zip(home_path, home_path[1:])))
        if home:
            return home_path, self.land_spot, home_cost

        # Frontier: free next to never-seen. Floor: free right above rock, not yet searched.
        unknown = ~known
        nb = np.zeros_like(free)
        for ax in range(3):
            for s in (1, -1):
                nb |= np.roll(unknown, s, axis=ax) & np.roll(unknown, 2 * s, axis=ax) & np.roll(unknown, 3 * s, axis=ax)
        # Isolated holes between beams are not unexplored tunnel mouths.
        unknown_count = ndimage.convolve(unknown.astype(np.uint8), np.ones((3, 3, 3), dtype=np.uint8), mode="constant")
        frontier = free & nb & (unknown_count >= 9)  # a flat unexplored face contributes exactly nine neighbours
        if self.rescue_target is not None:
            # The column assumed open over us has no measured roof yet; its top is still worth a look, the one
            # way to see up a shaft (seed 6 circled one for 50 s through the cells seen from its walls). Only
            # the top: its sides are nearer, and aiming 1.5 m up made a 0.3 m/s climb.
            frontier &= measured_course | (self.assumed[sl] & np.roll(unknown, -1, axis=2))
        below = np.roll(known & (self.L[sl] > 0), 1, axis=2)
        floor = free & below & ~self.searched[sl]
        cand = (frontier if self.rescue_target is not None else frontier | floor) & np.isfinite(acc)
        if self.rescue_target is not None and self.searching:
            # The hint and our odometry can disagree by more than the detector's range.
            # Reuse camera coverage to visit nearby ground we have not actually surveyed.
            cells = np.argwhere(floor & np.isfinite(acc))
            radius = max(12.0, self.info.get("target_error_m", 0.0) + 0.02 * self.odo)
            cells = cells[np.linalg.norm(self.world(cells + lo) - self.rescue_target, axis=1) < radius]
            if len(cells):
                cand[:] = False
                cand[tuple(cells.T)] = True
        if self.rescue_target is not None and not self.searching:
            goal = self.cell(self.rescue_target) - lo
            if np.all((goal >= 0) & (goal < free.shape)) and np.isfinite(acc[tuple(goal)]):
                return route(goal), self.rescue_target, home_cost
            # The survivor stands on rock: the exact hint voxel need not be flyable.
            # Approach the closest reachable free cell, within the detector's range.
            cells = np.argwhere(np.isfinite(acc))
            places = self.world(cells + lo)
            distance = np.linalg.norm(places - self.rescue_target, axis=1)
            if len(distance) and distance.min() < 3.0:
                k = int(np.argmin(distance))
                return route(cells[k]), places[k], home_cost
        self.stats = {"frontier": int(frontier.sum()), "floor": int(floor.sum()), "reach": int(cand.sum())}
        lab, n = ndimage.label(cand, structure=np.ones((3, 3, 3)))
        if n == 0:
            return [], None, home_cost
        sizes = ndimage.sum(cand, lab, index=np.arange(1, n + 1))
        cand &= np.isin(lab, np.flatnonzero(sizes >= 3) + 1)
        idx = np.argwhere(cand)
        self.stats["clustered"] = len(idx)
        if not len(idx):
            return [], None, home_cost
        pos = self.world(idx + lo)
        keep = np.ones(len(idx), bool)
        if self.spent_regions:
            # A failed search on one level must not discard a passage above it.
            keep &= np.linalg.norm(pos[:, None] - np.array(self.spent_regions)[None], axis=2).min(1) > 8.0
        if self.blacklist:
            keep &= np.linalg.norm(pos[:, None, :] - np.array(self.blacklist)[None], axis=2).min(1) > 2.5
        if self.roofs:      # a roof that pulled us in: frontiers at or above it nearby lie under it, out of the beams' sight
            R = np.array(self.roofs)
            near = np.linalg.norm(pos[:, None, :2] - R[None, :, :2], axis=2) < R[None, :, 3]
            keep &= ~(near & (pos[:, None, 2] > R[None, :, 2] - 1.0)).any(1)
        self.stats["kept"] = int(keep.sum())
        if not keep.any():
            return [], None, home_cost
        idx, pos = idx[keep], pos[keep]
        score = acc[tuple(idx.T)] * RES
        if self.rescue_target is not None:
            # Clearance penalties choose the safe path, not how much unexplored progress is worth. At 0.2 a frontier
            # 13 m nearer the hint beat the top of the shaft we were climbing although its route went 9 m back down
            # and up a parallel chimney (seed 6, t 141-156 s); TRAVEL_W trades travel against pull outbound.
            score *= 0.2 if self.searching else TRAVEL_W
            error = self.info.get("target_error_m", 0.0)
            trust = max(0.0, 1.0 - error / 20.0)
            delta = pos - self.rescue_target
            delta[:, 2] *= 0.4
            pull = np.linalg.norm(delta, axis=1)
            if self.searching and error > 0:
                # The survivor is anywhere within the hint's error of it, as likely at the edge of that ball as
                # near its middle: no pull inside it, so the nearest unsurveyed floor goes first. Outside it
                # only drift could put the survivor (seed 2 at 20 m: 120 s sweeping floor 32 m from the hint
                # after passing 8 m from the survivor).
                pull = np.maximum(np.linalg.norm(pos - self.rescue_target, axis=1) - error, 0.0)
            score += 2.0 * pull
            # No penalty for leaving our current height: it held the drone on whatever level it had dropped
            # to. Small clusters are mostly LiDAR shadow on chamber floors, not tunnel mouths (seed 0: a
            # 14-19-cell floor pocket beat the 76-89-cell passage up to the survivor for 60 s).
            score += 10.0 * (sizes[lab[tuple(idx.T)] - 1] < 30)
            score += 30.0 * np.maximum(1.0 - rock_clear[tuple(idx.T)], 0.0)
            # Giving back height already gained toward the survivor's level does cost (seed 6: climbing the
            # shaft below the survivor, a floor pocket 7 m down ranked third, 4 points behind). Unlike the
            # old height penalty this never discourages moving toward that level. Trust it less when the
            # hint itself may be metres off.
            gap = abs(obs.pos[2] - self.rescue_target[2])
            score += 1.5 * trust * np.maximum(np.abs(pos[:, 2] - self.rescue_target[2]) - gap, 0.0)
        if self.team_blocks:    # a teammate has been there: leftovers, worth it only when nothing fresh is near
            blocks = np.floor(pos / BLOCK).astype(int)
            score = score + TEAM_COST * np.array([tuple(b) in self.team_blocks for b in blocks])
        if self.claims:     # teammate's area: allowed (to help out), but only if nothing else is near
            d = np.linalg.norm(pos[:, None, :] - np.array(self.claims)[None], axis=2).min(1)
            score = score + CLAIM_COST * (d < CLAIM_R)
        if self.target is not None:      # a little hysteresis so we don't flip between equal targets
            score = score - HOLD_BONUS * (np.linalg.norm(pos - self.target, axis=1) < HOLD_R)
        k = int(np.argmin(score))
        if self.rescue_target is not None:
            # The winning cell sits on the rim of its frontier face, nearest the survivor: chosen targets had
            # 1.0-1.2 m to rock, so paths led along walls (13% of outbound time within 0.8 m of rock, 4-8% coming
            # back). Aim at the most open cell of that face within 3 m instead. Scoring openness as well changed
            # which way we went: away from the overhang that the shaft is left over (seed 0: 45 s in the shaft).
            face = np.flatnonzero((lab[tuple(idx.T)] == lab[tuple(idx[k])]) & (np.linalg.norm(pos - pos[k], axis=1) < 3.0))
            room = np.minimum(rock_clear[tuple(idx[face].T)], 2.0)
            face = face[room >= room.max() - 0.25]
            k = int(face[np.argmin(score[face])])
        return route(idx[k]), pos[k], home_cost

    @staticmethod
    def shortcut(cells, cost, rock_clear, reach=24):
        """String-pull a grid route (cell indices) into straight runs, keeping its vertex count. In open tunnels many
        grid routes cost the same, and each 1.5 s replan picked another: where the route stepped between 0.5 m layers
        moved from replan to replan, so the 4 m aim point flipped up and down and the climb command changed sign 47-64
        times a minute outbound (rc_* telemetry, about half of them outside the shaft). A straight run from vertex i to
        j (at most reach cells, 12 m, on) replaces the route between them when every cell under it (0.125 m steps) is passable,
        costs no more than the dearest cell of the route it replaces, and keeps as far from rock as that route did
        (up to the planner's 1.5 m), so no corner is cut nearer rock or under a lower roof than the planner chose."""
        n = len(cells)
        if n < 3:
            return cells
        cc, rc = cost[tuple(cells.T)], rock_clear[tuple(cells.T)]
        out, i = [cells[0].astype(float)], 0
        while i < n - 1:
            j = min(n - 1, i + reach)
            while j > i + 1:
                a, b = cells[i].astype(float), cells[j].astype(float)
                m = int(np.ceil(np.linalg.norm(b - a) / 0.25)) + 1
                q = tuple(np.rint(a + np.linspace(0.0, 1.0, m)[:, None] * (b - a)).astype(int).T)
                c = cost[q]
                if np.isfinite(c).all() and c.max() <= cc[i:j + 1].max() + 1e-6 \
                        and rock_clear[q].min() >= min(1.5, rc[i:j + 1].min()) - 0.05:
                    break
                j -= 1
            out += list(cells[i] + np.linspace(0.0, 1.0, j - i + 1)[1:, None] * (cells[j] - cells[i]).astype(float))
            i = j
        return np.array(out)

    def trace(self, mcp, end, lo):
        return [self.world(np.array(c) + lo) for c in mcp.traceback(tuple(end))]

    # ---------------------------------------------------------------- motion
    def free_ahead(self, obs, dirs):
        """Distance to the nearest LiDAR point inside a 0.7 m corridor along each direction (rows of dirs)."""
        db = dirs @ body_rotation(obs.roll, obs.pitch, obs.yaw)      # each row R.T @ d: into the body frame
        pts = obs.lidar
        proj = pts @ db.T
        lat2 = (pts * pts).sum(1)[:, None] - proj ** 2
        width = 0.3 if self.rescue_target is not None else 0.7
        near = np.where((proj > 0.3) & (lat2 < width ** 2), proj, np.inf).min(0)
        if self.rescue_target is not None:
            measured = obs.lidar_dirs[np.isfinite(obs.lidar_ranges)]
            covered = (measured @ db.T).max(0) >= np.cos(np.radians(6)) if len(measured) else np.zeros(len(dirs), bool)
            near = np.where(covered, near, 0.0)  # a blind direction is not open air
        return np.minimum(near, self.info["lidar_max_range"])

    def steer(self, obs, d):
        """Path heading blocked (drift moves old map cells onto rock, gaps narrower than a voxel):
        take the heading closest to it that is clear for 2 m."""
        h, e = np.arctan2(d[1], d[0]), np.arcsin(np.clip(d[2], -1, 1))
        a, b = np.meshgrid(np.radians([0, 25, -25, 50, -50, 75, -75]), np.radians([0, 25, -25, 50, -50]))
        el = np.clip(e + b.ravel(), -1.2, 1.2)
        az = h + a.ravel()
        dirs = np.stack([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)], 1)
        free = self.free_ahead(obs, dirs)
        ok = free >= 2.0
        k = int(np.argmax(np.where(ok, dirs @ d, -2.0))) if ok.any() else int(np.argmax(free))
        return dirs[k], free[k]

    def avoid(self, obs):
        pts = obs.lidar
        d = np.linalg.norm(pts, axis=1)
        radius = 0.7 if self.rescue_target is not None else 1.4
        close = (d > 0.25) & (d < radius)
        if not close.any():
            return np.zeros(3)
        # Weighted mean direction away from close rock, strength set by the closest point, so the push
        # doesn't grow with the number of LiDAR beams.
        w = (radius - d[close]) / radius
        away = -(pts[close] / d[close, None] * w[:, None]).sum(0)
        n = np.linalg.norm(away)
        if n < 1e-9:
            return np.zeros(3)
        gain = 0.8 if self.rescue_target is not None else 2.5
        return body_rotation(obs.roll, obs.pitch, obs.yaw) @ (gain * w.max() * away / n)

    def climb_cap(self, obs):
        """Fastest safe climb. Ceiling suction near the roof leaves the autopilot almost nothing to brake
        with, so slow down when rock is overhead; the beams reach only 45 deg up, so the steepest returns
        stand in for the roof (a wall close beside us looks like one too, hence the 0.3 m/s floor)."""
        p = obs.lidar @ body_rotation(obs.roll, obs.pitch, obs.yaw).T
        m = (p[:, 2] > 0.2) & (np.hypot(p[:, 0], p[:, 1]) < 2.0 * p[:, 2])
        if len(p) >= 8 and m.any():
            # A vertical wall can have returns above us without being a low ceiling. Fit each patch over
            # 0.9 m, not the nearest few returns: those all lie on one LiDAR ring, a line whose "normal" is
            # arbitrary, so a shaft wall read as a roof 1.1 m up (seed 6: 21 m of open shaft above).
            d, nb = cKDTree(p).query(p[m], k=64, distance_upper_bound=0.9)
            w = np.isfinite(d)[:, :, None].astype(float)
            q = p[np.minimum(nb, len(p) - 1)]
            n = w.sum(1)
            mu = (w * q).sum(1) / n
            q = (q - mu[:, None]) * w
            ev, axes = np.linalg.eigh(np.einsum("nki,nkj->nij", q, q))
            normals = axes[:, :, 0]
            # Flat (thin across the normal) and two-dimensional (spans more than one ring).
            ceiling = (n[:, 0] >= 6) & (ev[:, 0] < 0.2 * ev[:, 1]) & (ev[:, 1] > 0.1 * ev[:, 2]) & (np.abs(normals[:, 2]) > 0.6)
            projected = np.einsum("ij,ij->i", normals, mu) / np.where(np.abs(normals[:, 2]) > 1e-6, normals[:, 2], np.inf)
            # A patch metres to the side cannot certify the ceiling over our head. Bound
            # extrapolation to the measured patch: sloping side rock otherwise invents a low roof.
            projected = np.maximum(projected, mu[:, 2] - 0.3)
            ceiling &= projected > 0.15
            up = float(projected[ceiling].min()) if ceiling.any() else np.inf
        else:
            up = float(p[m, 2].min()) if m.any() else np.inf
        if ROOF_MEM > 0:
            # The roof patches drop out for a tick or read metres high once the walls close in (the beams stop
            # 33 deg up): seed 3 saw its roof 1.1-1.6 m up, read none for a tick, climbed at 1.5 m/s and the
            # suction took it (1.24 m/s). Rock does not move: keep what was seen over this spot. The second
            # lowest reading, so one stray low patch does not ground us.
            R = self.roofs_seen
            if np.isfinite(up):
                R = np.vstack([R, [obs.pos[0], obs.pos[1], obs.pos[2] + up, obs.t]])
            R = self.roofs_seen = R[obs.t - R[:, 3] < ROOF_MEM]
            z = np.sort(R[np.hypot(R[:, 0] - obs.pos[0], R[:, 1] - obs.pos[1]) < 1.0, 2])
            if len(z) >= 2:
                up = min(up, z[1] - obs.pos[2])
        # The roof straight over us is out of the beams' sight; the patches above miss it some ticks, and one
        # such tick let a climb start under a roof 1 m up that suction then pulled us into at 1.75 m/s (seed 0).
        # The map holds that roof from when it was ahead of us.
        c = self.cell(obs.pos)
        self.roof_map = np.inf
        if self.inside(c):
            col = slice(c[2] + 1, c[2] + 9)                       # 4 m up
            rock = np.flatnonzero(self.known[c[0], c[1], col] & (self.L[c[0], c[1], col] > 0))
            if len(rock):
                self.roof_map = self.origin[2] + (c[2] + 1 + rock[0]) * RES - obs.pos[2]
                up = min(up, self.roof_map)
        self.roof_gap = up
        # Rock above us to the side: a wall leaning in over the climb runs on into the blind cone, where no
        # beam follows it. Seed 3 climbed the shaft at 1.5 m/s along such a wall (roof "none", nearest return
        # 1.2 -> 0.5 m in 0.9 s); wall turbulence took it to 2.15 m/s and it hit at 1.75 m/s. Brake to stop
        # 0.8 m short of any rock we climb toward, at the roof's 1.5 m/s^2; 0.5 m/s still creeps past.
        d = np.linalg.norm(p, axis=1)
        rise = p[:, 2] / np.maximum(d, 1e-9)
        above = np.flatnonzero(rise > 0.2)
        self.lean, self.lean_away = np.inf, np.zeros(2)
        if len(above):
            caps = np.sqrt(3.0 * np.maximum(d[above] - 0.8, 0.0)) / rise[above]
            i = above[np.argmin(caps)]
            self.lean = max(0.5, caps.min())
            self.lean_away = -p[i, :2] / max(np.hypot(*p[i, :2]), 1e-9)      # out from under it
        return min(1.5, np.sqrt(3.0 * max(up - 1.2, 0.0)), self.lean)

    def line_clear(self, a, b):
        n = max(2, int(np.linalg.norm(b - a) / 0.2) + 1)
        points = np.linspace(a, b, n)[1:]
        cells = self.cell(points)
        if not self.inside(cells).all() or not (self.known[tuple(cells.T)] & (self.L[tuple(cells.T)] <= 0)).all():
            return False
        if self.course_mask is not None:
            q = cells - self.course_lo
            if not ((q >= 0) & (q < self.course_mask.shape)).all() or not self.course_mask[tuple(q.T)].all():
                return False
        return self.surface_tree is None or (self.surface_tree.query(points)[0] >= 0.3).all()

    def floor_dist(self, obs):
        return obs.range_down if np.isfinite(obs.range_down) else self.info["rangefinder_max_range"]

    @staticmethod
    def gust(obs):
        """Sideways push of the air over the last tick, m/s^2, from the IMU. The thrust is along the body's z axis, so
        the specific force turned level, less the thrust's share, is gust and drag (error ~0.3: bias, tilt x lift)."""
        if obs.imu is None or not len(obs.imu):
            return 0.0
        f = np.asarray(obs.imu)[:, 1:4].mean(0)
        R = body_rotation(obs.roll, obs.pitch, 0.0)
        return float(np.hypot(*((R @ f)[:2] - f[2] * R[:2, 2])))

    def follow(self, obs, v_cap=V_MAX):
        if self.rescue_target is not None:
            return self.follow_rescue(obs, v_cap)
        P = self.path
        near = range(self.path_i, min(self.path_i + 8, len(P)))
        self.path_i = min(near, key=lambda i: np.linalg.norm(P[i] - obs.pos))
        # Look up to 3 points ahead, but within 3 m: breadcrumbs are 2 m apart, map cells 1 m.
        k = min(self.path_i + 1, len(P) - 1)
        while k + 1 < len(P) and k < self.path_i + 3 and np.linalg.norm(P[k + 1] - obs.pos) < 3.0:
            k += 1
        while k > self.path_i + 1 and not self.line_clear(obs.pos, P[k]):
            k -= 1
        look = P[k]
        to = look - obs.pos
        dist = np.linalg.norm(to)
        if dist < 1e-6:
            return np.zeros(3)
        d = to / dist
        # Near-wall turbulence pushes sideways too, where the brake-distance limit below doesn't look.
        rock = float(np.linalg.norm(obs.lidar, axis=1).min()) if len(obs.lidar) else np.inf
        v_cap = min(v_cap, 0.6 + 1.5 * max(rock - 0.5, 0.0))
        free = self.free_ahead(obs, d[None])[0]
        if free < min(2.0, dist - 0.5):          # rock before the look point (not the floor we land on)
            d, free = self.steer(obs, d)
        speed = min(v_cap, max(0.4, np.sqrt(2 * BRAKE * max(free - 1.0, 0.0))))
        if d[2] > 0:                    # keep the heading, so a slow climb doesn't fly us into the slope
            speed = min(speed, self.climb / d[2])
        if self.mode == "return":       # arrive at the landing spot instead of overshooting it
            speed = min(speed, 0.8 * np.linalg.norm(P[-1] - obs.pos) + 0.3)
        return speed * d

    def follow_rescue(self, obs, v_cap):
        near = range(self.path_i, min(self.path_i + 12, len(self.path)))
        self.path_i = min(near, key=lambda i: np.linalg.norm(self.path[i] - obs.pos))
        look = min(RESCUE_LOOK, LOOK_MIN + LOOK_S * np.linalg.norm(obs.vel)) if LOOK_ADAPT else RESCUE_LOOK
        k = min(self.path_i + 1, len(self.path) - 1)
        while k + 1 < len(self.path) and np.linalg.norm(self.path[k + 1] - obs.pos) < look \
                and self.line_clear(obs.pos, self.path[k + 1]):
            k += 1
        e = self.path[k] - obs.pos
        if AIM_INTERP and k + 1 < len(self.path):
            # On along the next segment to the look radius: stepping vertex to vertex (0.5 m) moved the aim 6-7 deg
            # 125-139 times a minute outbound, and command steps over 0.5 m/s a tick came 117-146 a minute.
            a, ab = self.path[k] - obs.pos, self.path[k + 1] - self.path[k]
            A, B, C = ab @ ab, a @ ab, a @ a - look * look
            if A > 1e-9 and C < 0:
                s = (-B + np.sqrt(B * B - A * C)) / A
                p = self.path[k] + min(s, 1.0) * ab
                if s > 0 and self.line_clear(obs.pos, p):
                    e = p - obs.pos
        if AXIS_CAP:            # fastest along e that keeps across under v_cap and up/down under 1.5 m/s
            u = e / max(np.linalg.norm(e), 1e-9)
            v_cap = min(v_cap / max(np.hypot(u[0], u[1]), 1e-9), 1.5 / max(abs(u[2]), 1e-9))
        speed = min(v_cap, self.side_cap(obs))
        if LOOK_ADAPT and k < len(self.path) - 1:
            # Speed from the bends ahead, not from how far we can see along the path: stretch the aim along its
            # own line to the distance the PID turns into that speed. The path's end keeps the PID's approach.
            speed = min(speed, self.bend_cap(obs))
            reach = (1.0 + self.flight.kd) * speed / self.flight.kp
            dist = np.linalg.norm(e)
            if dist < reach:
                e = e * (reach / max(dist, 1e-9))
        v = self.flight.update(e, obs.vel, 1.0 / self.info["agent_hz"])
        return v * min(1.0, speed / max(np.linalg.norm(v), 1e-9))

    def bend_cap(self, obs):
        """Fastest speed from which BRAKE_RESCUE still slows us to each bend's own speed, sqrt(A_TURN / curvature),
        by the time we reach it. The heading change over 1.5 m either side of a point smooths the grid's steps."""
        i0 = max(self.path_i - 3, 0)                 # the bend we are in still counts
        P = np.array(self.path[i0:self.path_i + 40])
        if len(P) < 7:
            return np.inf
        a, b = P[3:-3] - P[:-6], P[6:] - P[3:-3]
        la, lb = np.linalg.norm(a, axis=1), np.linalg.norm(b, axis=1)
        turn = np.arccos(np.clip((a * b).sum(1) / np.maximum(la * lb, 1e-9), -1.0, 1.0))
        bend = np.sqrt(A_TURN * 0.5 * (la + lb) / np.maximum(turn, 1e-3))
        s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        along = np.maximum(s[3:-3] - s[self.path_i - i0] + np.linalg.norm(self.path[self.path_i] - obs.pos), 0.0)
        return float(np.min(np.sqrt(bend ** 2 + 2 * BRAKE_RESCUE * along)))

    def side_cap(self, obs):
        """Speed allowed by the nearest rock beside or above us. The floor below is left out: the height
        guards keep us off it, and wall turbulence there is weak (0.3 m/s^2 at 0.7 m). Rock we close on is
        the job of the tube and closing brakes, so this only keeps turbulence and cornering errors
        survivable; full speed from 1.1 m (it was 1.7 m, with the side cap binding 100-170 s a lap).
        Closer than 0.5 m it keeps falling, to 0.6 m/s: wall turbulence there (up to 1.75 m/s^2, 0.5 s gusts)
        pushed a shaft climb 0.5 m/s past its command into the wall (seed 0: 1.34 m/s, seed 4: 1.56 m/s)."""
        p = obs.lidar @ body_rotation(obs.roll, obs.pitch, obs.yaw).T
        p = p[p[:, 2] > -0.45]
        rock = np.linalg.norm(p, axis=1).min() if len(p) else np.inf
        return max(0.6, 1.2 + 3.0 * (rock - 0.5))

    def closing_brake(self, obs, v):
        """Scale v so we could stop (BRAKE_RESCUE) 0.5 m short of the nearest rock, if we are closing on it:
        a wall met at a slant, or the outside of a bend the PID cuts, which the tube brake along v misses.
        The nearest return lies along the wall's normal, so flying parallel to a wall is not closing on it;
        any other return would count our speed along the wall. Below 0.4 m/s a touch is harmless, so we
        never stop dead beside rock. The floor is left to the height guards."""
        p = obs.lidar @ body_rotation(obs.roll, obs.pitch, obs.yaw).T
        p = p[p[:, 2] > -0.45]
        if not len(p):
            return v
        d = np.linalg.norm(p, axis=1)
        i = int(np.argmin(d))
        closing = p[i] @ v / max(d[i], 1e-9)
        allowed = max(0.4, np.sqrt(2 * (WALL_BRAKE or BRAKE_RESCUE) * max(d[i] - 0.5, 0.0)))
        return v * (allowed / closing) if closing > allowed else v

    def blind_climb(self, obs, v, cap=1.5):
        """No faster than a straight climb (cap) while climbing more than 25 deg above the body's horizon.
        The props hide everything above 33 deg from the LiDAR, so rock up ahead shows only once it is about
        a metre away, too late for the tube and closing brakes at cruise speed. Seed 1 climbed at 34 deg
        and 2.9 m/s toward a column assumed open 4 m aside: rock showed 1.3 m off, the 1.54 m/s hit flipped
        the drone. Probed laps spend 11-17 s climbing that steeply above 1.5 m/s."""
        speed = np.linalg.norm(v)
        up = body_rotation(obs.roll, obs.pitch, obs.yaw)[:, 2] @ v
        if speed <= cap or up <= np.sin(np.radians(25.0)) * speed:
            return v
        if BLIND_MAP and self.line_clear(obs.pos, obs.pos + v / speed * BLIND_MAP):
            return v                    # seen as open air earlier (only observed cells count, not assumed ones)
        return v * (cap / speed)

    def map_brake(self, obs, v):
        """Climbing more than 25 deg above the body's horizon, brake for rock the map already holds ahead: the props
        hide it from the LiDAR there (blind_climb), so the tube and closing brakes see it about a metre off. e20 seed 0
        climbed at 40 deg and 1.5 m/s into rock mapped 2.0 m ahead 1.2 s earlier and hit at 1.33 m/s. Search a 20 deg
        cone along v (centre and 8 rays, 0.25 m steps out to MAP_BRAKE) for the first known-rock cell and slow so
        that 1 m/s^2 stops us 0.5 m short of it; never below 0.4 m/s, where a touch is harmless."""
        speed = np.linalg.norm(v)
        up = body_rotation(obs.roll, obs.pitch, obs.yaw)[:, 2] @ v
        if speed <= 0.4 or up <= np.sin(np.radians(25.0)) * speed:
            return v
        u = v / speed
        a = np.cross(u, [0.0, 0.0, 1.0]) if abs(u[2]) < 0.95 else np.cross(u, [1.0, 0.0, 0.0])
        a /= np.linalg.norm(a)
        b = np.cross(u, a)
        k = np.linspace(0.0, 2 * np.pi, 8, endpoint=False)[:, None]
        dirs = np.vstack([u, np.cos(np.radians(20.0)) * u + np.sin(np.radians(20.0)) * (np.cos(k) * a + np.sin(k) * b)])
        r = np.arange(0.5, MAP_BRAKE + 1e-9, 0.25)
        c = self.cell((obs.pos + r[None, :, None] * dirs[:, None, :]).reshape(-1, 3))
        ins = self.inside(c)
        rock = np.zeros(len(c), dtype=bool)
        rock[ins] = self.known[tuple(c[ins].T)] & (self.L[tuple(c[ins].T)] > 0)
        rock = rock.reshape(len(dirs), len(r)).any(axis=0)
        if not rock.any():
            return v
        allowed = max(0.4, np.sqrt(2.0 * max(r[np.argmax(rock)] - 0.5, 0.0)))
        return v * (allowed / speed) if speed > allowed else v

    def escape(self, obs):
        az = np.linspace(-np.pi, np.pi, 32, endpoint=False)
        directions = np.c_[np.cos(az), np.sin(az), np.zeros(len(az))]
        free = self.free_ahead(obs, directions)
        if self.course_mask is not None:
            q = self.cell(obs.pos + directions) - self.course_lo
            inside = np.all((q >= 0) & (q < self.course_mask.shape), axis=1)
            allowed = np.zeros(len(q), dtype=bool)
            allowed[inside] = self.course_mask[tuple(q[inside].T)]
            free[~allowed] = 0.0
        goal = self.land_spot if self.mode == "return" else (self.target if self.target is not None else self.rescue_target)
        delta = goal - obs.pos
        prefer = delta / max(np.linalg.norm(delta), 1e-9)
        k = np.argmax(np.where(free > 1.0, np.minimum(free, 4.0) + 2 * (directions @ prefer), -np.inf))
        return 0.4 * directions[k] if free[k] > 1.0 else np.zeros(3)

    def avoid_mates(self, obs, v):
        """Teammates are thin targets for the LiDAR until a couple of metres away, so use their radio
        positions: no closing faster than 0.5 m/s, and both drift a little to their own right."""
        v = v.copy()
        for m, (p, heard, mode) in self.mates.items():
            if obs.t - heard > 0.5 or mode in ("hold", "descend"):
                continue
            rel = (obs.pos - p)[:2]
            d = np.linalg.norm(rel)
            if d > MATE_R:
                continue
            u = rel / max(d, 1e-6)                  # away from the teammate
            closing = -(v[:2] @ u)
            if closing > 0.5:
                v[:2] += (closing - 0.5) * u
            v[:2] += 0.4 * (MATE_R - d) / MATE_R * np.array([-u[1], u[0]])
        return v

    # ---------------------------------------------------------------- team
    def broadcast(self, obs):
        msg = {"pos": obs.pos, "mode": self.mode, "claim": self.target if self.mode == "explore" else None,
               "seen": [(s["type"], s["pos"], s["n"]) for s in self.team],     # relayed, not just our own
               "sent": [(s["type"], s["pos"]) for s in self.team if s.get("sent")],
               "ok": self.confirmed}
        if self.tick % 20 == 0:
            msg["blocks"] = list(self.blocks)
        return [("all", msg)]

    def receive(self, obs):
        for sender, msg in obs.inbox:
            self.mates[sender] = (msg["pos"], obs.t, msg["mode"])
            self.mate_msg[sender] = msg
            c = msg.get("claim")
            if c is not None and not any(np.linalg.norm(c - x) < 2.0 for x in self.claims):
                self.claims.append(np.array(c))
            for typ, pos, n in msg["seen"]:
                merge(self.team, typ, pos, n)
            for typ, pos in msg.get("sent", ()):       # a teammate already spent budget on it
                merge(self.team, typ, pos, 0)["sent"] = True
            for typ, pos in msg["ok"]:
                if not any(t == typ and np.linalg.norm(p - pos) < SAME_R for t, p in self.confirmed):
                    self.confirmed.append((typ, pos))
            self.team_blocks.update(msg.get("blocks", ()))

    def remember(self, obs):
        for det in obs.detections:
            pos = obs.pos + body_rotation(obs.roll, obs.pitch, obs.yaw) @ det.rel_pos
            if self.rescue_target is not None and det.type == "survivor":
                self.rescue_target = pos
                if np.linalg.norm(det.rel_pos) < 2.0:
                    self.rescued = True
            s = next((s for s in self.mine if s["type"] == det.type and np.linalg.norm(s["pos"] - pos) < SAME_R), None)
            if s is None:
                s = {"type": det.type, "pos": pos, "n": 0}
                self.mine.append(s)
            s["pos"] = (s["pos"] * s["n"] + pos) / (s["n"] + 1)
            s["n"] += 1
            merge(self.team, s["type"], s["pos"], s["n"])

    def reports(self, obs):
        for (typ, pos), ok, _ in obs.report_results:
            pos = np.asarray(pos)
            if ok:
                self.confirmed.append((typ, pos))
            for s in self.team:
                if s["type"] == typ and np.linalg.norm(s["pos"] - pos) < 0.5:
                    s["done"] = True        # accepted or not, don't spend budget on it again
        if not obs.base_link:
            self.link_t = None
            return []
        if self.link_t is None:
            self.link_t = obs.t
        # Teammates holding at home hear each other's "sent" list, but the base link on the way in can come
        # well before a link to them does: report at home, after REPORT_WAIT of base link, or at once when
        # short of battery, since a drone that dies takes its finds with it. Drones go one after another
        # (all of them have a base link from the start), so each hears what the one before sent.
        wait = 0.5 * self.id
        home = self.mode in ("hold", "descend") and obs.t - self.hold_t >= wait
        if obs.t - self.link_t < LINK_GRACE + wait or not (home or self.why == "battery/time"
                                                           or obs.t - self.link_t >= REPORT_WAIT + wait):
            return []
        out = []
        for s in self.unsent():
            s["sent"] = True
            self.my_sent.append((s["type"], s["pos"]))
            out.append((s["type"], s["pos"].tolist()))
        return out

    def unsent(self):
        return [s for s in self.team if not (s.get("done") or s.get("sent") or s["n"] < 2)
                and not any(t == s["type"] and np.linalg.norm(p - s["pos"]) < SAME_R for t, p in self.confirmed)]

    def must_hold(self, obs):
        """Stay up at home while a teammate still out there may not know what we reported.

        The base tells only the reporter what it accepted, and a landed drone goes silent, so a
        teammate arriving later would report the same artifacts again. Waiting costs no lap time: the
        mission ends when the last drone lands, and if that teammate never comes back it fails anyway."""
        if obs.battery < 0.06 or obs.t > self.info["mission_time_s"] - 20:
            return False
        if self.unsent():        # we report from home only, so ours go out first
            return True
        if not self.my_sent:
            return False
        for m in range(self.n):
            msg = self.mate_msg.get(m)
            if m == self.id or (msg and msg["mode"] == "descend"):
                continue
            known = list(msg["ok"]) + list(msg["sent"]) if msg else []
            if not all(any(t == typ and np.linalg.norm(p - pos) < SAME_R for t, p in known) for typ, pos in self.my_sent):
                return True
        return False

    def all_seen(self):
        if self.rescue_target is not None:
            return self.rescued
        return sum(s["n"] >= 2 for s in self.team) >= self.info["n_artifacts"]

    # ---------------------------------------------------------------- step
    def step(self, obs):
        self.tick += 1
        if obs.landed:
            return Command()
        obs = self.dedust(obs)
        if np.isfinite(obs.range_down):
            self.floor_seen = obs.range_down
        self.slam.update(obs)
        if self.enter_i < len(self.approach):
            nav = obs.gps if obs.gps is not None else obs.pos
            goal = self.approach[self.enter_i]
            last = self.enter_i == len(self.approach) - 1
            delta = goal - nav
            if (last and obs.gps is None and np.linalg.norm(delta[:2]) < 2.0) or (not last and np.linalg.norm(delta[:2]) < 1.0):
                self.enter_i += 1
            v = 0.8 * delta - 0.2 * np.asarray(obs.vel)
            v *= min(1.0, 3.0 / max(np.linalg.norm(v), 1e-9))
            v[2] = 1.5 - obs.range_down if np.isfinite(obs.range_down) else 0.0
            self.integrate(obs)
            self.add_crumb(obs.pos)
            v = safe_velocity(obs, v)
            return Command(vel=v, yaw_rate=np.clip(1.5 * wrap(np.arctan2(delta[1], delta[0]) - obs.yaw), -0.8, 0.8))
        key = len(self.slam.odom) - 1
        rel = between(self.slam.odom[key], np.r_[obs.pos, obs.yaw]) if key >= 0 else None
        if len(self.drawn) != key + 1:       # a new keyframe: the graph was optimised again
            self.follow_graph(obs)
        obs = self.correct(obs)              # everything below works in the drift-corrected frame
        if self.mode == "explore" and self.rescue_target is not None:
            distance = np.linalg.norm(self.rescue_target - obs.pos)
            # With an error in the hint, the survivor may be anywhere within that error of it, and the hint
            # itself is usually inside rock (seeds 0-9 at 20 m: 6-20 m from any flyable space), so we would
            # never get within SEARCH_R of it.
            # An exact hint has the same problem in our frame: odometry drifts about 2% of the distance flown
            # (seed 2: 9.3 m by the shaft top), the hint then sat in rock and nothing reachable came within
            # SEARCH_R of it (130 s circling the shaft top, no rescue). After 30 s within that drift of the
            # hint, search as if the hint had that error.
            near = SEARCH_R + 0.02 * self.odo
            error = self.info.get("target_error_m", 0.0)
            if SEARCH_NEAR and error > 0:
                # The survivor stands within the error of the hint, and the detector sees it from its range beyond
                # that: from there on it may already be in view. A hint deep in rock can keep every reachable cell
                # just outside the error: e20 s8 (HINT_BAND) circled the survivor's chamber 21-34 m from the hint
                # for 196 s, 5-17 m from the survivor, and found it 4 s after the search began at last. Of 26 other
                # e20 laps, 25 crossed from that range into the error within 12 s or rescued within 27 s.
                near = max(near, error + self.info.get("detector_range", 0.0))
            if distance < near:
                self.near_t = min(self.near_t, obs.t)
            if not self.searching and (distance < max(SEARCH_R, self.info.get("target_error_m", 0.0))
                                       or obs.t - self.near_t > 30.0):
                self.searching, self.search_t = True, obs.t
                self.recover_until = self.next_plan = 0.0
            self.motion.append(obs.pos.copy())
            if distance < self.headway[0] - 1.0:
                self.headway = (distance, obs.t)
            if self.recover_until and (obs.t >= self.recover_until or np.linalg.norm(obs.pos - self.target) < 0.8):
                self.recover_until = 0.0
                self.headway = (distance, obs.t)
                self.next_plan = 0.0
            if not self.searching and not self.recover_until and len(self.motion) == self.motion.maxlen \
                    and np.linalg.norm(obs.pos - self.motion[0]) < 6.0 and obs.t - self.headway[1] > 40.0:
                if self.target is not None:
                    self.spent_regions.append(self.target.copy())
                self.spent_regions.append(obs.pos.copy())
                road = [obs.pos.copy()]
                for point in self.crumbs[::-1]:
                    road.append(point.copy())
                    if np.linalg.norm(point - obs.pos) > 6.0:
                        break
                self.path, self.path_i, self.target = road, 0, road[-1]
                self.recover_until = self.next_plan = obs.t + 20.0
                self.motion.clear()
                self.headway = (distance, obs.t)
                self.prog = (np.inf, obs.t)
        if self.mode in ("return", "hold", "descend") and obs.gps is not None:
            # GPS wanders 1 m per axis over 30 s, while our frame, realigned to the takeoff scans near home, was
            # 0.06-0.79 m off at landing (15 runs) against 0.21-2.07 m for GPS. Land by the frame; take GPS only
            # when they disagree by more than GPS itself would, which means the scan match failed.
            off = obs.gps - obs.pos
            self.gps_offset = off if self.gps_offset is None else self.gps_offset + 0.05 * (off - self.gps_offset)
            self.land_spot = self.home - (self.gps_offset if np.hypot(*self.gps_offset[:2]) > 3.0 else 0.0)
        self.receive(obs)
        self.integrate(obs, key, rel, flown=True)
        self.mark_searched(obs.pos, obs.yaw)
        self.remember(obs)
        self.blocks.add(tuple(np.floor(obs.pos / BLOCK).astype(int)))
        self.add_crumb(obs.pos, key)
        here = self.cell(obs.pos)
        if self.inside(here):
            self.flown[tuple(here)] = True
        if self.last_pos is not None:
            step = np.linalg.norm(obs.pos - self.last_pos)
            self.odo += step if step < 1.0 else 0.0      # not the jump when a drift correction lands
        self.last_pos = obs.pos.copy()
        if ROOF_GUARD and self.mode == "explore" and self.target is not None and obs.vel[2] > 0.4 and self.cmd_z < -0.5 \
                and self.target[2] > obs.pos[2] + 0.5:
            # Rising against a descent command: the roof's suction has us, under the frontier we climbed toward.
            # Seen in trials (seed 5 at z 8 m: pinned 10 s, six hits to 1.36 m/s; the goal stayed up there).
            self.roofs.append(np.r_[obs.pos, 4.0])
            self.blacklist.append(self.target)
            self.path, self.target, self.next_plan = [], None, obs.t
        self.roof_n = self.roof_n + 1 if ROOF_BLOCK and self.mode == "explore" and self.target is not None             and np.hypot(*(self.target[:2] - obs.pos[:2])) < 2.0 and self.target[2] - obs.pos[2] > self.roof_gap - 1.2 \
            and (not ROOF_CONFIRM or self.roof_map <= self.roof_gap + 1.0) else 0
        # ROOF_CONFIRM: only a roof the map confirms (rock in the column over us within 1 m over the roof gap) drops
        # the goal. In the shaft most firings are walls read as roof, with open shaft overhead (12-07: 10 of 12 false
        # firings had no map rock within 4 m), and each sent the climb back down and round. MAP_BRAKE now brakes for
        # mapped rock in a steep climb, which some of those false firings did by luck (std 2, 12-07).
        if self.roof_n >= 10:
            # The roof over us stops the climb short of the goal (seed 3: held 1.1 m under it for 12 s, the goal
            # 1.5 m up, beyond the rock). Drop it, and frontiers by that roof: they lie under it, out of sight.
            self.roofs.append(np.r_[obs.pos[:2], obs.pos[2] + self.roof_gap, 2.0])
            self.blacklist.append(self.target)
            self.path, self.target, self.next_plan, self.roof_n = [], None, obs.t, 0

        if self.mode == "explore":
            home = self.home_cost if np.isfinite(self.home_cost) else self.crumb_len(obs.pos)
            v_home = np.clip(0.9 * self.odo / max(obs.t, 1.0), 0.8, V_HOME)    # caves differ: tight ones are slow
            need = home / v_home + 15
            short = (obs.battery < need * 1.3 / self.info["hover_endurance_s"] + 0.06
                     or obs.t + need > self.info["mission_time_s"] - 10)
            # Replan before the aim point (RESCUE_LOOK ahead) reaches the path's end: there the PID slows down,
            # and outbound legs spent 17-21 s at 1.3 m/s with under 4 m of path left.
            end = int(RESCUE_LOOK / RES) if self.rescue_target is not None else 3
            if self.all_seen() or short:
                self.go_home(obs, "all seen" if self.all_seen() else "battery/time")
            elif not self.recover_until and (obs.t >= self.next_plan or (self.last_plan >= 0 and obs.t >= self.last_plan + 0.3
                                             and (not self.path or self.path_i >= len(self.path) - end
                                                  or self.surveyed_goal()))):
                self.next_plan, self.last_plan = obs.t + REPLAN_S, obs.t
                path, target, self.home_cost = self.plan(obs)
                if target is None:
                    if self.rescue_target is not None:
                        self.path = []
                    else:
                        self.go_home(obs, "nothing left")
                else:
                    if self.target is None or np.linalg.norm(target - self.target) > 1.0:
                        self.prog = (np.inf, obs.t)
                    self.path, self.path_i, self.target = path, 0, target
        elif self.mode == "return" and obs.t >= self.next_plan:
            self.next_plan = obs.t + 3.0
            path = [] if self.retrace else self.plan(obs, home=True)[0]
            # No map route home: retrace our own loop-free trail, which we know is flyable.
            self.path, self.path_i = path or self.crumb_path(obs.pos), 0

        cmd = Command(reports=self.reports(obs), send=self.broadcast(obs))
        self.climb = self.climb_cap(obs)
        if self.mode == "descend":
            to = self.land_spot - obs.pos
            fd = self.floor_dist(obs)
            if not np.isfinite(obs.range_down) and self.floor_seen < 0.5:
                fd = 0.0                 # the rangefinder reads nothing under 0.1 m: we are on the floor
            # The sim's own touchdown descends at a fixed 0.5 m/s and counts a landing only under 0.6 m/s in all;
            # faster, the drone bounces and slides on (1.3-3.0 m in 5 of 33 runs, one ending 2.61 m from base).
            # Floor gusts (1.3-1.75 m/s^2 this low) swing our drift between 0.1 and 0.9 m/s every second or so.
            # Hand over in a lull; otherwise sink on at 0.2 m/s, under the 0.3 m/s that counts as a hit, and hand
            # over on the floor.
            if LAND_LULL:
                # Floor height in the odometry frame while the rangefinder reads well (0.15-1 m); lower, odometry height
                # over it is smooth to 3 mm a tick and the rangefinder is not (noise 0.03, blank under 0.1 m).
                if 0.15 < fd < 1.0:
                    self.floor_z = (self.floor_z + [obs.pos[2] - fd * np.cos(obs.roll) * np.cos(obs.pitch)])[-10:]
                gap = obs.pos[2] - np.median(self.floor_z) - 0.09 if self.floor_z else fd - 0.09
                calm = np.hypot(*obs.vel[:2]) < 0.25 and self.gust(obs) < LAND_LULL
            if fd < 0.3:
                self.low_t = obs.t if self.low_t is None else self.low_t
                if LAND_LULL:
                    # In the sim's landing mode the drone is all but weightless at the floor (its 3/s x 0.5 m/s =
                    # 1.5 m/s^2 down against 0.15 g of ground effect), so after a hand-over 0.1-0.25 m up it floated
                    # 0.8 s (median) to 7 s while floor gusts drifted it, and a contact over 0.6 m/s bounced and
                    # skated (83 telemetry landings: drift follows that time, r 0.75; e20 6 drifted 1.6 m from 0.08).
                    # So fly the last 0.2 m ourselves, lift fed forward, and hand over ~0.15 s before touchdown, only
                    # while slow and the IMU feels no strong gust: the first contact comes at once, slow.
                    if (gap < 0.06 and calm and obs.vel[2] < -0.1) or (fd == 0.0 and np.linalg.norm(obs.vel) < 0.35) \
                            or obs.t - self.low_t > 5.0:
                        cmd.land = True
                        return cmd
                elif LAND_GATE:
                    # Hand over only settled: low, slow both ways and over the spot for 3 ticks running;
                    # otherwise sink on at 0.2 m/s and hand over on the floor (no timeout).
                    calm = (fd < LAND_GATE and np.hypot(*obs.vel[:2]) < 0.2 and abs(obs.vel[2]) < 0.25
                            and np.hypot(*to[:2]) < 1.0)
                    self.calm_n = self.calm_n + 1 if calm else 0
                    if self.calm_n >= 3 or fd == 0.0:
                        cmd.land = True
                        return cmd
                elif np.hypot(*obs.vel[:2]) < 0.25 or fd == 0.0 or obs.t - self.low_t > 2.0:
                    cmd.land = True
                    return cmd
            vz = -min(1.2, max(0.25, 0.8 * (fd - 0.4))) if fd >= 0.3 else -0.2
            if LAND_LULL and fd < 0.3:
                vz = -0.4 if calm else 0.15 - gap          # sink only in a lull, else back to 0.15 m over the floor
            if fd < 1.0:                 # gusts are strongest by the floor: brake harder than the autopilot does
                vz += 1.5 * (vz - obs.vel[2])
            if LAND_LULL and gap < 0.6:  # ground effect (0.15 g at the floor, none from 0.6 m) through the autopilot's 3/s
                vz -= 0.15 * 9.81 * (1.0 - max(gap, 0.0) / 0.6) ** 2 / 3.0
            # Steering sideways at 0.5 m/s into the touchdown made seed 4 bounce and slide for 4 s, 2.2 m from base.
            # Within a metre of the floor, only brake the drift the gusts give us.
            xy = 0.8 * to[:2] if fd > 1.0 else (-1.0 if LAND_LULL and fd < 0.3 else -0.5) * obs.vel[:2]
            if LAND_HOLD and fd <= 1.0 and fd >= 0.3:
                # Ground effect (up to 0.15 g) and floor gusts can hold us 0.4-0.5 m up for seconds while braking
                # alone lets the drift walk us off: in the validation of the SLAM + ROOF_SEEN trial, seeds 1 and 4
                # were within 0.16 m of the spot 1 m up and landed 1.69 / 2.28 m out. Pull back gently, at most
                # 0.25 m/s (with it: 0.28 / 0.48 m).
                pull = LAND_HOLD * to[:2]
                xy = xy + pull * min(1.0, 0.25 / max(np.linalg.norm(pull), 1e-9))
            v = np.array([*xy * min(1.0, 0.5 / max(np.linalg.norm(xy), 1e-6)), vz])
        else:
            v = self.follow(obs, v_cap=V_RESCUE if self.rescue_target is not None else V_MAX) if self.path else (
                self.escape(obs) if self.rescue_target is not None else np.zeros(3))
            if self.mode == "explore" and self.rescue_target is not None:
                survivor = next((d for d in obs.detections if d.type == "survivor"), None)
                if survivor is not None:
                    v = 0.8 * (body_rotation(obs.roll, obs.pitch, obs.yaw) @ survivor.rel_pos)
                    v *= min(1.0, 2.0 / max(np.linalg.norm(v), 1e-9))     # the rock brakes below still apply
                    v[2] = max(v[2], 1.1 - obs.range_down)
            if self.mode == "return":
                d = np.linalg.norm((self.land_spot - obs.pos)[:2])
                if d < self.best[0] - 0.5:
                    self.best = (d, obs.t)
                elif self.rescue_target is None and obs.t - self.best[1] > STALL_S and d < 10.0:
                    # Can't get closer: land right here, it's near base.
                    self.mode, self.why, self.land_spot = "descend", "stalled", obs.pos.copy()
            home_fix = self.rescue_target is None or obs.gps is not None
            if self.mode == "return" and home_fix and np.linalg.norm((self.land_spot - obs.pos)[:2]) < 3.0:
                self.path, self.path_i = [obs.pos, self.land_spot], 0       # last metres: straight in
            if self.mode == "return" and home_fix and np.linalg.norm((self.land_spot - obs.pos)[:2]) < 0.6:
                self.mode, self.hold_t = "hold", obs.t
            if self.mode == "hold":
                to = self.land_spot - obs.pos
                v = np.array([0.8 * to[0], 0.8 * to[1], 0.0])
                if not self.must_hold(obs):
                    self.mode = "descend"
        push = self.avoid(obs)
        if self.mode == "descend":
            push[2] = 0.0               # the floor is where we want to go
        v = v + push
        if self.mode in ("explore", "return"):
            v = self.avoid_mates(obs, v)
        held = v[2] - self.climb
        v[2] = min(v[2], self.climb)
        if self.rescue_target is not None and self.mode in ("explore", "return"):
            if held > 0 and self.climb == self.lean < 1.5:
                # Held under a leaning wall: move out into the open shaft instead of creeping up along the
                # rock (seed 3: 20 s at 0.5 m/s, 0.14-0.33 m from the wall).
                push = min(held, 1.0)
                if LEAN_FREE:
                    # The closing brake watches only the nearest rock, the wall we push away from; in a shaft
                    # 1-2 m across the push ran on into the far wall. Cross the room that way in ~2 s at most.
                    room = self.free_ahead(obs, np.r_[self.lean_away, 0.0][None])[0]
                    push = min(push, 0.5 * max(room - 0.8, 0.0))
                v[:2] += push * self.lean_away
            # No rangefinder reading means the floor is past its 12 m reach, unless the last reading was close
            # (it also reads nothing under 0.1 m). Creeping down a shaft at 0.5 m/s cost 3-8 s a lap.
            blind = 1.5 if self.floor_seen > 2.0 else 0.5
            v = self.closing_brake(obs, safe_velocity(obs, v, BRAKE_RESCUE, blind))
            v[2] = min(v[2], self.climb)
            if self.roof_gap < 0.8:      # in the roof's suction: leave it before it pulls (seed 4: 1.28 m/s from a hover)
                v[2] = min(v[2], max(-1.2, 0.7 - obs.range_down))
            if self.roof_gap < 2.0:
                # Ground effect, wall gusts and then suction lifted seed 3 at 1.8 m/s against a 0-0.5 m/s climb
                # command into a low roof (1.25 m/s hit): push back harder than the autopilot does.
                v[2] += 1.5 * min(v[2] - obs.vel[2], 0.0)
            v[2] = max(v[2], 0.7 - obs.range_down) if np.isfinite(obs.range_down) else max(v[2], -blind)
            v = self.blind_climb(obs, v)
            if MAP_BRAKE:
                v = self.map_brake(obs, v)
            v *= min(1.0, V_RESCUE / max(np.hypot(v[0], v[1]) if AXIS_CAP else np.linalg.norm(v), 1e-9))

        # No progress along the path (a gap we can't fit, a target behind rock): give up on that goal.
        left = self.togo(obs)
        if self.mode not in ("explore", "return") or left < self.prog[0] - 0.5:
            self.prog = (left, obs.t)
        elif obs.t - self.prog[1] > PROG_S:
            if self.mode == "explore" and self.target is not None:
                self.blacklist.append(self.target)
                self.path = []
            elif self.mode == "return" and not self.retrace:
                self.retrace, self.path, self.path_i = True, self.crumb_path(obs.pos), 0
            self.prog = (np.inf, obs.t)

        if np.hypot(v[0], v[1]) > 0.4:
            cmd.yaw_rate = 2.0 * wrap(np.arctan2(v[1], v[0]) - obs.yaw)
        elif self.mode == "explore" and self.target is not None:     # creeping: look at what we came to search
            to = self.target - obs.pos
            cmd.yaw_rate = 2.0 * wrap(np.arctan2(to[1], to[0]) - obs.yaw)
        elif self.mode == "explore" and self.rescue_target is not None:
            cmd.yaw_rate = 0.6
        if self.mode == "explore" and self.rescue_target is not None and not obs.detections:
            to = self.rescue_target - obs.pos
            if self.info.get("target_error_m", 0.0) < SEARCH_R and obs.t < self.search_t + 5.0 \
                    and 0.5 < np.linalg.norm(to[:2]) and np.linalg.norm(to) < 12.0:
                # An exact hint: keep the camera (60 deg either side of our heading) on it. Spinning took 5-6 s
                # to sweep over a survivor already within 3 m (seeds 0, 2, 3).
                cmd.yaw_rate = 2.0 * wrap(np.arctan2(to[1], to[0]) - obs.yaw)
            elif SEARCH_FACE and self.searching and self.info.get("target_error_m", 0.0) >= SEARCH_R \
                    and self.target is not None and np.hypot(*(self.target - obs.pos)[:2]) > 0.5:
                # Look at the floor we are going to survey: the camera cone marks it searched from SEARCH_R off,
                # and the next plan picks the next one. Spinning, we crept at 0.5-0.7 m/s toward floor 1-2 m
                # away until the turning cone passed over it (e20 search median 1.0-1.5 m/s, 40-57% under 1 m/s).
                aim = self.target - obs.pos
                cmd.yaw_rate = 2.0 * wrap(np.arctan2(aim[1], aim[0]) - obs.yaw)
            elif self.searching or np.linalg.norm(to) < 12.0:
                cmd.yaw_rate = 0.6  # survey all camera headings near the hint, including odometry error
        self.cmd_z = v[2]
        cmd.vel = rot_z(-self.corr[0]) @ v       # back to the odom frame the autopilot flies in
        return cmd

    def dedust(self, obs):
        """Drop returns that are not rock, so the speed caps, avoid() and the map don't react to them.
        Below 1 m of floor, rotor dust answers single beams short of the rock (api.py); rock gives a beam's
        azimuth neighbours about the same range, a dust grain is alone. And within 0.45 m of the sensor the
        sweep sees our own airframe: its early beams leave from where we were 0.1 s ago, so above ~1 m/s
        the ones fired along our motion meet the frame (seed 6: half the ticks above 2 m/s had a return at
        0.3 m with 0.8 m of air around us). Only those: rock that close beside or behind us is real, and
        dropping it too left the side cap and avoid() blind while we scraped a shaft wall (seed 4: 1.56 m/s)."""
        r = obs.lidar_ranges
        if self.beam_nb is None:
            self.beam_nb = cKDTree(obs.lidar_dirs).query(obs.lidar_dirs, k=3)[1][:, 1:]
        with np.errstate(invalid="ignore"):        # inf - inf between two missed beams
            lone = np.all(np.abs(r[self.beam_nb] - r[:, None]) > 0.1 + 0.15 * r[:, None], axis=1)
        speed = np.linalg.norm(obs.vel)
        ahead = np.zeros(len(r), bool)
        if speed > 1.0:
            ahead = obs.lidar_dirs @ body_rotation(obs.roll, obs.pitch, obs.yaw).T @ (np.asarray(obs.vel) / speed) > 0.5
        drop = ((r < 0.45) & ahead) | ((r < 2.2) & lone)
        if not drop.any():
            return obs
        return replace(obs, lidar=obs.lidar[~drop[np.isfinite(r)]], lidar_ranges=np.where(drop, np.inf, r))

    # ---------------------------------------------------------------- drift
    def correct(self, obs):
        """Observation moved from the odom frame into our drift-corrected frame."""
        yaw, t = self.corr
        R = rot_z(yaw)
        return replace(obs, pos=R @ obs.pos + t, yaw=wrap(obs.yaw + yaw), vel=R @ obs.vel)

    def follow_graph(self, obs):
        """A keyframe was added and the SLAM graph optimised (obs raw): take its correction, and when the
        graph has moved rock we mapped by more than REDRAW_M (a loop closed), redraw the map from the stored
        scans. Breadcrumbs ride on their keyframes; a jump in our own position plans again at once."""
        x = self.slam.g.x
        old = self.corr
        self.corr = self.slam.corr()
        self.drawn = np.vstack([self.drawn, x[len(self.drawn):]])
        moved = np.linalg.norm(x[:, :3] - self.drawn[:, :3], axis=1) + 10.0 * np.abs(wrap(x[:, 3] - self.drawn[:, 3]))
        p = obs.pos
        jump = np.linalg.norm(rot_z(self.corr[0]) @ p + self.corr[1] - rot_z(old[0]) @ p - old[1])
        if moved.max() > REDRAW_M and obs.t - self.redrawn_t > REDRAW_S and self.mode in ("explore", "return"):
            self.redraw()
            self.redrawn_t, jump = obs.t, np.inf
        self.crumbs = [compose(x[k], np.r_[off, 0.0])[:3] if k >= 0 else off.copy() for k, off in self.crumb_ref]
        if jump > 0.5:
            self.next_plan = min(self.next_plan, obs.t)

    def add_crumb(self, pos, k=-1):
        """Breadcrumbs home with loops cut out: the fallback path and distance when the map has none.
        k: the SLAM keyframe the crumb is kept relative to (-1: odometry, before the first one)."""
        if self.crumbs and np.linalg.norm(pos - self.crumbs[-1]) < 2.0:
            return
        for i, c in enumerate(self.crumbs[:-2]):
            if np.linalg.norm(pos - c) < 2.0:
                del self.crumbs[i + 1:], self.crumb_ref[i + 1:]
                break
        self.crumbs.append(pos.copy())
        x = self.slam.g.x[k] if k >= 0 else None
        self.crumb_ref.append((k, pos.copy() if x is None else rot_z(x[3]).T @ (pos - x[:3])))

    def crumb_path(self, pos):
        """Our trail home, joined at the crumb in clear sight within 6 m with the shortest way home from pos.
        Its newest end is the way back out, flown a few metres apart from the way in so no loop was cut:
        started there it led 50 m back into the cave from its mouth (seed 6)."""
        if not self.crumbs:
            return [self.land_spot]
        c = np.array(self.crumbs)
        d = np.linalg.norm(c - pos, axis=1)
        trail = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]    # from the first crumb
        ok = np.array([d[i] < 6.0 and self.line_clear(pos, c[i]) for i in range(len(c))])
        k = int(np.argmin(np.where(ok, d + trail, np.inf))) if ok.any() else len(c) - 1
        return [*c[k::-1], self.land_spot]

    def crumb_len(self, pos):
        pts = [pos, *self.crumb_path(pos)]
        return float(sum(np.linalg.norm(a - b) for a, b in zip(pts, pts[1:])))

    def togo(self, obs):
        P = self.path[self.path_i:]
        if not P:
            return np.inf
        return float(np.linalg.norm(P[0] - obs.pos) + np.linalg.norm(np.diff(P, axis=0), axis=1).sum())

    def go_home(self, obs, why):
        self.mode, self.target, self.why = "return", None, why
        self.prog = (np.inf, obs.t)
        path, _, _ = self.plan(obs, home=True)
        # Map path if there is one, else retrace our own breadcrumbs.
        self.path = path or self.crumb_path(obs.pos)
        self.path_i = 0
        self.next_plan = obs.t + 3.0

    def debug(self):
        return {"mode": f"{self.mode} ({self.why})" if self.why else self.mode, "path": [p.tolist() for p in self.path[self.path_i:]][::-1],
                "slam": dict(self.slam.stats),
                "goal": None if self.target is None else self.target.tolist(),
                "points": [s["pos"].tolist() for s in self.team]}


Agent = TeamAgent

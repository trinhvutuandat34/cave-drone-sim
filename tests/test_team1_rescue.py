from dataclasses import replace
from types import SimpleNamespace

import numpy as np

from agents.team1 import Agent
from agents.team1_slam import Scan, match, rot_z
from cavesim.api import Detection, Observation
from agents.team1_flight_control import safe_velocity

INFO = {"base": [0, 0, 1.5], "target": [150, -240, 20],
        "lidar_channels": 16, "lidar_azimuth_steps": 256, "lidar_max_range": 35, "n_artifacts": 1}


def _walls(*kinds, n=3000, seed=3):
    """Points on 8 m x 8 m planes: 'floor' z=0, 'x' wall at x=8, 'y' wall at y=8, 'side' wall at y=0."""
    u, v = np.random.default_rng(seed).uniform(0, 8, (2, n))
    plane = {"floor": np.c_[u, v, np.zeros(n)], "x": np.c_[np.full(n, 8.0), u, v],
             "y": np.c_[u, np.full(n, 8.0), v], "side": np.c_[u, np.zeros(n), v]}
    return np.vstack([plane[k] for k in kinds])


def test_rescue_sensor_and_planning_contract():
    a = Agent(0, 1, {"base": [0, 0, 1.5], "target": [150, -240, 20],
                     "lidar_channels": 16, "lidar_azimuth_steps": 256, "lidar_max_range": 35, "n_artifacts": 1})
    assert a.inside(a.cell([150, -240, 20]))
    obs = SimpleNamespace(pos=np.zeros(3), vel=np.zeros(3), roll=0, pitch=0, yaw=0,
                          detections=[Detection("survivor", np.array([5, 0, 0]))])
    a.remember(obs)
    assert not a.all_seen()
    obs.detections = [Detection("survivor", np.array([1.5, 0, 0]))]
    a.remember(obs)
    assert a.all_seen()
    obs.lidar = np.array([[1.0, 0, 0.65]])  # visible at 33 degrees; the airframe blocks steeper rays
    assert a.climb_cap(obs) == 0.0
    y, z = np.meshgrid(np.linspace(-0.3, 0.3, 5), np.linspace(0.3, 0.8, 5))
    obs.lidar = np.c_[np.ones(y.size), y.ravel(), z.ravel()]
    assert a.climb_cap(obs) == 1.5  # a vertical wall must not masquerade as a low ceiling
    x, y = np.meshgrid(np.linspace(1.0, 1.2, 5), np.linspace(-0.1, 0.1, 5))
    obs.lidar = np.c_[x.ravel(), y.ravel(), np.full(x.size, 0.65)]
    assert a.climb_cap(obs) == 0.0
    # Extrapolating a distant sloping patch must not invent a ceiling over the drone.
    x, y = np.meshgrid(np.linspace(4.0, 4.5, 7), np.linspace(-0.3, 0.3, 7))
    obs.lidar = np.c_[x.ravel(), y.ravel(), (0.6 * x + 0.2).ravel()]
    assert a.climb_cap(obs) == 1.5
    # One LiDAR ring on a shaft wall is a line, not a plane: no roof (seed 6 climbed at 0 m/s under 21 m of air).
    az = np.radians(np.arange(-30, 30, 1.4))
    ring = lambda r, z: np.c_[r * np.cos(az), r * np.sin(az), np.full(az.size, z)]
    floor = np.c_[np.linspace(-1, 1, 20), np.zeros(20), np.full(20, -1.0)]
    obs.lidar = np.vstack([ring(2.7, 1.42), floor])
    assert a.climb_cap(obs) == 1.5
    obs.lidar = np.vstack([ring(2.7, 1.42), ring(2.7, 1.80), floor])     # two rings up the same wall
    assert a.climb_cap(obs) == 1.5
    obs.lidar = np.vstack([ring(1.96, 1.0), ring(2.6, 1.0), floor])      # two rings on a ceiling 1 m up
    assert a.climb_cap(obs) == 0.0
    obs.range_down = np.inf
    obs.lidar = np.array([[1, 0.5, 0], [1, -0.5, 0]])
    v = safe_velocity(obs, np.array([1.0, 0, -0.1]))
    assert v[0] == 1.0 and v[2] == -0.1
    assert safe_velocity(obs, np.array([0., 0., -1.5]))[2] == -0.5
    obs.lidar_dirs = np.array([[1, 0, 0], [np.cos(np.radians(31)), 0, np.sin(np.radians(31))]])
    obs.lidar_ranges = np.array([5.0, 5.0])
    obs.lidar = obs.lidar_dirs * obs.lidar_ranges[:, None]
    directions = np.array([[1, 0, 0], [np.cos(np.radians(50)), 0, np.sin(np.radians(50))]])
    free = a.free_ahead(obs, directions)
    assert free[0] > 4.0 and free[1] == 0.0

    # A mapped corridor should advance toward its mouth instead of inspecting nearby scan gaps.
    a.origin, a.shape = np.array([0., -3., -1.]), (40, 12, 12)
    a.L = np.zeros(a.shape, dtype=np.int8)
    a.known = np.zeros(a.shape, dtype=bool)
    a.flown = np.zeros(a.shape, dtype=bool)
    a.searched = np.zeros(a.shape, dtype=bool)
    a.known[:25, 3:10, 3:9] = True
    for z in (2, 9):
        a.known[:28, 2:11, z] = True
        a.L[:28, 2:11, z] = 3
    for y in (2, 10):
        a.known[:28, y, 2:10] = True
        a.L[:28, y, 2:10] = 3
    a.lo, a.hi = np.zeros(3, dtype=int), np.array(a.shape) - 1
    a.rescue_target = np.array([20., 0., 1.])
    obs.pos = np.array([1.25, 0.25, 1.25])
    path, goal, _ = a.plan(obs)
    assert path and goal[0] > 10.0
    a.spent_regions = [np.array([12.0, 0.25, -10.0])]
    path, goal, _ = a.plan(obs)
    assert path and goal[0] > 10.0  # another level is still available to explore
    a.spent_regions = []
    hint = a.rescue_target.copy()
    a.rescue_target = np.array([10.0, 0.25, 0.25])  # occupied floor voxel
    path, goal, _ = a.plan(obs)
    assert path and np.linalg.norm(goal - a.rescue_target) < 1.0
    a.searching = True
    a.searched[:23] = True
    path, goal, _ = a.plan(obs)
    assert path and goal[0] > 11.5  # search ground beyond the camera-covered neighbourhood
    a.searching = False
    a.searched[:] = False
    a.rescue_target = hint
    y, z = np.meshgrid(np.arange(-1.75, 2.26, 0.25), np.arange(0.25, 3.76, 0.25))
    wall = np.c_[np.full(y.size, 6.0), y.ravel(), z.ravel()]
    a.surface = {tuple(p): (p, 2, a.tick) for p in wall}
    path, _, _ = a.plan(obs)
    assert not path or max(p[0] for p in path) < 6.0
    a.tick += 31
    path, goal, _ = a.plan(obs)
    assert path and goal[0] > 10.0  # stale surface points must not override current free-space evidence
    assert a.line_clear(obs.pos, np.array([10., 0.25, 1.25]))
    # The pose-graph SLAM (team1_slam, replacing the old ICP drift tracker) is started by a.step; the scan matching
    # it relies on is checked in test_slam_scan_match_recovers_the_pose.

    # A failed branch must cause a retreat along flown positions, not endless goal reselection.
    a.info.update(agent_hz=10, max_speed_xy=3, hover_endurance_s=1200, mission_time_s=1200)
    a.rescued = False
    a.rescue_target, a.target = np.array([20., 0., 1.]), np.array([19., 0., 1.])
    obs.pos, obs.vel, obs.t, obs.battery = np.array([10., 0., 1.]), np.zeros(3), 100., 1.
    obs.landed, obs.gps = False, None
    obs.range_down = 2.
    a.motion.extend([obs.pos.copy() for _ in range(400)])
    a.headway = (0., 0.)
    a.crumbs = [np.array([float(x), 0., 1.]) for x in range(11)]
    for name in ("receive", "integrate", "mark_searched", "remember"):
        setattr(a, name, lambda *args, **kw: None)     # integrate(obs, key, rel, flown=True), mark_searched(pos, yaw)
    a.slam.update = lambda obs: False       # the fake obs carries no LiDAR sweep for the SLAM to turn into a keyframe
    a.correct = a.dedust = lambda obs: obs
    a.reports, a.broadcast = lambda obs: [], lambda obs: []
    a.climb_cap, a.roof_gap = lambda obs: 1.5, np.inf
    a.follow = lambda obs, **kw: np.zeros(3)
    a.avoid = lambda obs: np.zeros(3)
    a.avoid_mates = lambda obs, v: v
    a.step(obs)
    assert a.recover_until > obs.t and a.target[0] < obs.pos[0] - 6
    assert any(np.allclose(p, [19, 0, 1]) for p in a.spent_regions)
    a.approach = [obs.pos.copy()]
    a.step(obs)
    assert a.enter_i == 1  # hand over to the map at the public entrance, without a blind extra leg


def test_rescue_cruise_uses_open_passages():
    """Aimed at a point at most 2 m ahead, the PID settled near 1.5 m/s even in open passages.
    The floor under us must not slow the cruise; rock beside us does."""
    a = Agent(0, 1, {"base": [0, 0, 1.5], "target": [150, -240, 20], "agent_hz": 10,
                     "lidar_channels": 16, "lidar_azimuth_steps": 256, "lidar_max_range": 35, "n_artifacts": 1})
    a.rescue_target = np.array([50., 0., 1.5])
    a.line_clear = lambda p, q: True
    a.path, a.path_i = [np.array([x, 0., 1.5]) for x in np.arange(0, 40, 0.5)], 0
    ring = np.linspace(0, 2 * np.pi, 64, endpoint=False)
    obs = SimpleNamespace(pos=np.array([10., 0., 1.5]), vel=np.array([2.0, 0, 0]),
                          lidar=np.c_[np.zeros(64), 4 * np.cos(ring), 4 * np.sin(ring)])   # rock 4 m away
    obs.roll = obs.pitch = obs.yaw = 0.0
    assert np.linalg.norm(a.follow(obs, v_cap=3.0)) > 2.8
    obs.lidar[:, 1:] /= 5                                                                  # rock 0.8 m away
    assert np.linalg.norm(a.follow(obs, v_cap=3.0)) <= 1.2 + 3.0 * 0.3 + 1e-9
    obs.lidar = np.array([[0.0, 0.0, -0.8], [0.5, 0.0, -0.8]])                            # only floor below
    assert np.linalg.norm(a.follow(obs, v_cap=3.0)) > 2.8


def test_target_is_the_open_middle_of_its_frontier_face():
    """The best-scoring cell of a tunnel mouth is the rim nearest the survivor; we aim at the open middle."""
    a = Agent(0, 1, {"base": [0, 0, 1.5], "target": [150, -240, 20],
                     "lidar_channels": 16, "lidar_azimuth_steps": 256, "lidar_max_range": 35, "n_artifacts": 1})
    a.origin, a.shape = np.array([0., -3., -1.]), (40, 12, 12)
    a.L, a.known = np.zeros(a.shape, np.int8), np.zeros(a.shape, bool)
    a.flown, a.searched, a.assumed = (np.zeros(a.shape, bool) for _ in range(3))
    a.known[:25, 3:10, 3:9] = True                       # mapped tunnel, open beyond x = 12.5 m
    a.known[:28, 2:11, [2, 9]] = a.known[:28, [2, 10], 2:10] = True
    a.L[:28, 2:11, [2, 9]] = a.L[:28, [2, 10], 2:10] = 3   # walls at y -1.75 / 2.25, floor and roof at z 0.25 / 3.75
    a.lo, a.hi = np.zeros(3, int), np.array(a.shape) - 1
    a.rescue_target = np.array([20., 6., 3.5])            # ahead, off to one side and up
    obs = SimpleNamespace(pos=np.array([1.25, 0.25, 2.0]), vel=np.zeros(3), roll=0, pitch=0, yaw=0)
    path, goal, _ = a.plan(obs)
    assert path and goal[0] > 10.0
    assert abs(goal[1] - 0.25) < 0.6 and abs(goal[2] - 2.0) < 0.6


def test_closing_brake_limits_speed_toward_rock_only():
    """Flying along a wall 0.8 m away is free; flying at it at a slant brakes to stop 0.5 m short."""
    a = Agent(0, 1, {"base": [0, 0, 1.5], "target": [150, -240, 20], "agent_hz": 10,
                     "lidar_channels": 16, "lidar_azimuth_steps": 256, "lidar_max_range": 35, "n_artifacts": 1})
    x = np.arange(-5, 5, 0.1)
    obs = SimpleNamespace(lidar=np.c_[x, np.full(len(x), 0.8), np.zeros(len(x))], roll=0.0, pitch=0.0, yaw=0.0)
    along = np.array([3.0, 0.0, 0.0])
    assert np.allclose(a.closing_brake(obs, along), along)
    slant = 3.0 * np.array([np.cos(0.6), np.sin(0.6), 0.0])
    assert np.isclose(a.closing_brake(obs, slant)[1], np.sqrt(6 * 0.3))                   # toward the wall
    obs.lidar = np.array([[0.1, 0.45, 0.0]])                                              # scraping by: creep on
    assert np.linalg.norm(a.closing_brake(obs, along)) > 1.0


def test_steep_climb_is_held_to_climb_speed():
    """Up a slope the LiDAR cannot see (over 25 deg), no faster than a straight climb; level flight is free."""
    a = Agent(0, 1, INFO)
    obs = SimpleNamespace(roll=0.0, pitch=0.0, yaw=0.0)
    steep = np.array([2.4, 0.0, 1.6])                                  # 34 deg up at 2.9 m/s (seed 1's flip)
    assert np.isclose(np.linalg.norm(a.blind_climb(obs, steep)), 1.5)
    for v in ([3.0, 0.0, 0.5], [0.0, 0.0, 1.5], [2.0, 0.0, -2.0]):  # gentle climb, straight climb, descent
        assert np.allclose(a.blind_climb(obs, np.array(v)), v)


def test_slam_scan_match_recovers_the_pose():
    """team1_slam.match: a scan taken from a pose 0.2 m / 0.1 m / 5 cm off and turned 2 deg is matched back to it from a
    zero guess; in a straight tunnel (floor and two side walls) the fit is loose along the tunnel, tight across it."""
    truth = np.array([0.2, -0.1, 0.05, np.radians(2.0)])
    for walls, tight in ((("floor", "x", "y"), True), (("floor", "side", "y"), False)):
        pts = _walls(*walls)
        m = match((pts - truth[:3]) @ rot_z(truth[3]), Scan(pts), np.zeros(4))   # the scan in its own frame
        assert m and m.fitness > 0.9 and m.rmse < 0.05
        sd = np.sqrt(np.diag(m.cov))
        if tight:                                                          # a corner pins every axis
            assert np.linalg.norm(m.pose[:3] - truth[:3]) < 0.03 and abs(m.pose[3] - truth[3]) < 0.01
            assert sd.max() < 0.1
        else:                                                              # the open axis (x) is left to odometry
            assert np.allclose(m.pose[1:3], truth[1:3], atol=0.03) and sd[0] > 3 * sd[1]


def test_scan_cleaning_drops_dust_and_airframe():
    """Rotor dust answers single beams; at speed the skewed sweep meets our own frame ahead of us."""
    a = Agent(0, 1, {"base": [0, 0, 1.5], "target": [150, -240, 20],
                     "lidar_channels": 16, "lidar_azimuth_steps": 256, "lidar_max_range": 35, "n_artifacts": 1})
    E, A = np.meshgrid(np.radians(np.linspace(-45, 45, 16)), np.linspace(-np.pi, np.pi, 256, endpoint=False), indexing="ij")
    dirs = np.stack([np.cos(E) * np.cos(A), np.cos(E) * np.sin(A), np.sin(E)], -1).reshape(-1, 3)
    r = np.full(len(dirs), 5.0)
    r[2000:2010] = 1.0 + 0.01 * np.arange(10)     # rock 1 m away
    r[1000], r[3000:3004] = 0.9, 0.3               # a dust grain; the airframe, ahead of us
    r[2872:2875] = 0.3                             # rock right behind us (same ring, opposite azimuth)
    r[500] = np.inf
    vel = 3.0 * dirs[3001]                         # flying toward the airframe returns at 3 m/s
    obs = Observation(0, 0, np.zeros(3), vel, 0, 0, 0, np.zeros((0, 7)), dirs[np.isfinite(r)] * r[np.isfinite(r), None],
                      dirs, r, 1.0, 0, 1, [], [], [], False, [], False)
    o = a.dedust(obs)
    gone = ~np.isfinite(o.lidar_ranges)
    assert gone[1000] and gone[3000:3004].all() and gone[500] and gone.sum() == 6
    assert len(o.lidar) == len(dirs) - 6 and (o.lidar_ranges[2872:2875] == 0.3).all()
    slow = a.dedust(replace(obs, vel=0.5 * dirs[3001]))   # too slow to meet our own frame: rock
    assert np.isfinite(slow.lidar_ranges[3000:3004]).all()


def test_blind_column_overhead_is_open_until_seen():
    """The props hide straight up; a shaft must be climbable where we are, not only around through its walls."""
    a = Agent(0, 1, {"base": [0, 0, 1.5], "target": [150, -240, 20],
                     "lidar_channels": 16, "lidar_azimuth_steps": 256, "lidar_max_range": 35, "n_artifacts": 1})
    E, A = np.meshgrid(np.radians(np.linspace(-45, 45, 16)), np.linspace(-np.pi, np.pi, 256, endpoint=False), indexing="ij")
    dirs = np.stack([np.cos(E) * np.cos(A), np.cos(E) * np.sin(A), np.sin(E)], -1).reshape(-1, 3)
    r = np.where(dirs[:, 2] < 0.55, 3.0, np.inf)        # shaft walls 3 m around; nothing back from above 33 deg
    obs = Observation(0, 0, np.array([5.0, 0.0, 5.0]), np.zeros(3), 0, 0, 0, np.zeros((0, 7)),
                      dirs[np.isfinite(r)] * r[np.isfinite(r), None], dirs, r, 2.0, 0, 1, [], [], [], False, [], False,
                      lidar_mount=(0.0, 0.0, -0.13))
    a.integrate(obs)
    above = a.cell(obs.pos) + [0, 0, 6]
    assert a.known[tuple(above)] and a.L[tuple(above)] < 0 and a.assumed[tuple(above)]
    assert not a.known[tuple(a.cell(obs.pos) + [0, 0, 9])]          # 4 m at most
    r8 = np.where(dirs[:, 2] < 0.55, 0.8, np.inf)                  # a crack: walls 0.8 m around
    crack = replace(obs, lidar=dirs[np.isfinite(r8)] * r8[np.isfinite(r8), None], lidar_ranges=r8)
    a.integrate(crack)                                              # what we assumed over us is unknown again
    assert not a.known[tuple(above)] and not a.assumed.any()
    e = Agent(0, 1, a.info)
    e.integrate(crack)
    assert not e.assumed.any()
    # A shaft 4 m across with us 0.8 m from its east wall: the column goes over its middle, not over us.
    box = np.minimum(np.where(dirs[:, 0] > 0, 0.8, 3.2) / np.maximum(np.abs(dirs[:, 0]), 1e-9),
                     2.0 / np.maximum(np.abs(dirs[:, 1]), 1e-9))
    rb = np.where(dirs[:, 2] < 0.55, box, np.inf)
    f = Agent(0, 1, a.info)
    f.integrate(replace(obs, lidar=dirs[np.isfinite(rb)] * rb[np.isfinite(rb), None], lidar_ranges=rb))
    assert f.assumed[tuple(f.cell(obs.pos + [-1.2, 0, 3]))] and not f.assumed[tuple(f.cell(obs.pos + [0.4, 0, 3]))]
    b = Agent(0, 1, a.info)
    b.roof_gap = 2.4                                                # a roof 2.4 m up: its suction zone is near
    b.integrate(obs)
    assert not b.assumed.any()
    high = replace(obs, pos=np.array([5.0, 0.0, 20.5]))            # already at the survivor's level
    d = Agent(0, 1, a.info)
    d.integrate(high)
    assert not d.assumed.any()
    obs.gps = np.zeros(3)                                           # under open sky the column is no evidence of a cave
    c = Agent(0, 1, a.info)
    c.integrate(obs)
    assert not c.assumed.any()


def test_trail_home_joins_where_it_first_passed():
    """The way back out was flown 3.5 m from the way in, so no loop was cut; near the mouth the trail
    must lead out, not back along the return leg."""
    a = Agent(0, 1, {"base": [0, 0, 1.5], "target": [150, -240, 20],
                     "lidar_channels": 16, "lidar_azimuth_steps": 256, "lidar_max_range": 35, "n_artifacts": 1})
    for x in range(0, 60, 2):
        a.add_crumb(np.array([x, 0.0, 3.0]))
    for x in range(58, 6, -2):
        a.add_crumb(np.array([x, 0.0, 6.5]))
    assert max(p[0] for p in a.crumb_path(np.array([7.0, 0.0, 6.5]))) > 50   # unmapped: no shortcut taken
    a.known[:] = True                                                         # all mapped free
    path = a.crumb_path(np.array([7.0, 0.0, 6.5]))
    assert max(p[0] for p in path) < 10 and np.allclose(path[-1], a.land_spot)


def test_mapped_roof_caps_the_climb_when_the_beams_miss_it():
    """Straight up is blind: a roof seen earlier, now overhead, must still stop a climb (ceiling suction)."""
    a = Agent(0, 1, {"base": [0, 0, 1.5], "target": [150, -240, 20],
                     "lidar_channels": 16, "lidar_azimuth_steps": 256, "lidar_max_range": 35, "n_artifacts": 1})
    E, A = np.meshgrid(np.radians(np.linspace(-45, 45, 16)), np.linspace(-np.pi, np.pi, 256, endpoint=False), indexing="ij")
    dirs = np.stack([np.cos(E) * np.cos(A), np.cos(E) * np.sin(A), np.sin(E)], -1).reshape(-1, 3)
    r = np.where(dirs[:, 2] < 0.55, 3.0, np.inf)        # walls 3 m around; nothing back from above 33 deg
    obs = Observation(0, 0, np.array([5.0, 0.0, 5.0]), np.zeros(3), 0, 0, 0, np.zeros((0, 7)),
                      dirs[np.isfinite(r)] * r[np.isfinite(r), None], dirs, r, 2.0, 0, 1, [], [], [], False, [], False,
                      lidar_mount=(0.0, 0.0, -0.13))
    assert a.climb_cap(obs) == 1.5
    roof = a.cell(obs.pos) + [0, 0, 2]                  # rock mapped about 1 m over us
    a.known[tuple(roof)], a.L[tuple(roof)] = True, 6
    assert a.climb_cap(obs) == 0.0 and a.roof_gap <= 1.0


def test_wall_leaning_over_the_climb_brakes_it():
    """A wall that leans in over us brakes the climb before it is overhead. Seed 3's shaft wall leans about 37 deg
    from vertical, too steep for the roof fit (|normal z| > 0.6); this one leans 30 deg."""
    a = Agent(0, 1, {"base": [0, 0, 1.5], "target": [150, -240, 20],
                     "lidar_channels": 16, "lidar_azimuth_steps": 256, "lidar_max_range": 35, "n_artifacts": 1})
    E, A = np.meshgrid(np.radians(np.linspace(-45, 45, 16)), np.linspace(-np.pi, np.pi, 256, endpoint=False), indexing="ij")
    dirs = np.stack([np.cos(E) * np.cos(A), np.cos(E) * np.sin(A), np.sin(E)], -1).reshape(-1, 3)
    h, up = np.hypot(dirs[:, 0], dirs[:, 1]), dirs[:, 2]
    k = np.tan(np.radians(30))
    with np.errstate(divide="ignore", invalid="ignore"):
        straight = np.where(-dirs[:, 1] > 0, 0.8 / -dirs[:, 1], np.inf)       # wall at y = -0.8
        # Upright to 0.25 m above us, then leaning in: y = -(0.8 - k (z - 0.25)).
        lean = np.where(-dirs[:, 1] + k * up > 0, (0.8 + 0.25 * k) / (-dirs[:, 1] + k * up), np.inf)
    lean = np.where(straight * up < 0.25, straight, lean)

    def climb(wall):
        r = np.minimum(np.where(up < 0.55, 3.0 / np.maximum(h, 1e-9), np.inf), wall)
        r[up >= 0.55] = np.inf                           # nothing back from above 33 deg
        obs = Observation(0, 0, np.array([5.0, 0.0, 5.0]), np.zeros(3), 0, 0, 0, np.zeros((0, 7)),
                          dirs[np.isfinite(r)] * r[np.isfinite(r), None], dirs, r, 2.0, 0, 1, [], [], [], False, [],
                          False, lidar_mount=(0.0, 0.0, -0.13))
        return a.climb_cap(obs)

    beside = climb(straight)
    assert 1.0 < beside < 1.5                              # rock 0.8 m beside: wall turbulence, climb a bit slower
    assert 0.5 <= climb(lean) < 0.7 and a.roof_gap > 1.95      # no roof found: the lean alone brakes it
    assert a.lean_away[1] > 0.9                          # and the way out is away from the wall (+y)

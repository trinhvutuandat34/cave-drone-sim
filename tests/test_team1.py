"""Team 1 agent: the outdoor leg ends at the cave entrance without errors or hits (errors inside
an agent are caught by the simulator and leave the drone hovering, so a broken agent otherwise
looks idle), and the voxel map it builds there lies on the real rock."""
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from agents.team1 import HIT, L_MAX, OCC_L, RES, TeamAgent, VoxelMap
from cavesim.sim import Simulator

MAPS = Path(__file__).resolve().parent.parent / "maps"


def test_map_marks_the_wall_and_carves_the_way_to_it():
    m = VoxelMap([-5, -5, -5], [15, 5, 5])
    y, z = np.meshgrid(np.linspace(-2, 2, 21), np.linspace(-2, 2, 21))
    wall = np.c_[np.full(y.size, 5.1), y.ravel(), z.ravel()]
    m.integrate(np.zeros(3), wall, np.ones(len(wall), bool))
    w = tuple(m.cells([[5.1, 0, 0]])[0])
    assert m.L[w] == HIT < OCC_L                                     # one return is not rock yet
    for _ in range(5):
        m.integrate(np.zeros(3), wall, np.ones(len(wall), bool))
    assert m.L[w] == L_MAX and m.L[tuple(m.cells([[2.0, 0, 0]])[0])] < 0   # rock at the wall, free before it
    assert m.L[tuple(m.cells([[8.0, 0, 0]])[0])] == 0                       # behind it: never seen
    assert np.all(np.abs(m.occupied()[:, 0] - 5.25) < 1e-9)
    assert m.free_along(np.zeros(3), np.array([[1.0, 0, 0]]), 8.0)[0] == 5.0               # up to the wall cell
    assert m.free_along(np.zeros(3), np.array([[-1.0, 0, 0]]), 8.0)[0] == 0.5              # never seen: blocks
    assert m.free_along(np.zeros(3), np.array([[-1.0, 0, 0]]), 4.0, unknown_blocks=False)[0] == 4.0


def test_enters_the_cave_without_hits_and_maps_the_rock():
    sim = Simulator(MAPS / "rescue_easy", 1, TeamAgent, lidar="lite", seed=0)
    try:
        d = sim.drones[0]
        entrance = np.array(sim.meta["entrance"])
        closest = np.inf
        while sim.step() and sim.t < 45.0:
            assert d.error is None, d.error
            closest = min(closest, np.linalg.norm(d.true_pos() - entrance))
        assert closest < 3.0                                       # step 2: through the entrance
        assert d.hits == [] and d.status == "flying"               # step 4: no rock touched ...
        assert d.true_pos()[0] > 45.0                              # ... on the way 30+ m down the tunnel
        occ = sim.agents[0].map.occupied()
        mid = d.true_pos() / 2
        rock = surface_points(MAPS / "rescue_easy", mid, np.linalg.norm(mid) + 20.0)   # all the way from base
        off = cKDTree(rock).query(occ)[0]
        assert len(occ) > 5000
        # step 3: a cell centre is <= 0.43 m from rock in it; a return off by a little (attitude error, what
        # deskew leaves) lands one cell over (<= 0.75 m). The rest: odometry drift (the map is in the odom
        # frame, the mesh in the world's) and the base station, not in the cave mesh. Measured: 98.9-99.2 %.
        assert np.median(off) < 0.3 and np.mean(off < 1.5 * RES) > 0.98, np.percentile(off, [50, 95, 99])
    finally:
        sim.close()


def surface_points(map_dir, centre, radius, spacing=0.1):
    """Points ~spacing apart on the cave mesh within radius of centre (ground truth, tests only)."""
    m = np.load(map_dir / "mesh.npz")
    tri = m["vertices"][m["faces"]].astype(float)
    tri = tri[np.linalg.norm(tri.mean(axis=1) - centre, axis=1) < radius + 5.0]
    area = 0.5 * np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
    rng = np.random.default_rng(0)
    k = rng.choice(len(tri), int(area.sum() / spacing ** 2) + 1, p=area / area.sum())
    a, b = rng.random((2, len(k), 1))
    flip = a + b > 1
    a, b = np.where(flip, 1 - a, a), np.where(flip, 1 - b, b)
    t = tri[k]
    return t[:, 0] + a * (t[:, 1] - t[:, 0]) + b * (t[:, 2] - t[:, 0])

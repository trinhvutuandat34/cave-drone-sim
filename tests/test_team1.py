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


def test_reaches_the_entrance_and_maps_the_rock_there():
    sim = Simulator(MAPS / "rescue_easy", 1, TeamAgent, lidar="lite", seed=0)
    try:
        d = sim.drones[0]
        entrance = np.array(sim.meta["entrance"])
        while sim.step() and sim.t < 20.0:
            assert d.error is None, d.error
        assert np.linalg.norm(d.true_pos() - entrance) < 3.0
        assert d.hits == [] and d.status == "flying"
        occ = sim.agents[0].map.occupied()
        rock = surface_points(MAPS / "rescue_easy", d.true_pos(), 40.0)    # the whole way from base is mapped
        off = cKDTree(rock).query(occ)[0]
        assert len(occ) > 1000
        # a cell centre is <= 0.43 m from rock in it; the few misses are the base station, not in the cave mesh
        assert np.mean(off < RES) > 0.99, np.percentile(off, [50, 95, 99])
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

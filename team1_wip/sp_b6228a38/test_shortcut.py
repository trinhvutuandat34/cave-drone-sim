"""Self-check of TeamAgent.shortcut (SHORTCUT switch) on synthetic grids.

python test_shortcut.py <repo with the SHORTCUT build of agents/team1.py>
"""
import sys

import numpy as np
from scipy import ndimage
from skimage.graph import MCP_Geometric

sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else ".")
from agents.team1 import TeamAgent  # noqa: E402


def turns(p):
    d = np.diff(p, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    return int(((d[1:] * d[:-1]).sum(1) < np.cos(np.radians(10))).sum())


# A pillar of rock: the grid route staircases round it; the shortcut must not come nearer rock than it did.
rock = np.zeros((40, 20, 10), bool)
rock[18:22, 0:12, :] = True
rc = ndimage.distance_transform_edt(~rock) * 0.5
cost = np.where(~rock, 1.0 + 6.0 * np.maximum(1.5 - rc, 0), np.inf)
mcp = MCP_Geometric(cost, fully_connected=True)
mcp.find_costs([(2, 2, 2)])
cells = np.array(mcp.traceback((37, 2, 7)))
out = TeamAgent.shortcut(cells, cost, rc)
assert len(out) == len(cells) and np.allclose(out[0], cells[0]) and np.allclose(out[-1], cells[-1])
fine = np.concatenate([a + np.linspace(0, 1, 20)[:, None] * (b - a) for a, b in zip(out[:-1], out[1:])])
q = tuple(np.rint(fine).astype(int).T)
assert np.isfinite(cost[q]).all(), "crossed rock"
assert rc[q].min() >= min(1.5, rc[tuple(cells.T)].min()) - 0.4, (rc[q].min(), rc[tuple(cells.T)].min())
assert turns(out) < turns(cells.astype(float))
# Open box, goal 2 m higher: the climb is spread out and monotonic, no 0.5 m layer steps.
cost2 = np.ones((40, 10, 10))
mcp2 = MCP_Geometric(cost2, fully_connected=True)
mcp2.find_costs([(1, 5, 2)])
c2 = np.array(mcp2.traceback((38, 5, 6)))
o2 = TeamAgent.shortcut(c2, cost2, np.full(cost2.shape, 3.0))
assert (np.diff(o2[:, 2]) >= -1e-9).all() and np.abs(np.diff(o2[:, 2])).max() < 0.5
print("ok: turns", turns(cells.astype(float)), "->", turns(out), "; max layer step", np.abs(np.diff(o2[:, 2])).max().round(2))

"""Self-check of TeamAgent.flown_course (FLOWN_UP + LAT_R). python test_lat.py <repo with the candidate agents/>"""
import sys
import numpy as np
from scipy import ndimage
sys.path.insert(0, sys.argv[1])
import agents.team1 as t1

RES, f = t1.RES, t1.TeamAgent.flown_course
assert t1.LAT_R == 5.0 and t1.LAT_LIFT == 2.5 and RES == 0.5
# Toy shaft: 41 x 41 x 40 cells of open air, one flown column at (20, 20) from z cell 0 to 10, a floor everywhere.
shape = (41, 41, 40)
flown = np.zeros(shape, bool); flown[20, 20, :11] = True
passable, floor_ok = np.ones(shape, bool), np.ones(shape, bool)
c = f(flown, passable, floor_ok)
assert c[20, 20].all()                                   # the column itself, up to the top
lo = 10 + int(t1.LAT_LIFT / RES)                        # first layer that spreads: 2.5 m over the flown top
assert c[30, 30, lo:].all() and c[10, 10, lo:].all()      # 5 m box corners
assert not c[30, 30, :lo].any() and not c[31, 20, :].any()  # under the lift / outside the box
# A rock layer over the column stops it and everything over it; floor_ok limits the spread.
p2 = passable.copy(); p2[20, 20, 25] = False
c2 = f(flown, p2, floor_ok)
assert c2[20, 20, 24] and not c2[20, 20, 25:].any() and not c2[25, 25, 25:].any() and c2[25, 25, lo:25].all()
fo = floor_ok.copy(); fo[25, 25, :] = False
assert not f(flown, passable, fo)[25, 25].any()
# Same as the screened inline code (7bc8b475, LAT_R=5.0) on random maps.
rng = np.random.default_rng(1)
for _ in range(20):
    fl = rng.random(shape) < 0.002; pa = rng.random(shape) < 0.9; fk = rng.random(shape) < 0.95
    over = fl.copy(); lift = np.zeros(shape, np.int16)
    for k in range(1, shape[2]):
        over[:, :, k] |= over[:, :, k - 1] & pa[:, :, k]
        lift[:, :, k] = np.where(fl[:, :, k], 0, lift[:, :, k - 1] + 1)
    ref = over & fk
    src = over & ~fl & (lift * RES >= 2.5) & fk
    ref |= ndimage.maximum_filter(src, size=(21, 21, 1)) & pa & fk
    assert np.array_equal(f(fl, pa, fk), ref)
print("ok: flown_course toy shaft and 20 random maps match the screened code")

"""Patch agents/team1.py (b6228a38: 264ebef8 + SHORTCUT switch) with the LAT_R switch, default off."""
import sys
from pathlib import Path
p = Path(sys.argv[1]) / "agents" / "team1.py"
s = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in s else "\n"
s = s.replace("\r\n", "\n")
a = "FLOWN_UP = True                             # trial: cells straight over a flown cell (no rock between) count as course\n"
assert s.count(a) == 1
s = s.replace(a, a + "LAT_R = 0.0                                 # trial: m beside FLOWN_UP columns (LAT_LIFT over their flown top) that count as course (0: off)\n"
                     "LAT_LIFT = 2.5                              # trial: m over a column's flown top where its course starts spreading sideways\n")
b = """                over = self.flown[sl].copy()
                passable = known & (self.L[sl] <= 0)
                for k in range(1, over.shape[2]):
                    over[:, :, k] |= over[:, :, k - 1] & passable[:, :, k]
                course |= over & ((z - floor) * RES < 30)
"""
assert s.count(b) == 1
s = s.replace(b, """                flown = self.flown[sl]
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
""")
p.write_bytes(s.replace("\n", nl).encode("utf-8"))
print("patched", p, "newline", repr(nl))

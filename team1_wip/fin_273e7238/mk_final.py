"""Final candidate: 264ebef8 + LAT_R (on, 5 m; LAT_LIFT 2.5) with the FLOWN_UP/LAT course in a static method.
python mk_final.py <264ebef8 team1.py> <out team1.py>. Same behaviour as 7bc8b475 with LAT_R=5.0."""
import sys
from pathlib import Path
s = Path(sys.argv[1]).read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in s else "\n"
s = s.replace("\r\n", "\n")
a = "FLOWN_UP = True                             # trial: cells straight over a flown cell (no rock between) count as course\n"
assert s.count(a) == 1
s = s.replace(a, a + "LAT_R = 5.0                                 # m beside FLOWN_UP columns (LAT_LIFT over their flown top) that count as course (0: off)\n"
                     "LAT_LIFT = 2.5                              # m over a column's flown top where its course starts spreading sideways\n")
b = """                over = self.flown[sl].copy()
                passable = known & (self.L[sl] <= 0)
                for k in range(1, over.shape[2]):
                    over[:, :, k] |= over[:, :, k - 1] & passable[:, :, k]
                course |= over & ((z - floor) * RES < 30)
"""
assert s.count(b) == 1
s = s.replace(b, """                course |= self.flown_course(self.flown[sl], known & (self.L[sl] <= 0), (z - floor) * RES < 30)
""")
c = "    @staticmethod\n    def roomiest(p, reach=3.0):\n"
assert s.count(c) == 1
s = s.replace(c, '''    @staticmethod
    def flown_course(flown, passable, floor_ok):
        """Course from where we flew (FLOWN_UP): every passable cell straight over a flown cell, up to the next rock,
        with floor_ok (a floor measured within 30 m). With LAT_R > 0 also the passable floor_ok air within a LAT_R
        box (same layer) of such a column's cells that are LAT_LIFT or more over its flown top."""
        over = flown.copy()
        lift = np.zeros(over.shape, np.int16)        # cells over the column's flown top
        for k in range(1, over.shape[2]):
            over[:, :, k] |= over[:, :, k - 1] & passable[:, :, k]
            lift[:, :, k] = np.where(flown[:, :, k], 0, lift[:, :, k - 1] + 1)
        course = over & floor_ok
        if LAT_R > 0:
            # The roof of a tall shaft stays out of the beams' sight; only the columns we flew under counted, so
            # from the top of a climb the path to a ledge 3-6 m aside went 8-12 m back down to where an overhang
            # had been seen and up again (13 of 21 runs of 264ebef8 dipped, ~30 s each). Where we flew, the
            # referee's ray found rock within 30 m up; a roof rising under half as fast as we move aside keeps a
            # cell LAT_LIFT >= LAT_R / 2 over that flown top within 30 m too. Box, not disk.
            r = int(round(LAT_R / RES))
            src = over & ~flown & (lift * RES >= LAT_LIFT) & floor_ok
            course |= ndimage.maximum_filter(src, size=(2 * r + 1, 2 * r + 1, 1)) & passable & floor_ok
        return course

''' + c)
Path(sys.argv[2]).write_bytes(s.replace("\n", nl).encode("utf-8"))
print("wrote", sys.argv[2])

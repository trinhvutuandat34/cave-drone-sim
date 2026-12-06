"""Localisation and mission metrics from telem.py logs: the agent's (corrected) position against the truth.

python slamstats.py tel_*.npz
"""
import re
import sys
from pathlib import Path

import numpy as np

for f in sys.argv[1:]:
    D = np.load(f)
    c = {k: i for i, k in enumerate(D["cols"])}
    L = D["log"]
    col = lambda *k: L[:, [c[x] for x in k]]           # noqa: E731
    t, ph = L[:, 0], L[:, c["phase"]].astype(int)
    err = np.linalg.norm(col("x", "y", "z") - col("tx", "ty", "tz"), axis=1)
    sc = str(D["score"])
    lap = re.search(r"'lap_time_s': ([\d.]+|None)", sc).group(1)
    seen = np.flatnonzero(L[:, c["survivor"]] > 0)
    i_res = seen[0] if len(seen) else len(L) - 1
    back = np.flatnonzero(ph == 3)
    hit, fly = L[:, c["hit"]], np.isin(ph, [1, 2, 3])
    land = np.flatnonzero(ph >= 4)
    end = col("tx", "ty")[-1] - col("tx", "ty")[0]          # take-off spot stands in for the base
    print(f"== {Path(f).stem}: success {'True' in sc.split('success')[1][:8]}, lap {lap}"
          f" | phases " + ", ".join(f"{p} {0.1 * (ph == i).sum():.0f}" for i, p in [(1, "out"), (2, "search"), (3, "back")])
          + f" s | survivor seen {t[i_res]:.0f} s")
    print(f"   position error: at survivor {err[i_res]:.2f}, max outbound {np.nanmax(err[ph <= 2]):.2f},"
          f" return start {err[back[0]] if len(back) else np.nan:.2f}, max return {np.nanmax(err[back]) if len(back) else np.nan:.2f},"
          f" end {err[-1]:.2f} m | landed {np.hypot(*end):.2f} m from take-off"
          f" | hits in flight {int(((hit > 0) & fly).sum())} (worst {hit[fly].max():.2f}),"
          f" touchdown {int((hit[land] > 0).sum()) if len(land) else 0} (worst {hit[land].max() if len(land) else 0:.2f})")

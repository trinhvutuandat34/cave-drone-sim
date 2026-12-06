"""Per-seed laps of a validation sweep against the validated agent (0adabf69, 7d87055).

python valcmp.py <repo with runs/> <hash prefix>
"""
import glob
import json
import re
import sys

import numpy as np

BASE = {"std": [315.9, 320.8, 391.7, 311.1, 312.0, 321.9, 346.5, 320.5, 325.6, 320.4],
        "e20": [349.4, 329.6, 325.3, 398.0, 393.4, 345.2, 348.2, 385.1, 332.9, 388.2]}
BASE_HIT = {"std": [0.89, 0.76, 0.56, 0.0, 0.72, 0.0, 0.87, 0.9, 0.4, 0.86],
            "e20": [0.52, 0.9, 0.6, 1.17, 0.44, 0.78, 0.87, 0.5, 0.0, 0.72]}
rows = {}
for f in glob.glob(f"{sys.argv[1]}/runs/team1_rescue_easy*.json"):
    r = json.load(open(f, encoding="utf-8"))
    if not r.get("sources", {}).get("team1.py", "").startswith(sys.argv[2]):
        continue
    s = r["score"]
    rows[("e20" if "_err20_" in f else "std", int(re.search(r"seed(\d+)_", f).group(1)))] = (
        s["success"], s["lap_time_s"], s["collisions"][0], s["worst_hit_ms"][0])
for kind in ("std", "e20"):
    d = []
    for seed in range(10):
        if (kind, seed) not in rows:
            continue
        ok, lap, n, worst = rows[kind, seed]
        b = BASE[kind][seed]
        d.append(lap - b if ok and lap else np.nan)
        print(f"{kind} seed {seed}: success {ok} lap {lap} (validated {b}, {d[-1]:+.1f}) hits {n} worst {worst:.2f}"
              f" (validated {BASE_HIT[kind][seed]:.2f})")
    if d:
        print(f"  {kind}: {len(d)} runs, median change {np.nanmedian(d):+.1f} s, mean {np.nanmean(d):+.1f} s")
print(f"{len(rows)}/20 done, {sum(not v[0] for v in rows.values())} failed")

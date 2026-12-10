"""Screening of MAP_BRAKE=2.0 (team1 cd72559c, mb_*.npz) against 944818d4 (laps, the rule) and cfeb459b (contacts,
information) on the same seeds. Rules fixed in NOTES 2026-12-10 12:10 before any run.

python scrmb.py <944818d4 runs dir> <cfeb459b runs dir> [mb_*.npz ...]
"""
import glob
import sys

import numpy as np

from compare import S1, candidate, incumbent

fast, safe = sys.argv[1], sys.argv[2]
rows = []
for f in sys.argv[3:] or sorted(glob.glob("mb_*.npz")):
    seed, err, meta, C = candidate(f)
    assert meta["settings"]["MAP_BRAKE"] == 2.0 and meta["cavesim_stock"], f
    B, K = incumbent(fast, seed, err, "944818d4"), incumbent(safe, seed, err, "cfeb459b")
    D = np.load(f)
    c = {k: i for i, k in enumerate(D["cols"])}
    mb = D["log"][:, c["mb"]]
    # mb = |out| / |in| of map_brake; a zero command from upstream also logs 0, so count only ticks that still move
    mb = np.where(np.linalg.norm(D["log"][:, [c["cx"], c["cy"], c["cz"]]], axis=1) > 0.05, mb, np.nan)
    rows.append(dict(seed=seed, err=err, C=C, B=B))
    print(f"{f:14s} {'e20' if err else 'std'} s{seed} | {C['status']} | lap {C['lap']:.1f} (944818d4 {B['lap']:.1f}, "
          f"{C['lap'] - B['lap']:+.1f}) | in-flight/td {C['fl']}/{C['td']} worst {C['worst']:.2f} (944818d4 "
          f"{B['fl']}/{B['td']} {B['worst']:.2f}, cfeb459b {K['fl']}/{K['td']} {K['worst']:.2f}) | land {C['land']:.2f} | "
          f"braking {0.1 * (mb < 0.99).sum():.1f} s, min factor {np.nanmin(mb) if np.isfinite(mb).any() else np.nan:.2f} (moving ticks)")
if rows:
    fails = []
    if not all(r["C"]["ok"] and r["C"]["land"] <= 3.0 for r in rows):
        fails.append("not all rescued, returned and landed within 3.0 m")
    for r in rows:
        w, tag = r["C"]["worst"], (r["seed"], r["err"])
        if tag == (0, 20.0) and not w < 1.0:
            fails.append(f"e20 s0 worst {w:.2f} >= 1.0")
        if tag == (8, 20.0) and w > 1.38 or tag != (8, 20.0) and w >= S1:
            fails.append(f"{'e20' if r['err'] else 'std'} s{r['seed']} worst {w:.2f}")
    fl = sum(r["C"]["fl"] for r in rows)
    if fl > 11:
        fails.append(f"in-flight {fl} > 11")
    lap_d = np.mean([r["C"]["lap"] - r["B"]["lap"] for r in rows])
    if not lap_d <= 5.0:
        fails.append(f"mean lap {lap_d:+.1f} s > +5")
    print(f"n {len(rows)}: mean lap diff {lap_d:+.1f} s vs 944818d4, in-flight {fl} (944818d4 "
          f"{sum(r['B']['fl'] for r in rows)}); " + ("PASS so far" if not fails else "FAIL: " + "; ".join(fails))
          + (" (rule needs all 6 runs)" if len(rows) < 6 else ""))

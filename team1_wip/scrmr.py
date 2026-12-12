"""Screening of MAP_R=30 (mapping range 15 -> 30 m) on team1 264ebef8 (mr_*.npz) against the same flight code at 15 m
(rc_*.npz: da0b9792 with ROOF_CONFIRM=True, identical to 264ebef8) on the same seeds. Rule fixed in NOTES 2026-12-11
10:50 before any result.

python scrmr.py <dir with rc_*.npz> [mr_*.npz ...]
"""
import glob
import os
import sys

import numpy as np

from compare import S1, candidate


def outbound(f):
    """Outbound true path length (m) and time (s)."""
    D = np.load(f)
    c = {k: i for i, k in enumerate(D["cols"])}
    L = D["log"]
    m = L[:, c["phase"]] == 1
    T = L[m][:, [c["tx"], c["ty"], c["tz"]]]
    return np.linalg.norm(np.diff(T, axis=0), axis=1).sum(), 0.1 * m.sum()


base = sys.argv[1]
rows = []
for f in sys.argv[2:] or sorted(glob.glob("mr_*.npz")):
    seed, err, meta, C = candidate(f)
    assert meta["settings"]["MAP_R"] == 30.0 and meta["cavesim_stock"], f
    assert meta["sha256_lf"]["agents/team1.py"].startswith("264ebef8"), f
    bf = os.path.join(base, f"rc_{'e20_' if err else ''}s{seed}.npz")
    _, _, bmeta, B = candidate(bf)
    assert bmeta["settings"]["ROOF_CONFIRM"] is True
    od, ot = outbound(f)
    bd, bt = outbound(bf)
    rows.append(dict(C=C, B=B, od=od, bd=bd))
    print(f"{os.path.basename(f):16s} {'e20' if err else 'std'} s{seed} | {C['status']} | lap {C['lap']:.1f} (15 m {B['lap']:.1f}, "
          f"{C['lap'] - B['lap']:+.1f}) | outbound {od:.0f} m {ot:.1f} s ({bd:.0f} m {bt:.1f} s) | in-flight/td "
          f"{C['fl']}/{C['td']} worst {C['worst']:.2f} ({B['fl']}/{B['td']} {B['worst']:.2f}) | land {C['land']:.2f}")
if rows:
    fails = []
    if not all(r["C"]["ok"] and r["C"]["land"] <= 3.0 for r in rows):
        fails.append("not all rescued, returned and landed within 3.0 m")
    worst = max(r["C"]["worst"] for r in rows)
    if not worst < S1:
        fails.append(f"worst hit {worst:.2f} >= {S1}")
    fl, fb = sum(r["C"]["fl"] for r in rows), sum(r["B"]["fl"] for r in rows)
    if fl > fb:
        fails.append(f"in-flight {fl} > 15 m's {fb}")
    lap_d = np.mean([r["C"]["lap"] - r["B"]["lap"] for r in rows])
    if not lap_d <= -5.0:
        fails.append(f"mean lap {lap_d:+.1f} s not <= -5")
    od_d = np.mean([r["od"] - r["bd"] for r in rows])
    if not od_d < 0:
        fails.append(f"mean outbound distance {od_d:+.0f} m not shorter")
    print(f"n {len(rows)}: mean lap diff {lap_d:+.1f} s, outbound {od_d:+.0f} m, in-flight {fl} vs {fb}, worst {worst:.2f}; "
          + ("PASS so far" if not fails else "FAIL: " + "; ".join(fails)) + (" (rule needs all 6 runs)" if len(rows) < 6 else ""))

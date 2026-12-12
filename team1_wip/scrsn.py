"""Screening of SEARCH_NEAR=True (team1 267973de) on e20 s8 with HINT_BAND=True, against hb_e20_s8 (the same build
without it, d1d5d204: 196 s circling the survivor's chamber 21-34 m from the hint, lap 528.0) and 944818d4 on the
seed (lap 418.1). Rule fixed in NOTES 2026-12-10 14:56 before the run.

python scrsn.py <sn_e20_s8.npz> <hb_e20_s8.npz> <944818d4 runs dir>
"""
import sys

import numpy as np

from compare import S1, candidate, incumbent

f, ref, fast = sys.argv[1:4]
seed, err, meta, C = candidate(f)
assert meta["settings"]["SEARCH_NEAR"] is True and meta["settings"]["HINT_BAND"] is True and meta["cavesim_stock"]
assert (seed, err) == (8, 20.0)
B, H = incumbent(fast, 8, 20.0, "944818d4"), candidate(ref)[3]
D, R = np.load(f), np.load(ref)
c = {k: i for i, k in enumerate(D["cols"])}
on = np.flatnonzero(D["log"][:, c["searching"]] > 0)
t_s = D["log"][on[0], 0] if len(on) else np.inf
t_h = R["log"][np.flatnonzero(R["log"][:, c["searching"]] > 0)[0], 0]
k = min(int(np.searchsorted(D["log"][:, 0], t_s)), len(R["log"]))    # ticks before the search began
xyz = [c["t"], c["tx"], c["ty"], c["tz"]]
same = float(np.abs(D["log"][:k, xyz] - R["log"][:k, xyz]).max()) if k else 0.0
print(f"e20 s8 | {C['status']} | lap {C['lap']:.1f} (hb {H['lap']:.1f}, 944818d4 {B['lap']:.1f}) | rescue {C['res']:.1f} "
      f"(hb {H['res']:.1f}, 944818d4 {B['res']:.1f}) | search from {t_s:.1f} (hb {t_h:.1f}) | same as hb "
      f"before it: max diff {same:.4f} | in-flight/td {C['fl']}/{C['td']} worst {C['worst']:.2f} | land {C['land']:.2f}")
fails = []
if not (C["ok"] and C["land"] <= 3.0):
    fails.append("not rescued, returned and landed within 3.0 m")
if C["worst"] >= S1:
    fails.append(f"worst hit {C['worst']:.2f}")
if C["fl"] > 1:
    fails.append(f"in-flight {C['fl']} > 1")
if same > 0.01:
    fails.append(f"differs from hb before the search ({same:.3f} m)")
if not t_s <= 230.0:
    fails.append(f"search from {t_s:.1f} > 230")
if not C["lap"] < B["lap"]:
    fails.append(f"lap {C['lap']:.1f} >= 944818d4 {B['lap']:.1f}")
print("PASS" if not fails else "FAIL: " + "; ".join(fails))

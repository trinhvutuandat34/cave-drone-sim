"""Screening of ROOM2=2.0 (team1 957f7282, rm_*.npz) against 944818d4 on the same seeds: laps and contacts from its
validation runs, start-slot time from their true trails, rock proximity from its fu_* telemetry (same laps).
Rule fixed in NOTES 2026-12-10 14:00 before any run.

python scrrm.py <944818d4 runs dir> <fu telemetry dir> [rm_*.npz ...]
"""
import glob
import json
import re
import sys

import numpy as np

from compare import S1, candidate, incumbent


def start_slot(t, P, t_res):
    """Outbound seconds from x 14 to x 36 (the start slot), on 0.5 s samples like the validation trails."""
    k = np.searchsorted(t, np.arange(0.0, t[-1], 0.5) - 1e-6).clip(0, len(t) - 1)
    t, P = t[k], P[k]
    o = t < t_res
    return t[np.flatnonzero(o & (P[:, 0] >= 36))[0]] - t[np.flatnonzero(o & (P[:, 0] >= 14))[0]]


def near_rock(f):
    """Outbound seconds with true clearance under 0.8 m (telemetry 'clear')."""
    D = np.load(f)
    c = {k: i for i, k in enumerate(D["cols"])}
    L = D["log"]
    return 0.1 * ((L[:, c["phase"]] == 1) & (L[:, c["clear"]] < 0.8)).sum()


fast, tel = sys.argv[1], sys.argv[2]
rows = []
for f in sys.argv[3:] or sorted(glob.glob("rm_*.npz")):
    seed, err, meta, C = candidate(f)
    assert meta["settings"]["ROOM2"] == 2.0 and meta["cavesim_stock"], f
    B = incumbent(fast, seed, err, "944818d4")
    D = np.load(f)
    c = {k: i for i, k in enumerate(D["cols"])}
    L = D["log"]
    cs = start_slot(L[:, 0], L[:, [c["tx"], c["ty"], c["tz"]]], C["res"])
    jf = next(x for x in glob.glob(f"{fast}/team1_rescue_easy_{'err20_' if err else ''}seed{seed}_*.json")
              if json.load(open(x, encoding="utf-8")).get("sources", {}).get("team1.py", "").startswith("944818d4"))
    T = np.array(json.load(open(jf, encoding="utf-8"))["true"][0])
    bs = start_slot(np.arange(len(T)) * 0.5, T, B["res"])
    ref = f"{tel}/fu_{'e20_' if err else ''}s{seed}.npz"
    nr, nb = near_rock(f), (near_rock(ref) if glob.glob(ref) else np.nan)
    rows.append(dict(seed=seed, err=err, C=C, B=B, cs=cs, bs=bs))
    print(f"{f:14s} {'e20' if err else 'std'} s{seed} | {C['status']} | lap {C['lap']:.1f} (944818d4 {B['lap']:.1f}, "
          f"{C['lap'] - B['lap']:+.1f}) | start slot {cs:.1f} s ({bs:.1f}) | in-flight/td {C['fl']}/{C['td']} worst "
          f"{C['worst']:.2f} ({B['fl']}/{B['td']} {B['worst']:.2f}) | outbound < 0.8 m off rock {nr:.1f} s ({nb:.1f}) | "
          f"land {C['land']:.2f}")
if rows:
    fails = []
    if not all(r["C"]["ok"] and r["C"]["land"] <= 3.0 for r in rows):
        fails.append("not all rescued, returned and landed within 3.0 m")
    worst = max(r["C"]["worst"] for r in rows)
    if not worst < S1:
        fails.append(f"worst hit {worst:.2f} >= {S1}")
    fl, fb = sum(r["C"]["fl"] for r in rows), sum(r["B"]["fl"] for r in rows)
    if fl > fb + 1:
        fails.append(f"in-flight {fl} > 944818d4 {fb} + 1")
    cs, bs = np.mean([r["cs"] for r in rows]), np.mean([r["bs"] for r in rows])
    if not cs <= bs - 1.5:
        fails.append(f"start slot {cs:.1f} s not 1.5 s under {bs:.1f}")
    lap_d = np.mean([r["C"]["lap"] - r["B"]["lap"] for r in rows])
    if not lap_d <= 0.0:
        fails.append(f"mean lap {lap_d:+.1f} s > 0")
    print(f"n {len(rows)}: mean lap diff {lap_d:+.1f} s, start slot {cs:.1f} vs {bs:.1f} s, in-flight {fl} vs {fb}; "
          + ("PASS so far" if not fails else "FAIL: " + "; ".join(fails))
          + (" (rule needs all 6 runs)" if len(rows) < 6 else ""))

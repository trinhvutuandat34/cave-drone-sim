"""Screening of AIM_INTERP=True + FLOOR_GUARD=3.5 (team1 eb7203a3, ag_*.npz) against cfeb459b on the same seeds.
Rules fixed in NOTES 2026-12-09 20:10 before any run finished.

python scrag.py <cfeb459b runs dir> [ag_*.npz ...]

Base laps and contacts: cfeb459b's evaluator runs. Base smoothness: ck_*.npz on the same seeds (cfeb459b + CLIMB_KEEP,
the same flight until the shaft). Hole: ticks off course by the sim's own ray test (cavesim.flyable.Course) near x 145.5-152.5, y -180.5..-169.5,
z < 4 (NOTES 2026-12-08 17:15); the lowest true height in the box is shown for information (rule amended 20:25).
"""
import glob
import sys

import numpy as np

from compare import candidate, incumbent

sys.path.insert(0, "..")
from cavesim.flyable import Course          # noqa: E402

COURSE = Course("../maps/rescue_easy")

HOLE = (145.5, 152.5, -180.5, -169.5)


def smooth(f):
    D = np.load(f)
    c = {k: i for i, k in enumerate(D["cols"])}
    L = D["log"]
    ph = L[:, c["phase"]].astype(int)
    cmd, T = L[:, [c["cx"], c["cy"], c["cz"]]], L[:, [c["tx"], c["ty"], c["tz"]]]
    r = {}
    for P, k in ((1, "out"), (3, "back")):
        o = np.flatnonzero(ph == P)[1:]
        r[k + "_s"] = 0.1 * len(o)
        r[k + "_steps"] = (np.linalg.norm(cmd[o] - cmd[o - 1], axis=1) > 0.5).sum() / max(len(o) / 600, 1e-9)
    m = (T[:, 0] > HOLE[0]) & (T[:, 0] < HOLE[1]) & (T[:, 1] > HOLE[2]) & (T[:, 1] < HOLE[3])
    r["hole_z"] = T[m, 2].min() if m.any() else np.inf
    near = (T[:, 0] > HOLE[0] - 3) & (T[:, 0] < HOLE[1] + 3) & (T[:, 1] > HOLE[2] - 3) & (T[:, 1] < HOLE[3] + 3) & (T[:, 2] < 4)
    r["off"] = 0.1 * (~COURSE.on_course(T[near])).sum() if near.any() else 0.0    # the sim's own ray test
    return r


runs = sys.argv[1]
rows = []
for f in sys.argv[2:] or sorted(glob.glob("ag_*.npz")):
    seed, err, meta, C = candidate(f)
    B = incumbent(runs, seed, err, "cfeb459b")
    S, SB = smooth(f), smooth(f"ck_{'e20_' if err else ''}s{seed}.npz")
    rows.append(dict(C=C, B=B, S=S, SB=SB))
    print(f"{f:14s} {'e20' if err else 'std'} s{seed} | {C['status']} | lap {C['lap']:.1f} (cfeb459b {B['lap']:.1f}, "
          f"{C['lap'] - B['lap']:+.1f}) | rescue {C['res']:.1f} ({B['res']:.1f}) | in-flight/td {C['fl']}/{C['td']} worst "
          f"{C['worst']:.2f} (base {B['fl']}/{B['td']} {B['worst']:.2f}) | land {C['land']:.2f} ({B['land']:.2f})")
    print(f"{'':14s} out {S['out_s']:.0f} s (ck {SB['out_s']:.0f}), back {S['back_s']:.0f} s ({SB['back_s']:.0f}) | cmd "
          f"steps/min out {S['out_steps']:.0f} ({SB['out_steps']:.0f}), back {S['back_steps']:.0f} ({SB['back_steps']:.0f})"
          f" | lowest over the hole {S['hole_z']:.1f} m ({SB['hole_z']:.1f}), off course there {S['off']:.1f} s ({SB['off']:.1f})")
if rows:
    fails = []
    if not all(r["C"]["ok"] for r in rows):
        fails.append("not all rescued, landed and on course")
    if any(r["C"]["worst"] >= 1.2 for r in rows):
        fails.append("hit >= 1.2")
    if any(r["C"]["land"] > 3.0 for r in rows):
        fails.append("landing > 3.0 m")
    fl = sum(r["C"]["fl"] for r in rows)
    if fl > 3:
        fails.append(f"in-flight {fl} > 3")
    if any(r["S"]["off"] > 0 for r in rows):          # amended 20:25 before any result: was lowest height >= 2.5 m
        fails.append("off course over the hole")
    cut = 1 - np.mean([r["S"]["out_steps"] for r in rows]) / np.mean([r["SB"]["out_steps"] for r in rows])
    if cut < 0.15:
        fails.append(f"outbound command steps cut {cut:.0%} < 15%")
    lap_d = np.mean([r["C"]["lap"] - r["B"]["lap"] for r in rows])
    if not lap_d <= 10:
        fails.append(f"mean lap {lap_d:+.1f} s > +10")
    print(f"n {len(rows)}: mean lap diff {lap_d:+.1f} s, in-flight {fl} (base {sum(r['B']['fl'] for r in rows)}), "
          f"outbound command steps cut {cut:.0%}; " + ("PASS so far" if not fails else "FAIL: " + "; ".join(fails))
          + (" (rule needs 4 runs)" if len(rows) < 4 else ""))

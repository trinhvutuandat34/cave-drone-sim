"""Screening of SHORTCUT=True on team1 b6228a38 (sp_*.npz) against 264ebef8's flight on the same seeds (rc_*.npz:
da0b9792 with ROOF_CONFIRM=True, the same code path). Rule fixed in NOTES 2026-12-11 11:00 before any result.
Also prints outbound smoothness (smooth()).

python scrsp.py <dir with rc_*.npz> [sp_*.npz ...]
"""
import glob
import os
import sys

import numpy as np

from compare import S1, candidate


def smooth(f):
    """Outbound per minute: zflip = climb command changing sign within 1 s (|cz| > 0.4 both ends), step = command
    change > 0.5 m/s in one tick, turn = horizontal command heading change > 30 deg in one tick (|c_xy| > 0.5),
    rev = command reversing (> 120 deg) within 1 s (|c| > 0.5); jerk = mean |true acceleration change| (m/s^3)."""
    D = np.load(f)
    c = {k: i for i, k in enumerate(D["cols"])}
    L = D["log"]
    ob = L[:, c["phase"]] == 1
    C = L[:, [c["cx"], c["cy"], c["cz"]]]
    V = L[:, [c["tvx"], c["tvy"], c["tvz"]]]
    mins = ob.sum() / 600
    i = np.arange(len(C) - 10)
    both = ob[i] & ob[i + 10]
    zflip = both & (np.sign(C[i, 2]) != np.sign(C[i + 10, 2])) & (abs(C[i, 2]) > 0.4) & (abs(C[i + 10, 2]) > 0.4)
    n = np.linalg.norm(C, axis=1)
    u = C / np.maximum(n[:, None], 1e-9)
    rev = both & ((u[i] * u[i + 10]).sum(1) < -0.5) & (n[i] > 0.5) & (n[i + 10] > 0.5)
    m = ob[1:] & ob[:-1]
    step = m & (np.linalg.norm(np.diff(C, axis=0), axis=1) > 0.5)
    h = np.arctan2(C[:, 1], C[:, 0])
    sp = np.hypot(C[:, 0], C[:, 1])
    dh = abs((np.diff(h) + np.pi) % (2 * np.pi) - np.pi)
    turn = m & (dh > np.radians(30)) & (sp[1:] > 0.5) & (sp[:-1] > 0.5)
    acc = np.diff(V[ob], axis=0) / 0.1
    jerk = np.linalg.norm(np.diff(acc, axis=0), axis=1).mean() / 0.1
    return dict(zflip=zflip.sum() / mins, step=step.sum() / mins, turn=turn.sum() / mins, rev=rev.sum() / mins, jerk=jerk)


if __name__ == "__main__":
    base = sys.argv[1]
    rows = []
    for f in sys.argv[2:] or sorted(glob.glob("sp_*.npz")):
        seed, err, meta, C = candidate(f)
        assert meta["settings"]["SHORTCUT"] is True and meta["cavesim_stock"], f
        bf = os.path.join(base, f"rc_{'e20_' if err else ''}s{seed}.npz")
        _, _, bmeta, B = candidate(bf)
        assert bmeta["settings"]["ROOF_CONFIRM"] is True
        cs, bs = smooth(f), smooth(bf)
        rows.append(dict(C=C, B=B, cs=cs, bs=bs))
        print(f"{os.path.basename(f):16s} {'e20' if err else 'std'} s{seed} | {C['status']} | lap {C['lap']:.1f} (base {B['lap']:.1f}, "
              f"{C['lap'] - B['lap']:+.1f}) | in-flight/td {C['fl']}/{C['td']} worst {C['worst']:.2f} ({B['fl']}/{B['td']} "
              f"{B['worst']:.2f}) | land {C['land']:.2f} | " + " ".join(f"{k} {cs[k]:.1f} ({bs[k]:.1f})" for k in cs))
    if rows:
        fails = []
        if not all(r["C"]["ok"] and r["C"]["land"] <= 3.0 for r in rows):
            fails.append("not all rescued, returned and landed within 3.0 m")
        worst = max(r["C"]["worst"] for r in rows)
        if not worst < S1:
            fails.append(f"worst hit {worst:.2f} >= {S1}")
        fl, fb = sum(r["C"]["fl"] for r in rows), sum(r["B"]["fl"] for r in rows)
        if fl > fb:
            fails.append(f"in-flight {fl} > base {fb}")
        lap_d = np.mean([r["C"]["lap"] - r["B"]["lap"] for r in rows])
        if not lap_d <= 0.0:
            fails.append(f"mean lap {lap_d:+.1f} s not <= 0")
        red = {k: 1 - np.mean([r["cs"][k] for r in rows]) / np.mean([r["bs"][k] for r in rows]) for k in ("zflip", "step")}
        for k, v in red.items():
            if not v >= 0.2:
                fails.append(f"{k} cut {100 * v:.0f}% < 20%")
        print(f"n {len(rows)}: mean lap diff {lap_d:+.1f} s, in-flight {fl} vs {fb}, worst {worst:.2f}, cuts "
              + ", ".join(f"{k} {100 * v:.0f}%" for k, v in red.items()) + "; "
              + ("PASS so far" if not fails else "FAIL: " + "; ".join(fails)) + (" (rule needs all 6 runs)" if len(rows) < 6 else ""))

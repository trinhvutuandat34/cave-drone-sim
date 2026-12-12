"""Screening of ROOF_CONFIRM=True (team1 da0b9792, rc_*.npz) against fa3ce59f on the same seeds: laps and contacts
from its validation runs, shaft time from the true trails. Rule fixed in NOTES 2026-12-11 01:42 before any run.

python scrrc.py <fa3ce59f runs dir> [rc_*.npz ...]
"""
import glob
import json
import sys

import numpy as np

from compare import S1, candidate, incumbent

FIRING = {(1, 0.0), (4, 0.0), (9, 0.0), (1, 20.0)}     # seeds whose shaft climb lost goals to false roofs


def shaft(t, P, t_res):
    """Seconds in the shaft box (x >= 138, -195 <= y <= -150) before the rescue, on 0.5 s samples."""
    k = np.searchsorted(t, np.arange(0.0, t[-1], 0.5) - 1e-6).clip(0, len(t) - 1)
    t, P = t[k], P[k]
    return 0.5 * ((P[:, 0] >= 138) & (P[:, 1] >= -195) & (P[:, 1] <= -150) & (t <= t_res)).sum()


base = sys.argv[1]
rows = []
for f in sys.argv[2:] or sorted(glob.glob("rc_*.npz")):
    seed, err, meta, C = candidate(f)
    assert meta["settings"]["ROOF_CONFIRM"] is True and meta["cavesim_stock"], f
    B = incumbent(base, seed, err, "fa3ce59f")
    D = np.load(f)
    c = {k: i for i, k in enumerate(D["cols"])}
    L = D["log"]
    cs = shaft(L[:, 0], L[:, [c["tx"], c["ty"], c["tz"]]], C["res"])
    jf = next(x for x in glob.glob(f"{base}/team1_rescue_easy_{'err20_' if err else ''}seed{seed}_*.json")
              if "progress" not in x
              and json.load(open(x, encoding="utf-8")).get("sources", {}).get("team1.py", "").startswith("fa3ce59f"))
    T = np.array(json.load(open(jf, encoding="utf-8"))["true"][0])
    bs = shaft(np.arange(len(T)) * 0.5, T, B["res"])
    rows.append(dict(key=(seed, float(err)), C=C, B=B, cs=cs, bs=bs))
    print(f"{f:16s} {'e20' if err else 'std'} s{seed} | {C['status']} | lap {C['lap']:.1f} (fa3ce59f {B['lap']:.1f}, "
          f"{C['lap'] - B['lap']:+.1f}) | shaft {cs:.1f} s ({bs:.1f}) | in-flight/td {C['fl']}/{C['td']} worst "
          f"{C['worst']:.2f} ({B['fl']}/{B['td']} {B['worst']:.2f}) | land {C['land']:.2f}")
if rows:
    fails = []
    if not all(r["C"]["ok"] and r["C"]["land"] <= 3.0 for r in rows):
        fails.append("not all rescued, returned and landed within 3.0 m")
    worst = max(r["C"]["worst"] for r in rows)
    if not worst < S1:
        fails.append(f"worst hit {worst:.2f} >= {S1}")
    fl, fb = sum(r["C"]["fl"] for r in rows), sum(r["B"]["fl"] for r in rows)
    if fl > fb:
        fails.append(f"in-flight {fl} > fa3ce59f {fb}")
    lap_d = np.mean([r["C"]["lap"] - r["B"]["lap"] for r in rows])
    if not lap_d <= -5.0:
        fails.append(f"mean lap {lap_d:+.1f} s not <= -5")
    fr = [r for r in rows if r["key"] in FIRING]
    cs, bs = (np.mean([r["cs"] for r in fr]), np.mean([r["bs"] for r in fr])) if fr else (np.nan, np.nan)
    if fr and not cs < bs:
        fails.append(f"shaft on firing seeds {cs:.1f} s not under {bs:.1f}")
    print(f"n {len(rows)}: mean lap diff {lap_d:+.1f} s, shaft on firing seeds {cs:.1f} vs {bs:.1f} s, in-flight {fl} vs "
          f"{fb}, worst {worst:.2f}; " + ("PASS so far" if not fails else "FAIL: " + "; ".join(fails))
          + (" (rule needs all 6 runs)" if len(rows) < 6 else ""))

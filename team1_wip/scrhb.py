"""Screening of HINT_BAND=True (team1 d1d5d204, hb_*.npz) against 944818d4 (laps, the rule) and cfeb459b (contacts,
information) on the same seeds. Rules fixed in NOTES 2026-12-10 12:22 before any run.

python scrhb.py <944818d4 runs dir> <cfeb459b runs dir> [hb_*.npz ...]

Band (harness side): the survivor's true position and the hint offset the sim draws for the seed give the hint's
height; "below" = time before the rescue more than 3 m under the band floor (hint z - 20) after first reaching it.
"""
import glob
import json
import sys

import numpy as np

from compare import S1, candidate, incumbent

SURVIVOR = np.array(json.load(open("../maps/rescue_easy/truth.json"))["artifacts"][0]["pos"], dtype=float)


def hint_z(seed, err):
    u = np.random.default_rng([seed, 7919]).normal(size=3)
    return SURVIVOR[2] + err * u[2] / np.linalg.norm(u)


def below(t, z, t_res, floor):
    pre = t < t_res
    reached = np.flatnonzero(pre & (z >= floor))
    if not len(reached):
        return 0.0
    m = pre & (np.arange(len(z)) > reached[0]) & (z < floor - 3.0)
    return float(m.sum() * np.median(np.diff(t)))


def base_trail(runs, seed, err, prefix):
    for f in glob.glob(f"{runs}/team1_rescue_easy_{'err20_' if err else ''}seed{seed}_*.json"):
        r = json.load(open(f, encoding="utf-8"))
        if r.get("sources", {}).get("team1.py", "").startswith(prefix):
            T = np.array(r["true"][0])
            s = r["score"]
            return np.arange(len(T)) * 0.5, T[:, 2], float(list(s["rescued_at_s"].values())[0])
    raise SystemExit(f"no {prefix} run for seed {seed} err {err}")


fast, safe = sys.argv[1], sys.argv[2]
rows = []
for f in sys.argv[3:] or sorted(glob.glob("hb_*.npz")):
    seed, err, meta, C = candidate(f)
    assert meta["settings"]["HINT_BAND"] is True and meta["cavesim_stock"] and err == 20.0, f
    B, K = incumbent(fast, seed, err, "944818d4"), incumbent(safe, seed, err, "cfeb459b")
    D = np.load(f)
    c = {k: i for i, k in enumerate(D["cols"])}
    floor = hint_z(seed, err) - err
    bl = below(D["log"][:, 0], D["log"][:, c["tz"]], C["res"] if np.isfinite(C["res"]) else np.inf, floor)
    bb = below(*base_trail(fast, seed, err, "944818d4"), floor)
    rows.append(dict(seed=seed, C=C, B=B, below=bl))
    print(f"{f:14s} e20 s{seed} | {C['status']} | lap {C['lap']:.1f} (944818d4 {B['lap']:.1f}, {C['lap'] - B['lap']:+.1f}) "
          f"| rescue {C['res']:.1f} ({B['res']:.1f}) | in-flight/td {C['fl']}/{C['td']} worst {C['worst']:.2f} (944818d4 "
          f"{B['fl']}/{B['td']} {B['worst']:.2f}, cfeb459b {K['fl']}/{K['td']} {K['worst']:.2f}) | land {C['land']:.2f} | "
          f"band floor {floor:.1f}: >3 m below after reaching {bl:.1f} s (944818d4 {bb:.1f})")
if rows:
    fails = []
    if not all(r["C"]["ok"] and r["C"]["land"] <= 3.0 for r in rows):
        fails.append("not all rescued, returned and landed within 3.0 m")
    fails += [f"e20 s{r['seed']} worst {r['C']['worst']:.2f}" for r in rows if r["C"]["worst"] >= S1]
    fl = sum(r["C"]["fl"] for r in rows)
    if fl > 4:
        fails.append(f"in-flight {fl} > 4")
    fails += [f"e20 s8 {r['below']:.1f} s below the band" for r in rows if r["seed"] == 8 and not r["below"] < 10.0]
    lap_d = np.mean([r["C"]["lap"] - r["B"]["lap"] for r in rows])
    if not lap_d <= 0.0:
        fails.append(f"mean lap {lap_d:+.1f} s > 0")
    print(f"n {len(rows)}: mean lap diff {lap_d:+.1f} s vs 944818d4, in-flight {fl} (944818d4 "
          f"{sum(r['B']['fl'] for r in rows)}); " + ("PASS so far" if not fails else "FAIL: " + "; ".join(fails))
          + (" (rule needs all 6 runs)" if len(rows) < 6 else ""))

"""Screening of FLOWN_UP=True (team1 1493ffb1, fu_*.npz) against cfeb459b on the same seeds.
Rules fixed in NOTES 2026-12-09 22:05 before any run.

python scrfu.py <cfeb459b runs dir> [fu_*.npz ...]

Base: cfeb459b's evaluator runs (score, 0.5 s true trails). Shaft box x 140-160, y -195..-160, before the rescue;
a dip = the true height falls >= 3 m under its running peak in the box (dips_runs.py rule). The sim's own ray test
(cavesim.flyable.Course) also checks every candidate tick in the box for out-of-course time.
"""
import glob
import json
import sys

import numpy as np

from compare import candidate, incumbent

sys.path.insert(0, "..")
from cavesim.flyable import Course          # noqa: E402

COURSE = Course("../maps/rescue_easy")
DIP_SEEDS = {(3, 0), (8, 0), (9, 0), (6, 20), (9, 20)}


def shaft_box(t, T, t_res):
    """(seconds in the box before the rescue, [(t peak, z peak, z low, s to regain)])."""
    m = (T[:, 0] > 140) & (T[:, 0] < 160) & (T[:, 1] > -195) & (T[:, 1] < -160) & (t < t_res)
    idx = np.flatnonzero(m)
    z, ts = T[idx, 2], t[idx]
    eps, k, pk = [], 0, 0
    while k < len(idx):
        if z[k] > z[pk]:
            pk = k
        if z[pk] - z[k] >= 3.0:
            j = k
            while j < len(idx) and z[j] < z[pk]:
                j += 1
            eps.append((ts[pk], z[pk], z[pk:j].min(), ts[min(j, len(idx) - 1)] - ts[pk]))
            k, pk = j, min(j, len(idx) - 1)
            continue
        k += 1
    dt = np.median(np.diff(t))
    return m.sum() * dt, eps, idx


def base_trail(runs, seed, err):
    for f in glob.glob(f"{runs}/team1_rescue_easy_{'err20_' if err else ''}seed{seed}_*.json"):
        r = json.load(open(f, encoding="utf-8"))
        if r.get("sources", {}).get("team1.py", "").startswith("cfeb459b"):
            T = np.array(r["true"][0])
            s = r["score"]
            t_res = float(list(s["rescued_at_s"].values())[0]) if s["rescued_at_s"] else np.inf
            return np.arange(len(T)) * 0.5, T, t_res
    raise SystemExit(f"no cfeb459b run for seed {seed} err {err}")


runs = sys.argv[1]
rows = []
for f in sys.argv[2:] or sorted(glob.glob("fu_*.npz")):
    seed, err, meta, C = candidate(f)
    B = incumbent(runs, seed, err, "cfeb459b")
    D = np.load(f)
    c = {k: i for i, k in enumerate(D["cols"])}
    t, T = D["log"][:, 0], D["log"][:, [c["tx"], c["ty"], c["tz"]]]
    box, eps, idx = shaft_box(t, T, C["res"] if np.isfinite(C["res"]) else np.inf)
    off = 0.1 * (~COURSE.on_course(T[idx])).sum() if len(idx) else 0.0
    bbox, beps, _ = shaft_box(*base_trail(runs, seed, err))
    rows.append(dict(C=C, B=B, box=box, eps=eps, bbox=bbox, beps=beps, off=off, dip=(seed, err) in DIP_SEEDS))
    print(f"{f:14s} {'e20' if err else 'std'} s{seed} | {C['status']} | lap {C['lap']:.1f} (cfeb459b {B['lap']:.1f}, "
          f"{C['lap'] - B['lap']:+.1f}) | rescue {C['res']:.1f} ({B['res']:.1f}) | in-flight/td {C['fl']}/{C['td']} worst "
          f"{C['worst']:.2f} (base {B['fl']}/{B['td']} {B['worst']:.2f}) | land {C['land']:.2f} ({B['land']:.2f})")
    print(f"{'':14s} shaft box {box:.1f} s (base {bbox:.1f}), off course there {off:.1f} s | dips "
          + ("; ".join(f"t {a:.0f} z {b:.1f}->{z:.1f} {e:.0f}s" for a, b, z, e in eps) or "none")
          + " | base " + ("; ".join(f"t {a:.0f} z {b:.1f}->{z:.1f} {e:.0f}s" for a, b, z, e in beps) or "none"))
if rows:
    fails = []
    if not all(r["C"]["ok"] for r in rows) or any(r["off"] > 0 for r in rows):
        fails.append("not all rescued, landed and on course")
    if any(r["C"]["worst"] >= 1.2 for r in rows):
        fails.append("hit >= 1.2")
    if any(r["C"]["land"] > 3.0 for r in rows):
        fails.append("landing > 3.0 m")
    fl = sum(r["C"]["fl"] for r in rows)
    if fl > 1:
        fails.append(f"in-flight {fl} > 1")
    D_ = [r for r in rows if r["dip"]]
    n_dip = sum(1 for r in D_ if r["eps"])
    if n_dip > 1:
        fails.append(f"{n_dip} dip seeds still dip")
    box_m, bbox_m = np.mean([r["box"] for r in D_]) if D_ else np.nan, np.mean([r["bbox"] for r in D_]) if D_ else np.nan
    if not box_m <= 52.4:
        fails.append(f"shaft box {box_m:.1f} s > 52.4")
    lap_d = np.mean([r["C"]["lap"] - r["B"]["lap"] for r in rows])
    if not lap_d <= 0:
        fails.append(f"mean lap {lap_d:+.1f} s > 0")
    print(f"n {len(rows)}: mean lap diff {lap_d:+.1f} s, in-flight {fl} (base {sum(r['B']['fl'] for r in rows)}), dip seeds "
          f"still dipping {n_dip}/{len(D_)}, shaft box {box_m:.1f} s (base {bbox_m:.1f}); "
          + ("PASS so far" if not fails else "FAIL: " + "; ".join(fails)) + (" (rule needs all 6 runs)" if len(rows) < 6 else ""))

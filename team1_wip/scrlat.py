"""Screening of LAT_R=5.0 on team1 7bc8b475 (lat_*.npz, flown with telem_lat.py: truth audit in <name>.log) against
264ebef8's flight on the same seeds (rc_*.npz). Rule fixed in NOTES 2026-12-11 11:55 before any result,
audit criterion amended 12:50 (failing cells split into flyable air and rock) and corrected 16:50: a path point in an
added cell that fails the ray test is a violation only if it is free air (>= 0.3 m from the mesh) connected to the
drone's air and off course by the referee's own test (PATHX lines of telem_latd.py, or of a diag_* replay).

python scrlat.py <dir with rc_*.npz> [lat_*.npz ...]
"""
import glob
import json
import os
import sys

import numpy as np

from compare import S1, candidate


def dip(f):
    """Largest drop (m) under the running max after first reaching z >= 12 in the shaft box, outbound, true z."""
    D = np.load(f)
    c = {k: i for i, k in enumerate(D["cols"])}
    L = D["log"]
    x, y, z = L[:, c["tx"]], L[:, c["ty"]], L[:, c["tz"]]
    sh = (L[:, c["phase"]] == 1) & (x >= 138) & (y >= -200) & (y <= -150)
    z = z[sh]
    if not len(z):
        return 0.0
    m = np.maximum.accumulate(z)
    k = np.argmax(m >= 12) if (m >= 12).any() else len(z)
    return float((m - z)[k:].max()) if k < len(z) else 0.0


FLY = None


def is_air(pts):
    """Points (truth frame) inside the map's flyable voxels (cavesim/flyable.py)."""
    global FLY
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    from cavesim.flyable import keys_of
    if FLY is None:
        FLY = np.sort(np.load(os.path.join(os.path.dirname(__file__), "..", "maps", "rescue_easy", "flyable_30cm.npz"))["keys"])
    k = keys_of(np.floor(np.asarray(pts, float).reshape(-1, 3) / 0.5).astype(np.int64))
    i = np.clip(np.searchsorted(FLY, k), 0, len(FLY) - 1)
    return FLY[i] == k


def audit(f):
    """The LAT audit summary line telem_lat.py printed at the end of the run (<name>.log beside the npz). Runs from
    before the air/rock split get cells_x_air from their printed failing examples (amendment NOTES 12:50)."""
    for line in open(f[:-4] + ".log", encoding="utf-8"):
        if line.startswith("LAT audit "):
            k = line.index("} out-of-course") + 1
            a = json.loads(line[len("LAT audit "):k])
            if "cells_x_air" not in a:
                ex = json.loads(line[line.index("e.g.", k) + 4:].strip() or "[]")
                a["cells_x_air"] = int(is_air(ex).sum()) if ex else 0
                a["split"] = f"examples only ({len(ex)})"
            return a
    return None


COURSE = None


def pathx(f, seed, err):
    """Failing path points printed as PATHX lines, from <name>.log or else from a diag_[e20_]s<seed>.log replay
    beside it: [(t, drone truth pos, point truth pos)]; None when neither log has them."""
    d = os.path.dirname(f)
    for log in (f[:-4] + ".log", os.path.join(d, f"diag_{'e20_' if err else ''}s{seed}.log")):
        if not os.path.exists(log):
            continue
        out, t, pos = [], None, None
        for line in open(log, encoding="utf-8"):
            if line.startswith("PATHX t "):
                w = line.split()
                t, pos = float(w[2]), np.array(json.loads(line[line.index("truth_pos") + 9:line.index("shift")]))
            elif line.startswith("PATHX  pt "):
                out.append((t, pos, np.array(json.loads(line[line.index("truth") + 5:line.index("est")]))))
        if out:
            return out
    return None


def violation(seed_pos, q, H=6.0, step=0.25):
    """(free, connected, on_course) of truth point q: >= R_FLY from the mesh, in the free-air component of the seed
    (flood fill in a +-H box), and on course by cavesim's Course.on_course (the referee's test, staging box exempt)."""
    global COURSE
    from scipy import ndimage
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    from cavesim.flyable import Course, R_FLY
    if COURSE is None:
        COURSE = Course(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "maps", "rescue_easy"))
    ax = np.arange(-H, H + 1e-6, step)
    g = np.stack(np.meshgrid(ax, ax, ax, indexing="ij"), -1) + seed_pos
    free = (COURSE.distance(g.reshape(-1, 3)) >= R_FLY).reshape(g.shape[:3])
    lab, _ = ndimage.label(free)
    idx = np.argwhere(free)
    s = tuple(idx[np.argmin(np.abs(idx - len(ax) // 2).sum(1))])
    k = tuple(np.clip(np.round((q - seed_pos) / step).astype(int) + len(ax) // 2, 0, len(ax) - 1))
    return (bool(COURSE.distance(q[None])[0] >= R_FLY), bool(lab[k] and lab[k] == lab[s]), bool(COURSE.on_course(q[None])[0]))


if __name__ == "__main__":
    base = sys.argv[1]
    rows = []
    for f in sys.argv[2:] or sorted(glob.glob("lat_*.npz")):
        seed, err, meta, C = candidate(f)
        assert meta["settings"]["LAT_R"] == 5.0 and meta["settings"]["LAT_LIFT"] == 2.5 and meta["cavesim_stock"], f
        assert meta["sha256_lf"]["agents/team1.py"].startswith("7bc8b475"), f
        bf = os.path.join(base, f"rc_{'e20_' if err else ''}s{seed}.npz")
        _, _, bmeta, B = candidate(bf)
        assert bmeta["settings"]["ROOF_CONFIRM"] is True
        a = audit(f)
        if a is not None and a["used_x"]:
            px = pathx(f, seed, err)
            a["located"] = 0 if px is None else len(px)
            a["violations"] = 0
            for t, pos, q in px or []:
                fr, cn, on = violation(pos, q)
                a["violations"] += fr and cn and not on
                print(f"  failing path point t {t:.1f} {np.round(q, 2).tolist()}: free {fr}, connected to the drone {cn}, on course {on}")
        rows.append(dict(C=C, B=B, a=a, d=dip(f), bd=dip(bf)))
        print(f"{os.path.basename(f):16s} {'e20' if err else 'std'} s{seed} | {C['status']} | lap {C['lap']:.1f} (base {B['lap']:.1f}, "
              f"{C['lap'] - B['lap']:+.1f}) | in-flight/td {C['fl']}/{C['td']} worst {C['worst']:.2f} ({B['fl']}/{B['td']} "
              f"{B['worst']:.2f}) | land {C['land']:.2f} | dip {rows[-1]['d']:.1f} m (base {rows[-1]['bd']:.1f}) | audit {a}")
    if rows:
        fails = []
        if not all(r["C"]["ok"] and r["C"]["land"] <= 3.0 for r in rows):
            fails.append("not all rescued, returned and landed within 3.0 m")
        if any(r["C"]["status"].lower() == "out" for r in rows):
            fails.append("out of course")
        worst = max(r["C"]["worst"] for r in rows)
        if not worst < S1:
            fails.append(f"worst hit {worst:.2f} >= {S1}")
        fl = sum(r["C"]["fl"] for r in rows)
        if fl > 2:
            fails.append(f"in-flight {fl} > 2")
        if any(r["a"] is None for r in rows):
            fails.append("audit missing")
        else:
            ux = sum(r["a"]["used_x"] for r in rows)
            cx, cn = sum(r["a"]["cells_x"] for r in rows), sum(r["a"]["cells"] for r in rows)
            ca = sum(r["a"]["cells_x_air"] for r in rows)
            if any(r["a"]["used_x"] and r["a"]["located"] < r["a"]["used_x"] for r in rows):
                fails.append("failing path points not all located (replay with telem_latd.py)")
            vi = sum(r["a"].get("violations", 0) for r in rows)
            if vi:
                fails.append(f"{vi} path points in added cells are off-course air")
            print(f"audit: {ux} path points in added cells fail the ray test, {vi} of them off-course air "
                  f"(rule as first written, used_x = 0: {'fails' if ux else 'passes'})")
            print(f"audit: added cells failing {cx} of {cn} audited ({100 * cx / max(cn, 1):.1f}%, flyable air {ca}); "
                  f"path points in rock {sum(r['a'].get('used_rock', 0) for r in rows)}")
        nd, nbd = sum(r["d"] >= 3 for r in rows), sum(r["bd"] >= 3 for r in rows)
        if nd > 1:
            fails.append(f"dips on {nd} laps > 1")
        lap_d = np.mean([r["C"]["lap"] - r["B"]["lap"] for r in rows])
        if not lap_d <= -5.0:
            fails.append(f"mean lap {lap_d:+.1f} s not <= -5")
        print(f"n {len(rows)}: mean lap diff {lap_d:+.1f} s, in-flight {fl}, worst {worst:.2f}, dips {nd} (base {nbd}); "
              + ("PASS so far" if not fails else "FAIL: " + "; ".join(fails)) + (" (rule needs all 6 runs)" if len(rows) < 6 else ""))

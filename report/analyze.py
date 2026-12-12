"""Analysis of the three professor topics from the validation trails (report/data/runs_full.json).

Cave geometry (flyable map) is read only here, for analysis; the agent never sees it.
Run: D:/report_venv/Scripts/python.exe report/analyze.py
"""
import json, os
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
OFF, RES = 1 << 20, 0.5
D = json.load(open("report/data/runs_full.json"))

# --- flyable map: column lookup (ix, iy) -> sorted iz
f = np.load("maps/rescue_easy/flyable_30cm.npz")
k = f["keys"]
idx = np.stack([(k >> 42) - OFF, ((k >> 21) & 0x1FFFFF) - OFF, (k & 0x1FFFFF) - OFF], -1)
cols = {}
for ix, iy, iz in idx:
    cols.setdefault((int(ix), int(iy)), []).append(int(iz))
cols = {c: np.array(sorted(v)) for c, v in cols.items()}


def floor_ceil(p):
    """Bottom and top of the flyable run that contains point p (m), or (nan, nan)."""
    c = (int(np.floor(p[0] / RES)), int(np.floor(p[1] / RES)))
    zs = cols.get(c)
    if zs is None:
        return np.nan, np.nan
    iz = int(np.floor(p[2] / RES))
    j = np.searchsorted(zs, iz)
    if j >= len(zs) or zs[j] != iz:
        j2 = np.argmin(np.abs(zs - iz))
        if abs(zs[j2] - iz) > 2:
            return np.nan, np.nan
        j = j2
    lo = hi = j
    while lo > 0 and zs[lo - 1] == zs[lo] - 1:
        lo -= 1
    while hi < len(zs) - 1 and zs[hi + 1] == zs[hi] + 1:
        hi += 1
    return zs[lo] * RES, (zs[hi] + 1) * RES


def per_run(r):
    tr = np.array(r["trail"])
    n = len(tr)
    t = np.arange(n) * r["dt"]
    fc = np.array([floor_ceil(p) for p in tr])
    fl, ce = fc[:, 0], fc[:, 1]
    v = np.r_[0, np.linalg.norm(np.diff(tr, axis=0), axis=1) / r["dt"]]
    vh = np.r_[0, np.linalg.norm(np.diff(tr[:, :2], axis=0), axis=1) / r["dt"]]
    vz = np.r_[0, np.diff(tr[:, 2]) / r["dt"]]
    tres = r["rescued"] or t[-1]
    phase = np.where(t < tres, 0, 1)            # 0 outbound, 1 return
    return dict(t=t, tr=tr, floor=fl, ceil=ce, v=v, vh=vh, vz=vz, phase=phase, tres=tres)


def smooth(a, w=5):
    k = np.ones(w) / w
    return np.convolve(np.nan_to_num(a, nan=np.nanmean(a)), k, mode="same")


if __name__ == "__main__":
    out = {}
    for name, runs in D.items():
        rows = []
        for r in runs:
            if not r["success"]:
                continue
            P = per_run(r)
            ok = ~np.isnan(P["floor"])
            h = P["tr"][:, 2] - P["floor"]
            hc = P["ceil"] - P["tr"][:, 2]
            row = dict(run=r["run"], kind=r["kind"], seed=r["seed"], cover=float(ok.mean()))
            for ph, nm in ((0, "out"), (1, "ret")):
                m = ok & (P["phase"] == ph) & (P["t"] > 12)
                row[nm + "_h_med"] = float(np.median(h[m]))
                row[nm + "_hc_med"] = float(np.median(hc[m]))
                row[nm + "_v_mean"] = float(P["v"][P["phase"] == ph].mean())
                row[nm + "_vz_abs"] = float(np.abs(P["vz"][P["phase"] == ph]).mean())
                row[nm + "_dist"] = float(np.linalg.norm(np.diff(P["tr"][P["phase"] == ph], axis=0), axis=1).sum())
            # slope descent: 5 s windows where the floor under the drone falls >= 1.5 m
            fl = smooth(P["floor"], 3)
            z = P["tr"][:, 2]
            w = 10   # 5 s
            ratios = []
            for ph in (0, 1):
                rr = []
                for i in range(0, len(z) - w, w // 2):
                    if P["phase"][i] != ph or P["phase"][i + w] != ph:
                        continue
                    dfl = fl[i] - fl[i + w]
                    hdist = np.linalg.norm(P["tr"][i + w, :2] - P["tr"][i, :2])
                    if dfl >= 1.5 and hdist > 3:
                        rr.append((z[i] - z[i + w]) / dfl)
                ratios.append(rr)
            row["desc_follow_out"] = [float(np.median(ratios[0])), len(ratios[0])] if ratios[0] else None
            row["desc_follow_ret"] = [float(np.median(ratios[1])), len(ratios[1])] if ratios[1] else None
            rows.append(row)
        out[name] = rows
        def agg(key, kind=None):
            vals = [x[key] for x in rows if (kind is None or x["kind"] == kind) and x[key] is not None]
            return float(np.median(vals)) if vals else None
        print(name, "n", len(rows), "flyable coverage min %.2f" % min(x["cover"] for x in rows))
        for key in ("out_h_med", "ret_h_med", "out_hc_med", "ret_hc_med", "out_v_mean", "ret_v_mean", "out_vz_abs", "ret_vz_abs", "out_dist", "ret_dist"):
            print("  %-11s %.2f" % (key, agg(key)))
        for key in ("desc_follow_out", "desc_follow_ret"):
            v = [x[key][0] for x in rows if x[key]]
            nn = [x[key][1] for x in rows if x[key]]
            print("  %-16s median ratio %.2f over %d runs (%d windows)" % (key, np.median(v), len(v), sum(nn)))
    json.dump(out, open("report/data/analysis_alt.json", "w"))

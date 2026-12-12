"""Speed vs mapping error: raw odometry drift and corrected-frame error from the 10 s progress rows.
Run: D:/report_venv/Scripts/python.exe report/analyze_drift.py
"""
import json, os
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
D = json.load(open("report/data/runs_full.json"))


def windows(r):
    """One row per 10 s window: mean speed from the 0.5 s trail, error growth from the progress rows."""
    tr = np.array(r["trail"])
    sp = np.r_[0, np.linalg.norm(np.diff(tr, axis=0), axis=1) / r["dt"]]
    P = [p for p in r["prog"] if p["drift"] is not None]
    out = []
    for a, b in zip(P[:-1], P[1:]):
        i0, i1 = int(a["t"] / r["dt"]), int(b["t"] / r["dt"])
        if i1 >= len(tr):
            break
        seg = tr[i0:i1 + 1]
        dist = float(np.linalg.norm(np.diff(seg, axis=0), axis=1).sum())
        turn = 0.0
        d = np.diff(seg[:, :2], axis=0)
        ang = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
        sp_ok = np.linalg.norm(d, axis=1) > 0.2
        if sp_ok.sum() > 3:
            turn = float(np.abs(np.diff(ang[sp_ok])).sum())
        out.append(dict(t=b["t"], speed=dist / 10.0, dist=dist, turn=turn,
                        dd=b["drift"] - a["drift"], drift=b["drift"], dc=b["dc"], mode=b["mode"]))
    return out


if __name__ == "__main__":
    res = {}
    for name, runs in D.items():
        W, per = [], []
        for r in runs:
            if not r["success"]:
                continue
            P = [p for p in r["prog"] if p["drift"] is not None]
            if not P:      # progress file not archived (6 of the 24 cfeb459b runs)
                continue
            w = windows(r)
            W += w
            tres = r["rescued"]
            at = min(P, key=lambda p: abs(p["t"] - tres))
            end = P[-1]
            per.append(dict(run=r["run"], kind=r["kind"], seed=r["seed"], mean_speed=r["mean_speed"],
                            raw_rescue=at["drift"], dc_rescue=at["dc"], raw_end=end["drift"], dc_end=end["dc"],
                            dist=r["distance"], max_dc=max(p["dc"] for p in P if p["dc"] is not None)))
        res[name] = dict(windows=W, runs=per)
        sp = np.array([w["speed"] for w in W]); dd = np.array([w["dd"] for w in W]); dist = np.array([w["dist"] for w in W])
        turn = np.array([w["turn"] for w in W]); dc = np.array([w["dc"] for w in W])
        print("==", name, "windows", len(W), "runs", len(per))
        print(" raw drift end median %.2f m (max %.2f); corrected end median %.2f (max %.2f); at rescue raw %.2f corrected %.2f" % (
            np.median([p["raw_end"] for p in per]), max(p["raw_end"] for p in per),
            np.median([p["dc_end"] for p in per]), max(p["dc_end"] for p in per),
            np.median([p["raw_rescue"] for p in per]), np.median([p["dc_rescue"] for p in per])))
        m = dist > 5
        print(" corr(speed, raw drift growth per m): %.2f ; corr(turn per m, growth per m): %.2f ; corr(speed, corrected err): %.2f" % (
            np.corrcoef(sp[m], dd[m] / dist[m])[0, 1], np.corrcoef(turn[m] / dist[m], dd[m] / dist[m])[0, 1],
            np.corrcoef(sp[m], dc[m])[0, 1]))
        bins = [0, 1.5, 2.0, 2.5, 2.9, 3.1]
        for lo, hi in zip(bins[:-1], bins[1:]):
            s = m & (sp >= lo) & (sp < hi)
            if s.sum() > 5:
                print("  speed %.1f-%.1f  n %4d  raw growth %.1f mm/m  turn %.3f rad/m  corrected err median %.2f m" % (
                    lo, hi, s.sum(), 1000 * np.median(dd[s] / dist[s]), np.median(turn[s] / dist[s]), np.median(dc[s])))
        ms = np.array([p["mean_speed"] for p in per]); rr = np.array([p["raw_end"] for p in per]); cc = np.array([p["dc_end"] for p in per])
        print(" per-run corr(mean speed, raw end) %.2f ; corr(mean speed, corrected end) %.2f" % (np.corrcoef(ms, rr)[0, 1], np.corrcoef(ms, cc)[0, 1]))
    json.dump(res, open("report/data/analysis_drift.json", "w"))

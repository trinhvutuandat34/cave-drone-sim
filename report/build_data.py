"""Collect the validation runs of the submitted agent and the three reference agents into report/data/*.json.

Run: D:/report_venv/Scripts/python.exe report/build_data.py
Reads team1_wip/history/evaluator_runs.csv and the result/progress files it names.
Only analysis: the agent never sees any of this.
"""
import csv, glob, json, os, re
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
ROWS = list(csv.DictReader(open("team1_wip/history/evaluator_runs.csv", encoding="utf-8")))
DIRS = ["runs", "runs/diagnostics/branch_sim", "team1_wip/history/runs"]

# docs/team1.md links the 20 stock-simulator runs of 7d87055 (Verification status tables)


def locate(stem):
    for d in DIRS:
        p = os.path.join(d, stem + ".json")
        if os.path.exists(p):
            return p
    return None


def sets():
    out = {}
    listed = set(re.findall(r"\.\./runs/(team1_rescue_easy[^)]*?)\.json\)", open("docs/team1.md", encoding="utf-8").read()))
    out["7d87055"] = [dict(run=st, kind="e20" if "err20" in st else "std", seed=re.search(r"seed(\d+)", st).group(1))
                      for st in sorted(listed) if "_20261203_" in st]
    out["cfeb459b"] = [r for r in ROWS if r["team1_hash"] == "cfeb459b"]
    out["944818d4"] = [r for r in ROWS if r["team1_hash"] == "944818d4"]
    out["273e7238"] = [r for r in ROWS if r["team1_hash"] == "273e7238"]
    return out


def load(r):
    p = locate(r["run"])
    if not p:
        return None
    d = json.load(open(p))
    s = d["score"]
    tr = np.array(d["true"][0], float)
    od = np.array(d["odom"][0], float)
    prog = [json.loads(l) for l in open(p.replace(".json", "_progress.jsonl"))] if os.path.exists(
        p.replace(".json", "_progress.jsonl")) else []
    return d, s, tr, od, prog


def summarize(name, rows):
    runs, miss = [], []
    seen = set()
    for r in rows:
        key = (r["kind"], r["seed"])
        L = load(r)
        if L is None:
            miss.append(r["run"]); continue
        d, s, tr, od, prog = L
        if not s.get("success"):
            pass
        t_res = (s.get("rescued_at_s") or {}).get("0")
        lap = s.get("lap_time_s")
        land = float(np.hypot(*(tr[-1][:2] - tr[0][:2])))
        step = 0.5
        v = np.linalg.norm(np.diff(tr, axis=0), axis=1) / step
        runs.append(dict(
            set=name, run=r["run"], kind=r["kind"], seed=int(r["seed"]), success=bool(s.get("success")),
            lap=lap, rescued=t_res, collisions=(s.get("collisions") or [0])[0], worst_hit=(s.get("worst_hit_ms") or [0])[0],
            landing=land, battery=prog[-1]["battery"] if prog else None,
            distance=(s.get("distance_m") or [None])[0], raw_drift_end=(s.get("final_drift_m") or [None])[0],
            mean_speed=float(np.mean(v)), max_speed=float(np.max(v)), dt=step,
            trail=np.round(tr, 2).tolist(),
            prog=[dict(t=p["t"], drift=p.get("drift"), dc=p.get("drift_corrected"), vel=p.get("velocity"),
                       rd=p.get("range_down"), mode=(p.get("debug") or {}).get("mode"), z=(p.get("true") or [0, 0, 0])[2],
                       pos=p.get("true"), bat=p.get("battery")) for p in prog],
        ))
    return runs, miss


if __name__ == "__main__":
    out = {}
    for name, rows in sets().items():
        runs, miss = summarize(name, rows)
        out[name] = runs
        ok = [x for x in runs if x["success"]]
        print(name, "rows", len(rows), "loaded", len(runs), "missing", len(miss), "success", len(ok))
        for kind in ("std", "e20"):
            laps = [x["lap"] for x in ok if x["kind"] == kind]
            if laps:
                print("  ", kind, len(laps), "median %.1f mean %.1f min %.1f max %.1f" % (
                    np.median(laps), np.mean(laps), min(laps), max(laps)))
    json.dump(out, open("report/data/runs_full.json", "w"))
    print("wrote report/data/runs_full.json", os.path.getsize("report/data/runs_full.json") // 1024, "KB")

"""Screening of a frontier-scoring switch against cfeb459b's evaluator runs on the same seeds (rules: NOTES 2026-12-09 13:00).

python scrck.py <cfeb459b runs dir> <npz ...>

Per run: lap and contacts against the base run, outbound time, shaft transit (first entry low to z 19), the largest
goal drop below the drone mid-shaft-climb, early-chamber time (x 8-60), the highest point there.
"""
import ast
import glob
import json
import sys

import numpy as np

base = {}
for f in glob.glob(f"{sys.argv[1]}/team1_rescue_easy*.json"):
    r = json.load(open(f, encoding="utf-8"))
    if r.get("sources", {}).get("team1.py", "").startswith("cfeb459b") and r.get("finished"):
        s = r["score"]
        base[("e20" if r["target_error_m"] else "std", r["seed"])] = (s["lap_time_s"], s["rescued_at_s"]["0"], s["collisions"][0], s["worst_hit_ms"][0])


def shaft(t, x, y, z, gz, out):
    box = out & (x > 142) & (x < 158) & (y > -190) & (y < -165)
    if not box.any():
        return np.nan, np.nan
    i0 = int(np.argmax(box & (z < 8)))
    top = np.flatnonzero((np.arange(len(t)) > i0) & (z > 19))
    i1 = top[0] if len(top) else len(t) - 1
    zmax = np.maximum.accumulate(z[i0:i1])
    return t[i1] - t[i0], float(np.max(zmax - gz[i0:i1], initial=0.0))


diffs, contacts, infl_sum, ok = [], [0, 0], 0, True
print("run | lap (base) diff | contacts (base) worst | out s (base) | shaft s, worst goal drop | chamber s, zmax")
for fn in sys.argv[2:]:
    D = np.load(fn, allow_pickle=True)
    c = {k: i for i, k in enumerate(D["cols"])}
    L = D["log"]
    g = lambda k: L[:, c[k]]
    s = ast.literal_eval(str(D["score"]))
    kind = "e20" if "e20" in fn else "std"
    seed = int(fn.split("_s")[-1].split(".")[0])
    lap, resc = s.get("lap_time_s"), (s.get("rescued_at_s") or {}).get(0)
    col, worst = s["collisions"][0], s["worst_hit_ms"][0]
    b = base.get((kind, seed))
    t, x, y, z = g("t"), g("tx"), g("ty"), g("tz")
    out = g("phase") <= 2                             # approach, outbound, search
    hit = g("hit")
    edge = (hit >= 0.3) & (np.r_[0.0, hit[:-1]] < 0.3)
    infl = int((edge & (g("phase") < 4)).sum())      # before hold/descend
    sh, drop = shaft(t, x, y, z, g("gz"), out)
    ch = out & (x > 8) & (x < 60) & (y > -12) & (y < 4)
    idx = np.flatnonzero(ch)
    cht, chz = (t[idx[-1]] - t[idx[0]], z[idx].max()) if len(idx) else (np.nan, np.nan)
    d = lap - b[0] if lap and b else np.nan
    print(f"{kind} s{seed:<2d} | {lap or float('nan'):5.1f} ({b[0] if b else float('nan'):5.1f}) {d:+6.1f} | {col} ({b[2] if b else '-'}) in-flight {infl}, worst {worst:.2f}"
          f" | {resc or float('nan'):5.1f} ({b[1] if b else float('nan'):5.1f}) | {sh:5.1f}, {drop:4.1f} | {cht:5.1f}, {chz:4.1f}")
    if not lap or worst >= 1.2 or s.get("crashed"):
        ok = False
    if b:
        diffs.append(d)
        contacts[0] += col
        contacts[1] += b[2]
    infl_sum += infl
print(f"paired n {len(diffs)}: mean {np.mean(diffs):+.1f} s; contacts {contacts[0]} vs base {contacts[1]} (all); in-flight {infl_sum} (base: gates.py on the base runs)")
print("hard checks (finished, no crash, no hit >= 1.2):", "PASS" if ok else "FAIL")

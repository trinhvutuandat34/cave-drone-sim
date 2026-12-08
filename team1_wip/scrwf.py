"""Screening of the jobs_wf switches against d61e8873 on the same seeds (rules fixed in NOTES 2026-12-08 08:15).

python scrwf.py <d61e8873 runs dir> [npz ...]     (default: wb_*.npz lf_*.npz sf_*.npz in the current folder)

Per run: lap / rescue / contacts / landing against d61e8873's evaluator run (and 7d87055 for information), shaft fast
approaches (true clearance < 0.6 m closing faster than 0.8 m/s) per shaft minute against d61e8873's telemetry
(tsA_block_*, t8_base), and for e20 the search time = rescue minus the first time within 20 m of the hint (truth).
"""
import glob
import json
import sys

import numpy as np

from compare import candidate, incumbent

SH = np.array([150.0, -178.0])
S = np.array([150.0, -237.28, 20.0])


def shaft_rate(f):
    z = np.load(f, allow_pickle=True)
    c = {k: i for i, k in enumerate(z["cols"])}
    L = z["log"]
    g = lambda k: L[:, c[k]]
    T = L[:, [c["tx"], c["ty"], c["tz"]]]
    sh = (np.hypot(*(T[:, :2] - SH).T) < 10) & (T[:, 2] > 2) & (T[:, 2] < 25) & (g("phase") >= 1) & (g("phase") <= 2)
    clr = g("clear")
    with np.errstate(invalid="ignore"):
        app = np.r_[0.0, -np.diff(clr) / np.maximum(np.diff(g("t")), 1e-3)]
        fast = sh & (clr < 0.6) & (app > 0.8)
    return fast.sum(), sh.sum() / 10.0


def search_time(T, t_res, seed):
    u = np.random.default_rng([seed, 7919]).normal(size=3)
    d = np.linalg.norm(T - (S + 20.0 * u / np.linalg.norm(u)), axis=1)
    t = np.arange(len(T)) * (0.5 if len(T) < 2000 else 0.1)
    i = np.flatnonzero(d < 20.0)
    return t_res - t[i[0]] if len(i) and np.isfinite(t_res) else np.nan


def base_trail(runs, seed, err):
    for f in glob.glob(f"{runs}/team1_rescue_easy_{'err20_' if err else ''}seed{seed}_*.json"):
        r = json.load(open(f, encoding="utf-8"))
        if r.get("sources", {}).get("team1.py", "").startswith("d61e8873"):
            return np.array(r["true"][0])
    return None


runs = sys.argv[1]
files = sys.argv[2:] or sorted(glob.glob("wb_*.npz") + glob.glob("lf_*.npz") + glob.glob("sf_*.npz"))
groups = {}
for f in files:
    seed, err, meta, C = candidate(f)
    B = incumbent(runs, seed, err, "d61e8873")
    V = incumbent("../runs", seed, err)
    tag = f.split("_")[0]
    base_tel = "t8_base.npz" if (seed == 8 and not err) else f"tsA_block_{'e20_' if err else ''}s{seed}.npz"
    fa, mins = shaft_rate(f)
    try:
        bfa, bmins = shaft_rate(base_tel)
    except FileNotFoundError:
        bfa, bmins = np.nan, np.nan
    row = dict(ok=C["ok"], status=C["status"], lap=C["lap"], blap=B["lap"] if B else np.nan, fl=C["fl"], bfl=B["fl"] if B else np.nan,
               worst=C["worst"], land=C["land"], fa=fa, mins=mins, bfa=bfa, bmins=bmins)
    if err:
        D = np.load(f)
        c = {k: i for i, k in enumerate(D["cols"])}
        T = D["log"][:, [c["tx"], c["ty"], c["tz"]]]
        tt = D["log"][:, 0]
        u = np.random.default_rng([seed, 7919]).normal(size=3)
        dh = np.linalg.norm(T - (S + 20.0 * u / np.linalg.norm(u)), axis=1)
        i = np.flatnonzero(dh < 20.0)
        row["search"] = C["res"] - tt[i[0]] if len(i) and np.isfinite(C["res"]) else np.nan
        BT = base_trail(runs, seed, err)
        row["bsearch"] = search_time(BT, B["res"], seed) if (B and BT is not None) else np.nan
    groups.setdefault(tag, []).append(row)
    print(f"{f:16s} {'e20' if err else 'std'} s{seed} | {C['status']} | lap {C['lap']:.1f} (d61e8873 {row['blap']:.1f}, {C['lap'] - row['blap']:+.1f};"
          f" 7d87055 {V['lap'] if V else np.nan:.1f}) | rescue {C['res']:.1f} ({B['res'] if B else np.nan:.1f})"
          f" | in-flight/td {C['fl']}/{C['td']} worst {C['worst']:.2f} (base {B['fl'] if B else '-'}/{B['td'] if B else '-'} {B['worst'] if B else np.nan:.2f})"
          f" | land {C['land']:.2f} | shaft fast {fa} in {mins:.0f} s (base {bfa} in {bmins:.0f} s)"
          + (f" | search {row['search']:.1f} (base {row['bsearch']:.1f})" if err else ""))
for tag, rows in groups.items():
    lap_d = np.nanmean([r["lap"] - r["blap"] for r in rows])
    fails = []
    if not all(r["ok"] for r in rows):
        fails.append("not all rescued and landed")
    if any(r["worst"] >= 1.2 for r in rows):
        fails.append("hit >= 1.2")
    if sum(r["fl"] for r in rows) > np.nansum([r["bfl"] for r in rows]):
        fails.append(f"in-flight {sum(r['fl'] for r in rows)} > base {int(np.nansum([r['bfl'] for r in rows]))}")
    if tag in ("wb", "lf"):
        if lap_d > 5.0:
            fails.append(f"mean lap {lap_d:+.1f} > +5")
        rate = sum(r["fa"] for r in rows) / max(sum(r["mins"] for r in rows) / 60, 1e-9)
        brate = np.nansum([r["bfa"] for r in rows]) / max(np.nansum([r["bmins"] for r in rows]) / 60, 1e-9)
        if not rate < brate:
            fails.append(f"shaft fast approaches {rate:.1f}/min not below base {brate:.1f}/min")
        extra = f"shaft fast approaches {rate:.1f}/min (base {brate:.1f}/min)"
    else:
        ds = np.nanmean([r.get("search", np.nan) - r.get("bsearch", np.nan) for r in rows])
        if not ds < 0:
            fails.append(f"mean search {ds:+.1f} s not below base")
        if not lap_d < 0:
            fails.append(f"mean lap {lap_d:+.1f} not below base")
        extra = f"mean search diff {ds:+.1f} s"
    print(f"== {tag}: n {len(rows)}, mean lap vs d61e8873 {lap_d:+.1f}, {extra}; {'PASS' if not fails else 'FAIL: ' + '; '.join(fails)}")

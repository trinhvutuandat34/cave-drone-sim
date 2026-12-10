"""Paired comparison of telem.py laps with the validated agent (7d87055, team1.py sha256 0adabf69) on the same seed and
hint error. Harness side: truth is read here only.

python compare.py <runs dir> tel_*.npz

Per run: success, lap, rescue time, survivor search (rescue time minus first arrival within 15 m of where the
rescue happened), shaft traversal (first time within 10 m of the shaft axis below 10 m up, to first time above 20 m
there), in-flight / touchdown contacts, worst hit, landing distance from the take-off spot (= base for one drone),
and localisation error of raw odometry vs the agent's corrected frame. Incumbent values come from its evaluator
result (0.5 s true/odom trails) and progress rows (contact split at the switch to descend, 10 s rows).
"""
import glob
import json
import re
import sys
from pathlib import Path

import numpy as np

SHAFT = np.array([150.0, -178.0])     # xy of the climb to the survivor's level (7d87055 climbs it on every seed)
INCUMBENT = "0adabf69"
S1 = 1.34            # m/s, every hit must stay under it (ACCEPTANCE.md section 3; 1.2 until 2026-12-10, section 10)


def shaft(t, P):
    """(t enter, seconds to climb, max z): enter = first time within 10 m of the shaft axis below 10 m up."""
    near = np.hypot(*(P[:, :2] - SHAFT).T) < 10.0
    low = np.flatnonzero(near & (P[:, 2] < 10.0))
    if not len(low):
        return np.nan, np.nan, P[:, 2].max()
    top = np.flatnonzero((np.arange(len(P)) > low[0]) & (np.hypot(*(P[:, :2] - SHAFT).T) < 15.0) & (P[:, 2] > 20.0))
    return t[low[0]], (t[top[0]] - t[low[0]]) if len(top) else np.nan, P[:, 2].max()


def search(t, P, t_res):
    if not np.isfinite(t_res):
        return np.nan
    at = P[np.argmin(abs(t - t_res))]
    return t_res - t[np.flatnonzero(np.linalg.norm(P - at, axis=1) < 15.0)[0]]


def incumbent(runs, seed, err, prefix=INCUMBENT):
    for f in glob.glob(f"{runs}/team1_rescue_easy_{'err20_' if err else ''}seed{seed}_*.json"):
        r = json.load(open(f, encoding="utf-8"))
        if not r.get("sources", {}).get("team1.py", "").startswith(prefix):
            continue
        s = r["score"]
        T, O = np.array(r["true"][0]), np.array(r["odom"][0])
        t = np.arange(len(T)) * 0.5
        rows = [json.loads(x) for x in open(f[:-5] + "_progress.jsonl", encoding="utf-8")]
        i = next(k for k, x in enumerate(rows) if str((x.get("debug") or {}).get("mode", "")).startswith("descend"))
        fl = rows[i - 1]["score"]["collisions"][0]
        t_res = float(list(s["rescued_at_s"].values())[0]) if s["rescued_at_s"] else np.nan
        k = np.argmin(abs(t - t_res)) if np.isfinite(t_res) else -1
        return dict(ok=s["success"], lap=s["lap_time_s"] or np.nan, res=t_res, search=search(t, T, t_res),
                    shaft=shaft(t, T), fl=fl, td=s["collisions"][0] - fl, worst=s["worst_hit_ms"][0],
                    land=np.hypot(*(T[-1, :2] - T[0, :2])), raw_res=np.linalg.norm(O[k] - T[k]),
                    raw_end=np.linalg.norm(O[-1] - T[-1]), cor_end=rows[-1].get("drift_corrected", np.nan),
                    battery=rows[-1]["battery"])
    return None


def candidate(f):
    D = np.load(f)
    c = {k: i for i, k in enumerate(D["cols"])}
    L = D["log"]
    meta = json.loads(str(D["meta"])) if "meta" in D else {}
    sc = str(D["score"])
    seed = meta.get("seed", int(re.search(r"s(\d+)\.npz$", f).group(1)))
    err = meta.get("target_error", 20.0 if "e20" in Path(f).stem else 0.0)
    t, ph = L[:, 0], L[:, c["phase"]].astype(int)
    T = L[:, [c["tx"], c["ty"], c["tz"]]]
    lap = re.search(r"'lap_time_s': ([\d.]+|None)", sc).group(1)
    res = re.search(r"'rescued_at_s': \{0: ([\d.]+)", sc)
    t_res = float(res.group(1)) if res else np.nan
    hit = L[:, c["hit"]]
    n_all = int(re.search(r"'collisions': \[(\d+)\]", sc).group(1))
    fl = int(((hit > 0) & (ph <= 3)).sum())
    k = np.argmin(abs(t - t_res)) if np.isfinite(t_res) else -1
    err_c = np.linalg.norm(L[:, [c["x"], c["y"], c["z"]]] - T, axis=1)
    err_o = np.linalg.norm(L[:, [c["ox"], c["oy"], c["oz"]]] - T, axis=1) if "ox" in c else np.full(len(L), np.nan)
    status = "ok" if "'success': True" in sc else ("OUT" if re.search(r"'out_of_course': \[0\]", sc)
                                                   else "CRASH" if re.search(r"'crashed': \[0\]", sc) else "FAIL")
    return seed, err, meta, dict(
        ok=status == "ok", status=status, lap=float(lap) if lap != "None" else np.nan, res=t_res,
        search=search(t, T, t_res), shaft=shaft(t, T), fl=fl, td=n_all - fl,
        worst=float(re.search(r"'worst_hit_ms': \[([\d.]+)\]", sc).group(1)),
        land=np.hypot(*(T[-1, :2] - T[0, :2])), raw_res=err_o[k], raw_end=err_o[-1], cor_res=err_c[k],
        cor_end=err_c[-1], cor_max=np.nanmax(err_c[ph <= 3]), raw_max=np.nanmax(err_o[ph <= 3]) if "ox" in c else np.nan,
        agent_search=0.1 * (ph == 2).sum(), t_end=t[-1])


def f1(x, n=1):
    return "-" if x is None or not np.isfinite(x) else f"{x:.{n}f}"


if __name__ == "__main__":
    runs, files = sys.argv[1], sys.argv[2:]
    diffs = []
    print("run | ok | lap (inc) diff | rescue (inc) | search (inc) | shaft enter/climb/zmax (inc) | contacts fl/td worst (inc)"
          " | land m (inc) | loc err raw->corrected at rescue / end / max out (inc raw end, corr end)")
    for f in files:
        seed, err, meta, C = candidate(f)
        B = incumbent(runs, seed, err)
        d = C["lap"] - B["lap"]
        if np.isfinite(d):
            diffs.append(d)
        print(f"{Path(f).stem} {'e20' if err else 'std'} s{seed} | {C['status']} | {f1(C['lap'])} ({f1(B['lap'])}) {f1(d)}"
              f" | {f1(C['res'])} ({f1(B['res'])}) | {f1(C['search'])} ({f1(B['search'])})"
              f" | {f1(C['shaft'][0], 0)}/{f1(C['shaft'][1], 0)}/{f1(C['shaft'][2])} ({f1(B['shaft'][0], 0)}/{f1(B['shaft'][1], 0)}/{f1(B['shaft'][2])})"
              f" | {C['fl']}/{C['td']} {C['worst']:.2f} ({B['fl']}/{B['td']} {B['worst']:.2f})"
              f" | {C['land']:.2f} ({B['land']:.2f})"
              f" | {f1(C['raw_res'], 2)}->{f1(C['cor_res'], 2)} / {f1(C['raw_end'], 2)}->{f1(C['cor_end'], 2)} / {f1(C['raw_max'], 2)}->{f1(C['cor_max'], 2)}"
              f" ({f1(B['raw_end'], 2)}, {f1(B['cor_end'], 2)})")
        if meta:
            print(f"    team1 {meta['sha256_lf']['agents/team1.py'][:8] if 'sha256_lf' in meta else meta['md5']['agents/team1.py'][:8]}"
                  f" overrides {meta.get('overrides')} stock cavesim {meta.get('cavesim_stock')}")
    if diffs:
        print(f"paired lap diffs (successful pairs): n {len(diffs)}, mean {np.mean(diffs):+.1f}, median {np.median(diffs):+.1f}")

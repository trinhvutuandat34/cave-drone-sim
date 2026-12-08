"""ACCEPTANCE sections 2-4 for a validation sweep against 7d87055 (team1.py 0adabf69), from evaluator files only.

python gates.py <candidate runs dir> <candidate team1.py hash prefix> [baseline runs dir]

Contacts split at the switch to descend in the 10 s progress rows (as for the baseline), landing distance = true
trail end vs start (the base for one drone), battery = last progress row.
"""
import sys

import numpy as np
from scipy.stats import wilcoxon

from compare import incumbent

cand_dir, prefix = sys.argv[1], sys.argv[2]
base_dir = sys.argv[3] if len(sys.argv) > 3 else "../runs"
fails, d_all = [], []
tot = dict(fl=0, fl_runs=0, td=0, worst=0.0)
for kind, err in (("std", 0), ("e20", 20)):
    laps, lands, diffs = [], [], []
    print(f"-- {kind}: seed | ok | lap (base) diff | rescue | in-flight/touchdown worst | land m | battery")
    for seed in range(10 if err else 14):
        C = incumbent(cand_dir, seed, err, prefix)
        if C is None:
            print(f"   s{seed}: missing")
            fails.append(f"{kind} s{seed}: no finished run, counts as no success")
            continue
        B = incumbent(base_dir, seed, err) if seed < 10 else None
        d = C["lap"] - B["lap"] if B else np.nan
        tag = "" if seed < 10 else " (unseen)"
        print(f"   s{seed}{tag} | {C['ok']} | {C['lap']:.1f} ({B['lap']:.1f}) {d:+.1f}" if B else f"   s{seed}{tag} | {C['ok']} | {C['lap']:.1f}", end="")
        print(f" | {C['res']:.1f} | {C['fl']}/{C['td']} {C['worst']:.2f} | {C['land']:.2f} | {C['battery']:.2f}")
        if not C["ok"]:
            fails.append(f"{kind} s{seed}: no success")
        if C["worst"] >= 1.2:
            fails.append(f"S1 {kind} s{seed}: hit {C['worst']:.2f}")
        if C["land"] > 3.0:                     # S4: the course radius (1.5 until 2026-12-08, user's decision)
            fails.append(f"S4 {kind} s{seed}: landed {C['land']:.2f} m")
        if C["battery"] < 0.55:
            fails.append(f"S6 {kind} s{seed}: battery {C['battery']:.2f}")
        if B and d > 30:
            fails.append(f"per-seed check {kind} s{seed}: {d:+.1f} s, diagnose")
        if seed < 10:
            laps.append(C["lap"]); lands.append(C["land"]); diffs.append(d)
            tot["fl"] += C["fl"]; tot["fl_runs"] += C["fl"] > 0; tot["td"] += C["td"]
    if laps:
        print(f"   median lap {np.median(laps):.1f} (n {len(laps)}), median land {np.median(lands):.2f}, mean diff {np.nanmean(diffs):+.1f}")
        if kind == "std" and np.median(lands) > 0.76:
            fails.append(f"S5 std median land {np.median(lands):.2f} > 0.76")
        if kind == "e20" and np.median(lands) > 1.01:
            fails.append(f"S5 e20 median land {np.median(lands):.2f} > 1.01")
        tot[kind] = np.median(laps)
        d_all += diffs
print(f"S2 in-flight {tot['fl']} in {tot['fl_runs']} runs (<= 9 in <= 8); S3 touchdown {tot['td']} (<= 17)")
if tot["fl"] > 9 or tot["fl_runs"] > 8:
    fails.append("S2")
if tot["td"] > 17:
    fails.append("S3")
d_all = np.array([x for x in d_all if np.isfinite(x)])
if len(d_all) >= 2:
    p = wilcoxon(d_all, alternative="less").pvalue
    print(f"paired diffs n {len(d_all)}: mean {d_all.mean():+.1f}, median {np.median(d_all):+.1f}, one-sided Wilcoxon p {p:.4f}")
    A = tot.get("std", np.inf) < 300 and tot.get("e20", np.inf) <= 348.8
    B1 = tot.get("std", np.inf) <= 315.6 and tot.get("e20", np.inf) <= 348.8 and p < 0.05
    B2 = tot["fl"] + tot["td"] <= 18 and tot["fl"] <= 4 and tot.get("std", np.inf) <= 325.6 and tot.get("e20", np.inf) <= 353.8
    print(f"performance: A {A}, B1 {B1}, B2 {B2} (contacts {tot['fl'] + tot['td']})")
print("hard-gate failures:", fails or "none")

"""273e7238 (val_lat) vs 944818d4 / cfeb459b / 264ebef8 per seed. Run from team1_wip."""
import sys; sys.path.insert(0, ".")
import numpy as np
from scipy.stats import wilcoxon
from results_slam import SEEDS, folder, runs

VAL = sys.argv[1]
R = {"273e7238": runs("273e7238", VAL)}
for h in ("944818d4", "cfeb459b", "264ebef8"):
    R[h] = runs(h, folder(h) if h != "264ebef8" else sys.argv[2])
keys = [(k, s) for k, _, s in SEEDS]
print("seed     | 273e7238 | 944818d4 | cfeb459b | 264ebef8")
for k in keys:
    print(f"{k[0]} s{k[1]:<2} | " + " | ".join(f"{R[h][k]['lap']:6.1f} {R[h][k]['fl']}/{R[h][k]['td']} {R[h][k]['worst']:.2f}" if k in R[h] else "   -   " for h in R))
for h in R:
    for kind in ("std", "e20"):
        L = [R[h][k]["lap"] for k in keys if k in R[h] and k[0] == kind and k[1] <= 9]
        print(h, kind, "n", len(L), "median %.1f mean %.1f" % (np.median(L), np.mean(L)) if L else "")
    L24 = [R[h][k]["lap"] for k in keys if k in R[h]]
    fl = sum(R[h][k]["fl"] for k in keys if k in R[h]); td = sum(R[h][k]["td"] for k in keys if k in R[h])
    w = max(R[h][k]["worst"] for k in keys if k in R[h]); ok = sum(bool(R[h][k]["ok"]) for k in keys if k in R[h])
    print(f"{h} all n {len(L24)} ok {ok} median {np.median(L24):.1f} in-flight {fl} touchdown {td} worst {w:.2f}")
for h in ("944818d4", "cfeb459b", "264ebef8"):
    ks = [k for k in keys if k in R[h] and k in R["273e7238"]]
    d = np.array([R["273e7238"][k]["lap"] - R[h][k]["lap"] for k in ks])
    print(f"vs {h}: n {len(d)} mean {d.mean():+.1f} median {np.median(d):+.1f} faster on {int((d<0).sum())}, Wilcoxon less p {wilcoxon(d, alternative='less').pvalue:.4f}")
for h in ("944818d4", "264ebef8"):
    d = {f"{k[0]} s{k[1]}": round(R["273e7238"][k]["lap"] - R[h][k]["lap"], 1) for k in keys if k in R[h]}
    print(h, "slower>5:", {k: v for k, v in d.items() if v > 5}, "faster>5:", {k: v for k, v in d.items() if v < -5})

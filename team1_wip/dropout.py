"""Close-roof dropouts in telemetry: roof_gap < G on one tick, inf on the next (in flight, phase <= 3).
For each: true roof gap then, and whether an in-flight contact follows within 1.5 s; plus every in-flight contact's
roof_true / clear and whether the sensed roof was blank in the 0.6 s before it."""
import glob, sys
import numpy as np
G = float(sys.argv[1]) if len(sys.argv) > 1 else 0.8
tot = dict(files=0, drop=0, drop_real=0, drop_hit=0, hits=0, hits_roof=0, hits_roof_blank=0)
for f in sorted(glob.glob("*.npz")):
    try:
        z = np.load(f, allow_pickle=True)
        cols = list(z["cols"]); L = z["log"]
    except Exception:
        continue
    c = {k: L[:, i] for i, k in enumerate(cols)}
    if not {"roof_gap", "roof_true", "phase", "hit", "clear", "tvz"} <= set(c):
        continue
    tot["files"] += 1
    fl = c["phase"] <= 3
    rg, rt, hit, t = c["roof_gap"], c["roof_true"], c["hit"], c["t"]
    d = np.flatnonzero(fl[1:] & (rg[:-1] < G) & ~np.isfinite(rg[1:])) + 1
    hits = np.flatnonzero(fl & (hit > 0.3))
    for i in d:
        real = rt[i] < G + 0.3
        later = hits[(t[hits] > t[i]) & (t[hits] < t[i] + 1.5)]
        tot["drop"] += 1; tot["drop_real"] += real; tot["drop_hit"] += len(later) > 0
        if len(later):
            print(f"{f:22s} drop t {t[i]:6.1f} gap {rg[i-1]:.2f} -> inf, true {rt[i]:.2f}; hit {hit[later[0]]:.2f} at {t[later[0]]:.1f}")
    for i in hits:
        tot["hits"] += 1
        roofish = rt[i] < 0.35
        tot["hits_roof"] += roofish
        w = (t > t[i] - 0.6) & (t <= t[i])
        blank = roofish and (~np.isfinite(rg[w])).any()
        tot["hits_roof_blank"] += blank
        print(f"{f:22s} HIT t {t[i]:6.1f} {hit[i]:.2f} roof_true {rt[i]:.2f} clear {c['clear'][i]:.2f} vz {c['tvz'][i]:+.2f} sensed {' '.join(f'{x:.2f}' for x in rg[w])}")
print(tot)

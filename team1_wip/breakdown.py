"""Split each lap's time by phase, and the time lost below V_RESCUE by the stage that slowed us.

python breakdown.py prof_*.npz

Lost time per tick = dt * (1 - actual speed / 3): what flying that tick's distance at 3 m/s would have saved.
It is shared among the stages in proportion to how much each cut the speed on that tick.
"""
import sys
from pathlib import Path

import numpy as np

V, DT = 3.0, 0.1
CAUSES = ["aim point short", "side cap", "climb cap/avoid", "tube brake", "closing brake", "height guards",
          "blind climb", "autopilot lag", "survivor closing", "no path", "other"]
total = {}
for f in sys.argv[1:]:
    D = np.load(f)
    c = {k: i for i, k in enumerate(D["cols"])}
    L = D["log"]
    g = lambda k: np.nan_to_num(L[:, c[k]], nan=np.nan)      # noqa: E731
    phases = list(D["phases"])
    ph = L[:, c["phase"]].astype(int)
    act = g("act")
    lost = DT * np.clip(1 - act / V, 0, None)
    pid = np.fmin(g("pid"), V)
    drops = np.stack([
        np.clip(V - pid, 0, None),
        np.clip(pid - g("follow"), 0, None),
        np.clip(g("follow") - g("in_tube"), 0, None),
        np.clip(g("in_tube") - g("tube"), 0, None),
        np.clip(g("tube") - g("close"), 0, None),
        np.clip(g("close") - g("pre_blind"), 0, None),
        np.clip(g("pre_blind") - g("blind"), 0, None),
        np.clip(g("cmd") - act, 0, None),
    ], 1)
    drops = np.nan_to_num(drops)
    flying = np.isin(ph, [phases.index(p) for p in ("outbound", "search", "return")])
    share = np.zeros((len(L), len(CAUSES)))
    s = drops.sum(1)
    share[:, :8] = drops / np.where(s > 0, s, 1)[:, None]
    share[s == 0, 10] = 1
    surv, nopath = L[:, c["survivor"]] > 0, L[:, c["has_path"]] == 0
    share[surv | nopath] = 0
    share[surv, 8] = 1
    share[nopath & ~surv, 9] = 1
    by = share * (lost * flying)[:, None]
    print(f"== {Path(f).name}: {D['score']}")
    print("   phase time s (distance m): " + ", ".join(f"{p} {DT * (ph == i).sum():.0f} ({DT * act[ph == i].sum():.0f})"
                                                     for i, p in enumerate(phases) if (ph == i).any()))
    fly = flying.sum() * DT
    print(f"   flying {fly:.0f} s, mean speed {act[flying].mean():.2f} m/s, lost vs 3 m/s {by.sum():.0f} s;"
          f" below 1 m/s {DT * (flying & (act < 1)).sum():.0f} s")
    for i in np.argsort(-by.sum(0)):
        if by[:, i].sum() >= 0.5:
            per = ", ".join(f"{p} {by[ph == j, i].sum():.0f}" for j, p in enumerate(phases)
                            if by[ph == j, i].sum() >= 0.5)
            print(f"   {CAUSES[i]:18s} {by[:, i].sum():5.0f} s  ({per})")
            total[CAUSES[i]] = total.get(CAUSES[i], 0) + by[:, i].sum()
if len(sys.argv) > 2:
    print("== all runs: " + ", ".join(f"{k} {v:.0f}" for k, v in sorted(total.items(), key=lambda kv: -kv[1])))

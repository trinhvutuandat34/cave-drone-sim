import sys, numpy as np
for f in sys.argv[1:]:
    D = np.load(f); c = {k: i for i, k in enumerate(D["cols"])}; L = D["log"]
    g = lambda *k: L[:, [c[x] for x in k]]
    ph = L[:, c["phase"]].astype(int)
    follow = np.isin(ph, [1, 2, 3]) & (L[:, c["has_path"]] > 0) & (L[:, c["survivor"]] == 0) & np.isfinite(L[:, c["xte"]])
    pos, aim, vel, cmd, pid = g("x","y","z"), g("ax","ay","az"), g("vx","vy","vz"), g("cx","cy","cz"), g("px","py","pz")
    rel = aim - pos
    dist = np.linalg.norm(rel, axis=1)
    brg = np.arctan2(rel[:, 1], rel[:, 0])
    dbrg = np.abs(np.angle(np.exp(1j * np.diff(brg))))
    rp = np.diff(L[:, c["path_id"]]) != 0
    f2 = follow[1:] & follow[:-1]
    ddist = np.abs(np.diff(dist))
    print(f, "follow ticks", follow.sum(), "replan ticks", (rp & f2).sum())
    print(" aim dist pct 10/50/90:", np.percentile(dist[follow], [10, 50, 90]).round(2))
    for name, m in [("replan", rp & f2), ("no replan", ~rp & f2)]:
        print(f"  {name}: aim bearing step deg p50/p90/p99 {np.degrees(np.percentile(dbrg[m], [50, 90, 99])).round(1)},"
              f" >10deg frac {np.mean(dbrg[m] > np.radians(10)):.3f}; aim dist step p90 {np.percentile(ddist[m], 90):.2f}")
    big = f2 & (dbrg > np.radians(10))
    print("  bearing steps >10deg:", big.sum(), "of which replan", (big & rp).sum(), "dist change >1m", (big & (ddist > 1)).sum())
    # how much do replans move the aim relative to drone
    print("  replan |d rel| p50/p90:", np.percentile(np.linalg.norm(np.diff(rel, axis=0), axis=1)[rp & f2], [50, 90]).round(2),
          " non-replan:", np.percentile(np.linalg.norm(np.diff(rel, axis=0), axis=1)[~rp & f2], [50, 90]).round(2))
    sp = np.linalg.norm(vel[:, :2], axis=1)
    print("  speed p50", np.median(sp[follow]).round(2), " cmd speed p50", np.median(np.linalg.norm(cmd[follow], axis=1)).round(2),
          " pid norm p50", np.median(np.linalg.norm(pid[follow], axis=1)).round(2))

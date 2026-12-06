"""Controller metrics from telem.py logs: tracking, overshoot, weaving and their causes, clearance.

python ctrlstats.py tel_*.npz

Weaving: the heading of the true horizontal velocity turns one way then the other (each over 0.5 rad/s) within 2 s.
Overshoot: the heading swings more than 10 deg past the aim point's bearing while that bearing holds still
(under 3 deg per tick for the last second), i.e. the controller, not the target, caused the crossing.
Each event is put down to the first cause active in the 1.5 s before it; the rate while each cause is active,
against the rate while none is, keeps a cause that is merely common from looking guilty.
"""
import re
import sys
from pathlib import Path

import numpy as np

DT = 0.1
wrap = lambda a: np.angle(np.exp(1j * a))          # noqa: E731


def recent(ev, s):
    return np.convolve(ev.astype(float), np.ones(int(round(s / DT)) + 1), "full")[:len(ev)] > 0


def stats(f):
    D = np.load(f)
    c = {k: i for i, k in enumerate(D["cols"])}
    L = D["log"]
    col = lambda *k: L[:, [c[x] for x in k]]           # noqa: E731
    ph = L[:, c["phase"]].astype(int)
    pos, vel, cmd, aim = col("x", "y", "z"), col("vx", "vy", "vz"), col("cx", "cy", "cz"), col("ax", "ay", "az")
    tvel, pid = col("tvx", "tvy", "tvz"), col("px", "py", "pz")
    xte, clear, hit = L[:, c["xte"]], L[:, c["clear"]], L[:, c["hit"]]
    corr = col("corr_yaw", "corr_x", "corr_y")
    sc = str(D["score"])
    lap = float(re.search(r"'lap_time_s': ([\d.]+|None)", sc).group(1).replace("None", "nan"))
    ok = "'success': True" in sc
    fly = np.isin(ph, [1, 2, 3])
    follow = fly & (L[:, c["has_path"]] > 0) & (L[:, c["survivor"]] == 0) & np.isfinite(xte)
    moving = follow & (np.hypot(tvel[:, 0], tvel[:, 1]) > 1.0)

    # What moves the target or the frame under the controller.
    rel = aim - pos
    brg = np.arctan2(rel[:, 1], rel[:, 0])
    dbrg = np.r_[0.0, np.abs(wrap(np.diff(brg)))]
    replan = np.r_[False, np.diff(L[:, c["path_id"]]) != 0]
    swing = dbrg > np.radians(10)
    frame = np.r_[0.0, np.hypot(*np.diff(corr[:, 1:], axis=0).T) + 10 * np.abs(np.diff(corr[:, 0]))] > 0.1
    W = 1.5
    causes = {"replan swing": recent(replan & swing, W), "aim swing": recent(swing & ~replan, W),
              "frame jump": recent(frame, W), "rock <0.6 m": recent(clear < 0.6, W)}

    # Weaving, on the true velocity's heading (immune to the aim and the frame).
    hd = np.unwrap(np.arctan2(tvel[:, 1], tvel[:, 0]))
    rate = np.convolve(np.gradient(hd, DT), np.ones(3) / 3, "same")
    weave = np.zeros(len(L), bool)
    last_s, last_k = 0, -100
    for k in np.flatnonzero(moving):
        s = np.sign(rate[k]) if abs(rate[k]) > 0.5 else 0
        if s and s != last_s:
            weave[k] = bool(last_s) and k - last_k <= 20
            last_s = s
        if s:
            last_k = k
    # Overshoot past a still aim: agent-frame velocity against the agent-frame aim bearing.
    herr = wrap(np.arctan2(vel[:, 1], vel[:, 0]) - brg)
    still = ~recent(dbrg > np.radians(3), 1.0)
    over = np.zeros(len(L), bool)
    for k in np.flatnonzero(moving & still)[1:]:
        j = k - 10
        if j >= 0 and still[k] and abs(herr[k]) > np.radians(10) and (np.sign(herr[j:k]) == -np.sign(herr[k])).any():
            if not over[k - 15:k].any():
                over[k] = True

    def attribute(ev, base):
        out, left, none = {}, ev.copy(), base.copy()
        for m in causes.values():
            none &= ~m
        per_min = lambda m: 600 * (ev & m).sum() / max(m.sum(), 1)       # noqa: E731
        for name, m in causes.items():
            m = m & base
            out[name] = f"{int((left & m).sum())} ({per_min(m):.1f}/min while active, {100 * m.sum() / max(base.sum(), 1):.0f}% of time)"
            left &= ~m
        out["none (controller)"] = f"{int((left & base).sum())} ({per_min(none):.1f}/min, {100 * none.sum() / max(base.sum(), 1):.0f}% of time)"
        return out

    dcmd = np.r_[0.0, np.linalg.norm(np.diff(cmd, axis=0), axis=1)]
    steady = follow & ~recent(dcmd > 0.2, 1.0)
    vt = np.linalg.norm(cmd - vel, axis=1)
    sp_err = np.linalg.norm(vel, axis=1) - np.linalg.norm(tvel, axis=1)      # rotation-free
    ok_ = np.isfinite(sp_err) & fly
    sp_err = sp_err[ok_] - np.convolve(sp_err[ok_], np.ones(21) / 21, "same")
    sat = follow & (np.linalg.norm(pid, axis=1) > np.linalg.norm(cmd, axis=1) + 0.05)
    minutes = DT * moving.sum() / 60
    tp = col("tx", "ty", "tz")
    route = {}
    for i, p in [(1, "out"), (3, "back")]:
        q = tp[ph == i]
        seg = np.linalg.norm(np.diff(q, axis=0), axis=1)
        cs = np.r_[0, np.cumsum(seg)]
        st = np.linalg.norm(q[100:] - q[:-100], axis=1) / np.maximum(cs[100:] - cs[:-100], 1e-6)
        route[p] = (np.abs(np.diff(q[:, 2])).sum(), np.median(st) if len(st) else np.nan)
    big = replan & (ph == 1) & (dbrg > np.radians(60))
    goal_jumps = np.nan
    if "gx" in c:
        gl = col("gx", "gy", "gz")
        dg = np.linalg.norm(np.diff(gl, axis=0), axis=1)
        goal_jumps = int(np.nansum(dg > 5.0))
    return dict(
        name=Path(f).stem, ok=ok, lap=lap, follow_s=DT * follow.sum(),
        phase_s={p: DT * (ph == i).sum() for i, p in [(1, "out"), (2, "search"), (3, "back")]},
        dist={p: np.linalg.norm(tvel[ph == i], axis=1).sum() * DT for i, p in [(1, "out"), (3, "back")]},
        xte_mean=np.nanmean(xte[follow]), xte_p95=np.nanpercentile(xte[follow], 95), xte_max=np.nanmax(xte[follow]),
        weave_per_min=weave.sum() / minutes, weave=attribute(weave, moving),
        over_per_min=over.sum() / minutes, over=attribute(over, moving & still),
        lag_mean=vt[follow].mean(), lag_steady=vt[steady].mean(), steady_s=DT * steady.sum(),
        vz_err_steady=(cmd[steady, 2] - vel[steady, 2]).mean(), vel_noise=sp_err.std(),
        sat_frac=sat.sum() / max(follow.sum(), 1), replans_per_min=replan[follow].sum() / (DT * follow.sum() / 60),
        swing_frac=(replan & swing)[follow].sum() / max(replan[follow].sum(), 1),
        clear_min=clear[fly].min(), clear_lt03=DT * (fly & (clear < 0.3)).sum(), clear_lt05=DT * (fly & (clear < 0.5)).sum(),
        hits=int((hit > 0).sum()), hit_max=hit.max(), route=route, big_swings=int(big.sum()), goal_jumps=goal_jumps,
        inflight_hits=int(((hit > 0) & fly).sum()))


if __name__ == "__main__":
    for r in map(stats, sys.argv[1:]):
        print(f"== {r['name']}: success {r['ok']}, lap {r['lap']:.1f} s, following {r['follow_s']:.0f} s,"
              f" replans {r['replans_per_min']:.1f}/min ({100 * r['swing_frac']:.0f}% swing the aim >10 deg)")
        print("   phases " + ", ".join(f"{p} {v:.0f} s" for p, v in r["phase_s"].items())
              + "; flown " + ", ".join(f"{p} {v:.0f} m" for p, v in r["dist"].items())
              + "; vertical " + ", ".join(f"{p} {v[0]:.0f} m" for p, v in r["route"].items())
              + "; 10 s straightness " + ", ".join(f"{p} {v[1]:.2f}" for p, v in r["route"].items()))
        print(f"   outbound replans swinging the aim >60 deg: {r['big_swings']}; goal jumps >5 m: {r['goal_jumps']};"
              f" in-flight hits {r['inflight_hits']}")
        print(f"   cross-track mean {r['xte_mean']:.2f} p95 {r['xte_p95']:.2f} max {r['xte_max']:.2f} m;"
              f" |cmd-vel| mean {r['lag_mean']:.2f}, steady {r['lag_steady']:.2f} m/s over {r['steady_s']:.0f} s;"
              f" steady vz error {r['vz_err_steady']:+.3f} m/s")
        print(f"   weaving {r['weave_per_min']:.2f}/min: {r['weave']}")
        print(f"   overshoot past a still aim {r['over_per_min']:.2f}/min: {r['over']}")
        print(f"   PID output over the speed cap {100 * r['sat_frac']:.0f}% of following; speed noise sd {r['vel_noise']:.3f} m/s")
        print(f"   clearance min {r['clear_min']:.2f} m, <0.3 m {r['clear_lt03']:.1f} s, <0.5 m {r['clear_lt05']:.1f} s;"
              f" hits {r['hits']}, worst {r['hit_max']:.2f} m/s")

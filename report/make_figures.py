"""Figures and summary numbers for the final report.
Run: D:/report_venv/Scripts/python.exe report/make_figures.py   (after build_data.py)
"""
import json, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.stats import wilcoxon

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, "report")
import analyze  # noqa: E402  (loads the flyable map once)

D = analyze.D
DR = json.load(open("report/data/analysis_drift.json"))
NAMES = ["7d87055", "cfeb459b", "944818d4", "273e7238"]
SUB = "273e7238"                       # submitted agent (agents/team1.py since 2026-12-12)
LABEL = {"7d87055": "7d87055 (no SLAM, baseline)", "cfeb459b": "cfeb459b (SLAM, safe reference)", "944818d4": "944818d4 (SLAM, fast reference)",
         "273e7238": "273e7238 (SLAM, submitted)"}
COL = {"7d87055": "#8a8a8a", "cfeb459b": "#1f77b4", "944818d4": "#e8710a", "273e7238": "#7b3fa0"}
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 150})
FIG = "report/figures/"


def get(name, kind, lo=0, hi=9):
    return sorted([r for r in D[name] if r["kind"] == kind and lo <= r["seed"] <= hi and r["success"]], key=lambda r: r["seed"])


# ---------- summary numbers
S = {}
for n in NAMES:
    S[n] = {}
    for kind in ("std", "e20"):
        rs = get(n, kind)
        S[n][kind] = dict(n=len(rs), laps=[r["lap"] for r in rs], seeds=[r["seed"] for r in rs],
                          resc=[r["rescued"] for r in rs], hit=[r["worst_hit"] for r in rs],
                          land=[round(r["landing"], 2) for r in rs], coll=[r["collisions"] for r in rs],
                          bat=[r["battery"] for r in rs],
                          median=float(np.median([r["lap"] for r in rs])), mean=float(np.mean([r["lap"] for r in rs])),
                          lo=min(r["lap"] for r in rs), hi=max(r["lap"] for r in rs))
    un = [r for r in D[n] if r["seed"] >= 10 and r["success"]]
    S[n]["unseen"] = dict(n=len(un), laps=[r["lap"] for r in un], seeds=[r["seed"] for r in un],
                          median=float(np.median([r["lap"] for r in un])) if un else None)
base = {(k, s): l for k in ("std", "e20") for s, l in zip(S["7d87055"][k]["seeds"], S["7d87055"][k]["laps"])}
for n in ("cfeb459b", "944818d4", "273e7238"):
    diff = []
    for k in ("std", "e20"):
        for s, l in zip(S[n][k]["seeds"], S[n][k]["laps"]):
            diff.append(l - base[(k, s)])
    diff = np.array(diff)
    S[n]["paired"] = dict(n=len(diff), mean=float(diff.mean()), median=float(np.median(diff)),
                          p_less=float(wilcoxon(diff, alternative="less").pvalue), faster=int((diff < 0).sum()))
# the submitted agent against the two SLAM references, all 24 paired runs (std 0-13, e20 0-9)
def lapmap(n):
    return {(r["kind"], r["seed"]): r["lap"] for r in D[n] if r["success"]}
for ref in ("cfeb459b", "944818d4"):
    a, b = lapmap(SUB), lapmap(ref)
    diff = np.array([a[k] - b[k] for k in sorted(a) if k in b])
    S["sub_vs_" + ref] = dict(n=len(diff), mean=float(diff.mean()), median=float(np.median(diff)), faster=int((diff < 0).sum()),
                              p_less=float(wilcoxon(diff, alternative="less").pvalue))
    print(SUB, "vs", ref, S["sub_vs_" + ref])
json.dump(S, open("report/data/summary.json", "w"), indent=1)
for n in NAMES:
    print(n, {k: (round(S[n][k]["median"], 1) if S[n][k].get("median") else None) for k in ("std", "e20", "unseen")}, S[n].get("paired"))

# ---------- F1 laps per seed
fig, axs = plt.subplots(1, 2, figsize=(9, 3.2), sharey=True)
for ax, kind, ttl in zip(axs, ("std", "e20"), ("Standard hint (seeds 0-9)", "20 m hint error (seeds 0-9)")):
    w = 0.2
    for i, n in enumerate(NAMES):
        ax.bar(np.array(S[n][kind]["seeds"]) + (i - 1.5) * w, S[n][kind]["laps"], w, color=COL[n], label=LABEL[n])
    ax.axhline(500, color="crimson", lw=1, ls="--"); ax.text(-0.4, 506, "course limit 500 s", ha="left", color="crimson", fontsize=8)
    ax.axhline(300, color="green", lw=1, ls=":"); ax.text(-0.4, 280, "team target 300 s", ha="left", color="green", fontsize=8, bbox=dict(fc="white", ec="none", pad=0.5))
    ax.set_title(ttl); ax.set_xlabel("seed"); ax.set_xticks(range(10)); ax.set_ylim(250, 540)
axs[0].set_ylabel("lap time (s)")
h, l = axs[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=4, frameon=False, fontsize=8)
fig.tight_layout(rect=(0, 0.07, 1, 1)); fig.savefig(FIG + "f1_laps.png"); plt.close(fig)

# ---------- F2 phases
fig, ax = plt.subplots(figsize=(6.2, 3.0))
for i, n in enumerate(NAMES):
    rs = [r for k in ("std", "e20") for r in get(n, k)]
    o = np.mean([r["rescued"] for r in rs]); b = np.mean([r["lap"] - r["rescued"] for r in rs])
    ax.barh(i, o, color="#4c78a8", label="outbound to rescue" if i == 0 else None)
    ax.barh(i, b, left=o, color="#f58518", label="return and landing" if i == 0 else None)
    ax.text(o / 2, i, "%.0f s" % o, ha="center", va="center", color="white", fontsize=8)
    ax.text(o + b / 2, i, "%.0f s" % b, ha="center", va="center", color="white", fontsize=8)
ax.set_yticks(range(len(NAMES))); ax.set_yticklabels(NAMES); ax.invert_yaxis(); ax.set_xlabel("mean over the 20 runs (s)")
ax.legend(frameon=False, fontsize=8, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2); fig.tight_layout(); fig.savefig(FIG + "f2_phases.png"); plt.close(fig)

# ---------- F3 route (submitted agent, std 0-9) top and side
fig, axs = plt.subplots(1, 2, figsize=(9, 3.4), gridspec_kw=dict(width_ratios=[1.1, 1]))
ax, ax2 = axs
for r in get(SUB, "std"):
    P = analyze.per_run(r)
    tr = P["tr"]; res = P["phase"] == 0
    ax.plot(tr[res, 0], tr[res, 1], color="#1f77b4", lw=0.6, alpha=0.6)
    ax.plot(tr[~res, 0], tr[~res, 1], color="#e8710a", lw=0.6, alpha=0.6)
ax.plot([], [], color="#1f77b4", label="outbound"); ax.plot([], [], color="#e8710a", label="return")
ax.scatter([0], [0], c="k", s=25, zorder=5); ax.annotate("base", (0, 0), (6, 12), fontsize=8)
ax.scatter([150], [-237.3], marker="*", c="crimson", s=70, zorder=5); ax.annotate("survivor", (150, -237.3), (95, -228), fontsize=8)
ax.set_aspect("equal"); ax.set_xlabel("x (m)"); ax.set_ylabel("y (m)"); ax.set_title("Top view, standard seeds 0-9"); ax.legend(frameon=False, fontsize=8, loc="center left", bbox_to_anchor=(0.0, 0.8))
r = get(SUB, "std", 3, 3)[0]; P = analyze.per_run(r)
along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P["tr"], axis=0), axis=1))]
ax2.fill_between(along, P["floor"], P["ceil"], color="#dddddd", label="flyable space")
ax2.plot(along, P["tr"][:, 2], color="#1f77b4", lw=1.2, label="drone height")
ir = int(P["tres"] / 0.5); ax2.axvline(along[ir], color="crimson", lw=0.8, ls="--"); ax2.text(along[ir] + 8, 3, "rescue %.0f s" % P["tres"], color="crimson", fontsize=8)
ax2.set_xlabel("distance flown (m)"); ax2.set_ylabel("z (m)"); ax2.set_title("Side view, seed 3 (%s)" % SUB); ax2.legend(frameon=False, fontsize=8, loc="upper right")
fig.tight_layout(); fig.savefig(FIG + "f3_route.png"); plt.close(fig)

# ---------- F4 drift over time (median across runs, 10 s bins)
fig, axs = plt.subplots(1, 4, figsize=(10.4, 2.9), sharey=True)
for ax, n in zip(axs, NAMES):
    W = DR[n]["windows"]
    t = np.array([w["t"] for w in W]); raw = np.array([w["drift"] for w in W]); dc = np.array([w["dc"] for w in W])
    ts = np.arange(10, 400, 10)
    mr = [np.median(raw[t == x]) if (t == x).sum() > 3 else np.nan for x in ts]
    mc = [np.median(dc[t == x]) if (t == x).sum() > 3 else np.nan for x in ts]
    ax.plot(ts, mr, color="#999", lw=1.5, label="raw odometry"); ax.plot(ts, mc, color=("#222" if n == "7d87055" else COL[n]), lw=1.5, label="corrected frame")
    ax.set_title(n); ax.set_xlabel("time (s)")
axs[0].set_ylabel("position error, median (m)"); axs[0].legend(frameon=False, fontsize=8)
fig.tight_layout(); fig.savefig(FIG + "f4_drift_time.png"); plt.close(fig)

# ---------- F5 speed bins
bins = [0, 1.5, 2.0, 2.5, 2.9, 3.1]; names = ["<1.5", "1.5-2", "2-2.5", "2.5-2.9", "2.9-3"]
fig, axs = plt.subplots(1, 2, figsize=(9, 3))
x = np.arange(len(names)); w = 0.2
stats = {}
for i, n in enumerate(NAMES):
    W = DR[n]["windows"]
    sp = np.array([q["speed"] for q in W]); dd = np.array([q["dd"] for q in W]); dist = np.array([q["dist"] for q in W]); dc = np.array([q["dc"] for q in W])
    m = dist > 5
    g, c, cnt = [], [], []
    for lo, hi in zip(bins[:-1], bins[1:]):
        s = m & (sp >= lo) & (sp < hi)
        g.append(1000 * np.median(dd[s] / dist[s])); c.append(np.median(dc[s])); cnt.append(int(s.sum()))
    stats[n] = dict(growth=g, corrected=c, n=cnt, corr_speed_growth=float(np.corrcoef(sp[m], dd[m] / dist[m])[0, 1]))
    axs[0].bar(x + (i - 1.5) * w, g, w, color=COL[n], label=n); axs[1].bar(x + (i - 1.5) * w, c, w, color=COL[n])
for ax in axs:
    ax.set_xticks(x); ax.set_xticklabels(names); ax.set_xlabel("mean speed in a 10 s window (m/s)")
axs[0].set_ylabel("raw odometry growth (mm per m flown)"); axs[1].set_ylabel("corrected-frame error (m)")
axs[0].legend(frameon=False, fontsize=8)
axs[0].set_title("Raw odometry error added per metre"); axs[1].set_title("Error left after correction")
fig.tight_layout(); fig.savefig(FIG + "f5_speed_error.png"); plt.close(fig)
json.dump(stats, open("report/data/speed_bins.json", "w"), indent=1)

# ---------- F6 altitude: heights above floor and below ceiling, outbound vs return (submitted agent, all runs)
hs = {0: [], 1: []}; hcs = {0: [], 1: []}
for r in D[SUB]:
    if not r["success"]:
        continue
    P = analyze.per_run(r); ok = ~np.isnan(P["floor"]) & (P["t"] > 12)
    for ph in (0, 1):
        m = ok & (P["phase"] == ph)
        hs[ph] += list((P["tr"][m, 2] - P["floor"][m])); hcs[ph] += list((P["ceil"][m] - P["tr"][m, 2]))
fig, axs = plt.subplots(1, 2, figsize=(9, 2.9))
for ph, nm, c in ((0, "outbound", "#1f77b4"), (1, "return", "#e8710a")):
    axs[0].hist(np.clip(hs[ph], 0, 15), bins=np.arange(0, 15.5, 0.5), histtype="step", color=c, lw=1.5, density=True, label="%s, median %.1f m" % (nm, np.median(hs[ph])))
    axs[1].hist(np.clip(hcs[ph], 0, 15), bins=np.arange(0, 15.5, 0.5), histtype="step", color=c, lw=1.5, density=True, label="%s, median %.1f m" % (nm, np.median(hcs[ph])))
axs[0].set_xlabel("height above the flyable floor (m)"); axs[1].set_xlabel("room below the flyable ceiling (m)")
for ax in axs:
    ax.legend(frameon=False, fontsize=8); ax.set_ylabel("share of time")
fig.tight_layout(); fig.savefig(FIG + "f6_height.png"); plt.close(fig)
ALT = dict(out_h=float(np.median(hs[0])), ret_h=float(np.median(hs[1])), out_hc=float(np.median(hcs[0])), ret_hc=float(np.median(hcs[1])),
           h_p10=float(np.percentile(hs[0] + hs[1], 10)), h_p90=float(np.percentile(hs[0] + hs[1], 90)))

# ---------- F7 slope descent: 5 s windows where the floor falls >= 1.5 m
fig, ax = plt.subplots(figsize=(4.6, 3.6))
pts = {0: [], 1: []}
for r in D[SUB]:
    if not r["success"]:
        continue
    P = analyze.per_run(r); fl = analyze.smooth(P["floor"], 3); z = P["tr"][:, 2]; w = 10
    for i in range(0, len(z) - w, w // 2):
        ph = P["phase"][i]
        if ph != P["phase"][i + w]:
            continue
        dfl = fl[i] - fl[i + w]; hd = np.linalg.norm(P["tr"][i + w, :2] - P["tr"][i, :2])
        if dfl >= 1.5 and hd > 3:
            pts[ph].append((dfl, z[i] - z[i + w]))
for ph, nm, c in ((0, "outbound", "#1f77b4"), (1, "return", "#e8710a")):
    a = np.array(pts[ph]); ax.scatter(a[:, 0], a[:, 1], s=7, alpha=0.5, color=c, label="%s (%d windows)" % (nm, len(a)))
mx = 9; ax.plot([0, mx], [0, mx], "k--", lw=0.8); ax.text(mx - 0.2, mx - 0.8, "follows terrain 1:1", ha="right", fontsize=8)
ax.plot([0, mx], [0, 0], color="#555", lw=0.8); ax.text(mx - 0.2, 0.3, "holds altitude", ha="right", fontsize=8)
ax.set_xlim(0, mx); ax.set_ylim(-3, mx); ax.set_xlabel("floor drop in 5 s (m)"); ax.set_ylabel("drone drop in 5 s (m)"); ax.legend(frameon=False, fontsize=8, loc="upper left")
fig.tight_layout(); fig.savefig(FIG + "f7_slope.png"); plt.close(fig)
SL = {nm: dict(n=len(pts[ph]), median_ratio=float(np.median([b / a for a, b in pts[ph]])), mean_floor_drop=float(np.mean([a for a, b in pts[ph]])),
               mean_drone_drop=float(np.mean([b for a, b in pts[ph]]))) for ph, nm in ((0, "outbound"), (1, "return"))}
json.dump(dict(alt=ALT, slope=SL), open("report/data/alt_slope.json", "w"), indent=1)
print(ALT, SL)

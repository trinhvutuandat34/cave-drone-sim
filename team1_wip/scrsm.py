"""Screening of the sm switches (AIM_INTERP: ai_*, COMMIT_M: cm_*, TRAVEL_W: tw_*) against d61e8873 on the same seeds.
Rules fixed in NOTES 2026-12-08 11:25 before any run finished.

python scrsm.py <d61e8873 runs dir> [npz ...]     (default: ai_*.npz cm_*.npz tw_*.npz in the current folder)

Per run, against d61e8873's evaluator run (lap, contacts, landing) and its telemetry (tsA_block_*: same flight):
outbound / return seconds, command steps over 0.5 m/s in one tick per minute (outbound, return), replans swinging the
aim more than 30 deg per outbound minute, weaving per minute (ctrlstats), outbound tracking loss (s of |cmd| - |v|),
outbound metres flown and metres descended (truth).
"""
import glob
import sys

import numpy as np

from compare import candidate, incumbent
from ctrlstats import stats


def smooth(f):
    D = np.load(f)
    c = {k: i for i, k in enumerate(D["cols"])}
    L = D["log"]
    g = lambda *k: L[:, [c[x] for x in k]]                 # noqa: E731
    ph = L[:, c["phase"]].astype(int)
    cmd, pos, aim, tv = g("cx", "cy", "cz"), g("x", "y", "z"), g("ax", "ay", "az"), g("tvx", "tvy", "tvz")
    pid = L[:, c["path_id"]]
    r = {}
    for P, k in ((1, "out"), (3, "back")):
        o = np.flatnonzero(ph == P)[1:]
        steps = np.linalg.norm(cmd[o] - cmd[o - 1], axis=1) > 0.5
        r[k + "_s"] = 0.1 * len(o)
        r[k + "_steps"] = steps.sum() / max(len(o) / 600, 1e-9)
    o = np.flatnonzero((ph == 1) & np.r_[False, np.diff(pid) != 0])
    o = o[o > 12]
    a1, a0 = aim[o] - pos[o], aim[o - 1] - pos[o - 1]
    cos = (a1 * a0).sum(1) / np.maximum(np.linalg.norm(a1, axis=1) * np.linalg.norm(a0, axis=1), 1e-9)
    r["swings"] = (cos < np.cos(np.radians(30))).sum() / max(r["out_s"] / 60, 1e-9)
    out = ph == 1
    tp = g("tx", "ty", "tz")[out]
    r["out_m"] = np.linalg.norm(np.diff(tp, axis=0), axis=1).sum()
    r["down"] = -np.clip(np.diff(tp[:, 2]), None, 0).sum()
    r["track"] = 0.1 * (np.maximum(np.linalg.norm(cmd[out], axis=1) - np.linalg.norm(tv[out], axis=1), 0) / 3.0).sum()
    r["weave"] = stats(f)["weave_per_min"]
    return r


runs = sys.argv[1]
files = sys.argv[2:] or sorted(glob.glob("ai_*.npz") + glob.glob("cm_*.npz") + glob.glob("tw_*.npz"))
groups = {}
for f in files:
    seed, err, meta, C = candidate(f)
    B = incumbent(runs, seed, err, "d61e8873")
    V = incumbent("../runs", seed, err)
    S, SB = smooth(f), smooth(f"tsA_block_{'e20_' if err else ''}s{seed}.npz")
    tag = f.split("_")[0]
    groups.setdefault(tag, []).append(dict(C=C, B=B, S=S, SB=SB))
    print(f"{f:14s} {'e20' if err else 'std'} s{seed} | {C['status']} | lap {C['lap']:.1f} (d61e8873 {B['lap']:.1f}, {C['lap'] - B['lap']:+.1f};"
          f" 7d87055 {V['lap'] if V else np.nan:.1f}) | in-flight/td {C['fl']}/{C['td']} worst {C['worst']:.2f}"
          f" (base {B['fl']}/{B['td']} {B['worst']:.2f}) | land {C['land']:.2f} ({B['land']:.2f})")
    print(f"{'':14s} out {S['out_s']:.0f} s ({SB['out_s']:.0f}), back {S['back_s']:.0f} s ({SB['back_s']:.0f}) | cmd steps/min out"
          f" {S['out_steps']:.0f} ({SB['out_steps']:.0f}), back {S['back_steps']:.0f} ({SB['back_steps']:.0f}) | swings/min"
          f" {S['swings']:.1f} ({SB['swings']:.1f}) | weave/min {S['weave']:.1f} ({SB['weave']:.1f}) | tracking loss"
          f" {S['track']:.0f} s ({SB['track']:.0f}) | out {S['out_m']:.0f} m ({SB['out_m']:.0f}), down {S['down']:.0f} m ({SB['down']:.0f})")
for tag, rows in groups.items():
    mean = lambda k, src="S": np.mean([r[src][k] for r in rows])          # noqa: E731
    lap_d = np.mean([r["C"]["lap"] - r["B"]["lap"] for r in rows])
    back_d = mean("back_s") - mean("back_s", "SB")
    fails = []
    if not all(r["C"]["ok"] for r in rows):
        fails.append("not all rescued and landed")
    if any(r["C"]["worst"] >= 1.2 for r in rows):
        fails.append("hit >= 1.2")
    if any(r["C"]["land"] > 3.0 for r in rows):          # follows S4 (1.5 until 2026-12-08)
        fails.append("landing > 3.0 m")
    if sum(r["C"]["fl"] for r in rows) > sum(r["B"]["fl"] for r in rows):
        fails.append(f"in-flight {sum(r['C']['fl'] for r in rows)} > base {sum(r['B']['fl'] for r in rows)}")
    if not lap_d <= 0:
        fails.append(f"mean lap {lap_d:+.1f} s not <= 0")
    if tag == "ai":
        cut = 1 - mean("out_steps") / mean("out_steps", "SB")
        if cut < 0.25:
            fails.append(f"outbound command steps cut {cut:.0%} < 25%")
        if back_d > 1.0:
            fails.append(f"return leg {back_d:+.1f} s > +1")
        extra = f"outbound command steps {cut:+.0%} fewer, return leg {back_d:+.1f} s"
    elif tag == "tw":
        cut = 1 - mean("down") / mean("down", "SB")
        if not cut > 0:
            fails.append(f"outbound descent not reduced ({cut:+.0%})")
        extra = f"outbound descent {cut:+.0%} less, outbound {mean('out_m') - mean('out_m', 'SB'):+.0f} m"
    else:
        cut = 1 - mean("swings") / mean("swings", "SB")
        if cut < 0.25:
            fails.append(f"replan swings cut {cut:.0%} < 25%")
        extra = f"replan swings {cut:+.0%} fewer"
    print(f"== {tag}: n {len(rows)}, mean lap vs d61e8873 {lap_d:+.1f} s, {extra}, weave {mean('weave'):.1f}/min"
          f" ({mean('weave', 'SB'):.1f}); {'PASS' if not fails else 'FAIL: ' + '; '.join(fails)}")

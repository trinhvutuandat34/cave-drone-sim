"""Outbound smoothness per telemetry lap: python smooth.py a.npz ...
turns/min: horizontal command heading change > 30 deg tick to tick (|c_xy| > 0.5 m/s both)
steps/min: |command change| > 0.5 m/s in one tick; rev/min: command reverses (> 120 deg) within 1 s
nopath s: outbound ticks with no path; replans/min: new path objects; jerk: mean |true accel change| m/s^3"""
import sys, numpy as np
rows = []
for f in sys.argv[1:]:
    d = np.load(f, allow_pickle=True); L = d['log']; C = list(d['cols'])
    g = lambda k: L[:, C.index(k)]
    ob = g('phase') == 1
    c = np.c_[g('cx'), g('cy'), g('cz')][ob]
    tv = np.c_[g('tvx'), g('tvy'), g('tvz')][ob]
    mins = ob.sum() / 600
    h = np.arctan2(c[:, 1], c[:, 0]); sp = np.hypot(c[:, 0], c[:, 1])
    dh = np.abs((np.diff(h) + np.pi) % (2 * np.pi) - np.pi)
    turns = ((dh > np.radians(30)) & (sp[1:] > 0.5) & (sp[:-1] > 0.5)).sum() / mins
    steps = (np.linalg.norm(np.diff(c, axis=0), axis=1) > 0.5).sum() / mins
    cu = c / np.maximum(np.linalg.norm(c, axis=1, keepdims=True), 1e-9)
    rev = ((cu[10:] * cu[:-10]).sum(1) < np.cos(np.radians(120))).sum() / mins
    acc = np.diff(tv, axis=0) / 0.1
    jerk = np.linalg.norm(np.diff(acc, axis=0), axis=1).mean() / 0.1
    nop = 0.1 * (g('has_path')[ob] == 0).sum()
    pid = g('path_id')[ob]; repl = (np.diff(pid) != 0).sum() / mins
    rows.append((turns, steps, rev, jerk, nop, repl))
    print(f"{f.split('/')[-1]:>16} turns {turns:5.1f}/min steps {steps:5.1f}/min rev {rev:5.1f}/min jerk {jerk:5.1f} nopath {nop:4.1f}s replans {repl:4.1f}/min")
r = np.mean(rows, 0)
print(f"{'mean':>16} turns {r[0]:5.1f}/min steps {r[1]:5.1f}/min rev {r[2]:5.1f}/min jerk {r[3]:5.1f} nopath {r[4]:4.1f}s replans {r[5]:4.1f}/min")

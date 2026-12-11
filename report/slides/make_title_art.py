"""Dark top-view of the ten 273e7238 (submitted) standard routes for the title slide.
Run: D:/report_venv/Scripts/python.exe report/slides/make_title_art.py"""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(ROOT)
D = json.load(open("report/data/runs_full.json"))
fig, ax = plt.subplots(figsize=(3.6, 5.6), dpi=200)
fig.patch.set_facecolor("#1B242C"); ax.set_facecolor("#1B242C")
for r in D["273e7238"]:
    if r["kind"] == "std" and r["seed"] < 10 and r["success"]:
        tr = np.array(r["trail"]); n = int((r["rescued"]) / 0.5)
        ax.plot(tr[:n, 0], tr[:n, 1], color="#F2A33A", lw=1.0, alpha=0.55)
        ax.plot(tr[n:, 0], tr[n:, 1], color="#7FD1D6", lw=1.0, alpha=0.45)
ax.scatter([0], [0], c="white", s=26, zorder=5); ax.scatter([150], [-237.3], marker="*", c="#FF6B5A", s=120, zorder=5)
ax.set_aspect("equal"); ax.axis("off"); ax.set_xlim(-25, 185); ax.set_ylim(-262, 20)
fig.subplots_adjust(0, 0, 1, 1); fig.savefig("report/slides/title_art.png", facecolor=fig.get_facecolor()); print("ok")

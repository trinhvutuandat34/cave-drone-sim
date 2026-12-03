"""Plot the PID exercise's tracking error from runs/team1_pid_log.csv as an SVG (no plotting library needed).

python -m agents.team1_pid_plot [runs/team1_pid_log.csv] [docs/team1_pid_error.svg]

Top: distance to the current waypoint over the whole flight. Every jump is a waypoint switch (the next
one is ~1 m further on); between jumps the PID pulls the error down. Bottom: the first ZOOM_S seconds.
"""
import csv
import sys
from pathlib import Path

import numpy as np

ZOOM_S = 30.0
W, H, PAD = 900, 230, 45
COLORS = {"outbound": "#2a6fdb", "return": "#d9822b", "home": "#2e9e5b"}


def panel(t, e, mode, y0, title, t_max):
    """One chart: |error| against time, coloured by mode, drawn at vertical offset y0."""
    e_max = max(float(np.percentile(e, 99.5)), 1.0)
    x = PAD + (t - t[0]) / max(t_max - t[0], 1e-9) * (W - 2 * PAD)
    y = y0 + H - PAD - np.minimum(e / e_max, 1.0) * (H - 2 * PAD)
    out = [f'<text x="{PAD}" y="{y0 + 18}" font-size="14" font-weight="bold">{title}</text>',
           f'<line x1="{PAD}" y1="{y0 + H - PAD}" x2="{W - PAD}" y2="{y0 + H - PAD}" stroke="#888"/>',
           f'<line x1="{PAD}" y1="{y0 + PAD}" x2="{PAD}" y2="{y0 + H - PAD}" stroke="#888"/>',
           f'<text x="{PAD - 5}" y="{y0 + PAD + 4}" font-size="11" text-anchor="end">{e_max:.1f} m</text>',
           f'<text x="{PAD - 5}" y="{y0 + H - PAD + 4}" font-size="11" text-anchor="end">0</text>',
           f'<text x="{PAD}" y="{y0 + H - PAD + 16}" font-size="11">{t[0]:.0f} s</text>',
           f'<text x="{W - PAD}" y="{y0 + H - PAD + 16}" font-size="11" text-anchor="end">{t_max:.0f} s</text>']
    start = 0
    for k in range(1, len(t) + 1):     # one polyline per run of the same mode
        if k == len(t) or mode[k] != mode[start]:
            pts = " ".join(f"{a:.1f},{b:.1f}" for a, b in zip(x[start:k], y[start:k]))
            out.append(f'<polyline points="{pts}" fill="none" stroke="{COLORS.get(mode[start], "#555")}" stroke-width="1"/>')
            start = k
    return out


def main(log=Path("runs/team1_pid_log.csv"), svg=Path("docs/team1_pid_error.svg")):
    rows = list(csv.DictReader(Path(log).open()))
    t = np.array([float(r["t"]) for r in rows])
    e = np.linalg.norm([[float(r["ex"]), float(r["ey"]), float(r["ez"])] for r in rows], axis=1)
    mode = [r["mode"] for r in rows]
    z = t <= t[0] + ZOOM_S
    legend = [f'<text x="{W - PAD - 260 + 90 * i}" y="18" font-size="12" fill="{c}">■ {m}</text>'
              for i, (m, c) in enumerate(COLORS.items())]
    body = (panel(t, e, mode, 0, "Distance to current waypoint |e| (m), whole flight", t[-1])
            + panel(t[z], e[z], [m for m, k in zip(mode, z) if k], H, f"First {ZOOM_S:.0f} s", t[z][-1]) + legend)
    Path(svg).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{2 * H}" '
                         f'font-family="sans-serif"><rect width="100%" height="100%" fill="white"/>{"".join(body)}</svg>',
                         encoding="utf-8")
    print(f"{len(rows)} rows -> {svg}")


if __name__ == "__main__":
    main(*sys.argv[1:])

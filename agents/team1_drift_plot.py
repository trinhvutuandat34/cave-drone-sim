"""Plot odometry drift against the agent's drift-corrected (SLAM) frame for evaluator runs, as an SVG.

python -m agents.team1_drift_plot [docs/team1_drift.svg] [progress.jsonl ...]

Reads the evaluator's progress logs (rows every 10 s with `drift` and `drift_corrected`: distance from
the true position, measured by the evaluator; the agent never sees truth). Without file arguments it
takes the newest log per seed in runs/ that has those fields. One panel per seed: grey is raw
odometry, blue is where the agent believes it is after scan matching / GPS; the dashed line is the rescue.
"""
import json
import sys
from pathlib import Path

COLS, W, H, PAD = 3, 300, 170, 32
RAW, FIX = "#9a9a9a", "#2a6fdb"


def load(path):
    rows = [json.loads(line) for line in Path(path).open()]
    rows = [r for r in rows if "drift" in r]
    rescued = rows[-1]["score"]["rescued_at_s"].get("0") if rows else None
    return rows, rescued


def latest_logs(runs=Path("runs")):
    best = {}
    for p in sorted(runs.glob("team1_rescue_easy_seed*_progress.jsonl")):   # timestamped names: newest last
        with p.open() as f:
            if "drift" in f.readline():
                best[p.name.split("_seed")[1].split("_")[0]] = p
    return [best[k] for k in sorted(best, key=int)]


def main(svg="docs/team1_drift.svg", *logs):
    logs = [Path(p) for p in logs] or latest_logs()
    runs = [(p, *load(p)) for p in logs]
    runs = [r for r in runs if r[1]]
    d_max = max(max(row["drift"] for row in rows) for _, rows, _ in runs)
    t_max = max(rows[-1]["t"] for _, rows, _ in runs)
    out = []
    for k, (p, rows, rescued) in enumerate(runs):
        x0, y0 = (k % COLS) * W, 24 + (k // COLS) * H
        sx = lambda t: x0 + PAD + t / t_max * (W - 2 * PAD)                     # noqa: E731
        sy = lambda d: y0 + H - PAD - d / d_max * (H - 2 * PAD)                 # noqa: E731
        seed = p.name.split("_seed")[1].split("_")[0]
        end = rows[-1]
        out += [f'<text x="{x0 + PAD}" y="{y0 + 16}" font-size="12" font-weight="bold">seed {seed}: '
                f'end {end["drift"]:.1f} m raw, {end.get("drift_corrected", float("nan")):.2f} m corrected</text>',
                f'<line x1="{x0 + PAD}" y1="{sy(0)}" x2="{x0 + W - PAD}" y2="{sy(0)}" stroke="#888"/>',
                f'<line x1="{x0 + PAD}" y1="{sy(d_max)}" x2="{x0 + PAD}" y2="{sy(0)}" stroke="#888"/>',
                f'<text x="{x0 + PAD - 3}" y="{sy(d_max) + 4}" font-size="10" text-anchor="end">{d_max:.0f}</text>',
                f'<text x="{x0 + PAD - 3}" y="{sy(0) + 4}" font-size="10" text-anchor="end">0</text>',
                f'<text x="{x0 + W - PAD}" y="{sy(0) + 13}" font-size="10" text-anchor="end">{t_max:.0f} s</text>']
        if rescued is not None:
            out.append(f'<line x1="{sx(rescued):.1f}" y1="{sy(d_max)}" x2="{sx(rescued):.1f}" y2="{sy(0)}" '
                       f'stroke="#d9822b" stroke-dasharray="3,3"/>')
        for key, color in (("drift", RAW), ("drift_corrected", FIX)):
            pts = " ".join(f"{sx(r['t']):.1f},{sy(r[key]):.1f}" for r in rows if key in r)
            out.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="1.5"/>')
    out.append(f'<text x="{PAD}" y="15" font-size="12">Distance from true position (m): '
               f'<tspan fill="{RAW}">raw odometry</tspan>, <tspan fill="{FIX}">agent\'s corrected frame</tspan>, '
               f'<tspan fill="#d9822b">rescue</tspan></text>')
    rows_n = -(-len(runs) // COLS)
    Path(svg).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{COLS * W}" height="{24 + rows_n * H}" '
                         f'font-family="sans-serif"><rect width="100%" height="100%" fill="white"/>{"".join(out)}</svg>',
                         encoding="utf-8")
    print(f"{len(runs)} runs -> {svg}")


if __name__ == "__main__":
    main(*sys.argv[1:])

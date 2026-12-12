"""Landing-fix screening verdict, rule fixed in team1_wip/NOTES.md before the runs: all landed; no landing > 1.5 m;
median landing distance and touchdown hits no worse than the old rule; descend-to-landed median at most +3 s;
std 4 lands <= 1.5 m; the control (old rule rerun in the fix's worktree) matches the old-rule log line for line.
python lcheck.py <team1_wip dir> <old log> <fix log> <full mission npz> [<control log>]"""
import re
import sys
import numpy as np

wip, off_log, on_log, full = sys.argv[1:5]
ctrl = sys.argv[5] if len(sys.argv) > 5 else None
pat = re.compile(r"seed (\d+) (\w+) t +[\d.]+ descend->end +([-\d.]+) s touchdown hits (\d+) worst ([\d.]+)"
                 r" all hits (\d+) final ([\d.]+) m")


def lines(name):
    return [ln.strip() for ln in open(f"{wip}/{name}", encoding="utf-8", errors="replace") if pat.search(ln)]


def bench(name):
    rows = [pat.search(ln) for ln in lines(name)]
    st = [m[2] for m in rows]
    dt, td, worst, fin = (np.array([float(m[k]) for m in rows]) for k in (3, 4, 5, 7))
    print(f"{name}: {len(rows)} seeds, landed {st.count('landed')}, final median {np.median(fin):.2f} max {fin.max():.2f} m,"
          f" >1.0 m {int((fin > 1.0).sum())}, touchdown hits {int(td.sum())} worst {worst.max():.2f},"
          f" descend->end median {np.median(dt):.1f} s")
    return dict(n=len(rows), landed=st.count("landed"), fin=fin, td=td.sum(), dt=np.median(dt))


off, on = bench(off_log), bench(on_log)
z = np.load(f"{wip}/{full}")
L, cols = z["log"], list(z["cols"])
tx, ty = L[:, cols.index("tx")], L[:, cols.index("ty")]
s4 = float(np.hypot(tx[-1] - tx[0], ty[-1] - ty[0]))
print(f"{full}: final {s4:.2f} m (val_rt std 4: 1.60 m); score {z['score']}")
checks = {
    "20 + 20 seeds, all landed": off["n"] == on["n"] == 20 and on["landed"] == 20,
    "no landing > 1.5 m": on["fin"].max() <= 1.5 and s4 <= 1.5,
    "median landing no worse": np.median(on["fin"]) <= np.median(off["fin"]),
    "touchdown hits no worse": on["td"] <= off["td"],
    "descend->end median <= +3 s": on["dt"] <= off["dt"] + 3.0,
    "std 4 lands <= 1.5 m": s4 <= 1.5,
}
if ctrl:
    c = lines(ctrl)
    checks[f"control matches old rule ({len(c)} seeds)"] = len(c) > 0 and c == lines(off_log)[:len(c)]
for k, v in checks.items():
    print(f"  {'PASS' if v else 'FAIL'}  {k}")
print("SCREENING", "PASSED" if all(checks.values()) else "FAILED")

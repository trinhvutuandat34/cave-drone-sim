"""LAND_LULL screening verdict, rule fixed in team1_wip/NOTES.md (2026-12-08 12:32) before the runs: all 20 landed; none
past 1.5 m (bench and std 4 mission); at most 1 past 1.0 m (old rule: 4); median landing <= 0.40 m (old 0.36); touchdown
hits <= the old rule's; descend-to-landed median <= old + 1 s and mean <= old mean; the control (old rule rerun in the
fix's worktree) matches the old-rule log line for line.
python llcheck.py <team1_wip dir> <old log> <fix log> <full mission npz> <control log>"""
import re
import sys
import numpy as np

wip, off_log, on_log, full, ctrl = sys.argv[1:6]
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
          f" descend->end median {np.median(dt):.1f} mean {dt.mean():.2f} s")
    return dict(n=len(rows), landed=st.count("landed"), fin=fin, td=td.sum(), dtm=np.median(dt), dta=dt.mean())


off, on = bench(off_log), bench(on_log)
z = np.load(f"{wip}/{full}")
L, cols = z["log"], list(z["cols"])
tx, ty = L[:, cols.index("tx")], L[:, cols.index("ty")]
s4 = float(np.hypot(tx[-1] - tx[0], ty[-1] - ty[0]))
print(f"{full}: final {s4:.2f} m (val_rb std 4: 1.60 m); score {z['score']}")
c = lines(ctrl)
checks = {
    "20 + 20 seeds, all landed": off["n"] == on["n"] == 20 and on["landed"] == 20,
    "no landing > 1.5 m (bench, std 4)": on["fin"].max() <= 1.5 and s4 <= 1.5,
    "at most 1 landing > 1.0 m": (on["fin"] > 1.0).sum() <= 1,
    "median landing <= 0.40 m": np.median(on["fin"]) <= 0.40,
    "touchdown hits no worse": on["td"] <= off["td"],
    "descend->end median <= old + 1 s": on["dtm"] <= off["dtm"] + 1.0,
    "descend->end mean <= old": on["dta"] <= off["dta"],
    f"control matches old rule ({len(c)} seeds)": len(c) > 0 and c == lines(off_log)[:len(c)],
}
for k, v in checks.items():
    print(f"  {'PASS' if v else 'FAIL'}  {k}")
print("SCREENING", "PASSED" if all(checks.values()) else "FAILED")

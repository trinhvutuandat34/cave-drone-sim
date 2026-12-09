"""Judge landing bench logs (landtest.py / landdiag.py lines) against the fixed bench rule (NOTES 2026-12-09 16:57/18:31).

python landjudge.py <variant.log> [<old.log>]
Without old.log: all landed, touchdown hits <= 7, median <= 0.41 m, max <= 2.0 m, descend-to-landed median <= 6.5 s.
With old.log (fresh seeds): all landed, hits <= old - 3, median <= old + 0.05 m, max <= 2.0 m, descend median <= 6.5 s.
"""
import re
import sys

import numpy as np


def stats(path):
    rows = [l for l in open(path, encoding="utf-8", errors="replace") if l.startswith("seed ")]
    g = lambda pat, l: float(re.search(pat, l).group(1))
    return dict(n=len(rows), landed=sum(l.split()[2] == "landed" for l in rows),
                hits=int(sum(g(r"touchdown hits (\d+)", l) for l in rows)),
                med=float(np.median([g(r"final +([\d.]+)", l) for l in rows])),
                max=max(g(r"final +([\d.]+)", l) for l in rows),
                desc=float(np.median([g(r"end +([\d.]+)", l) for l in rows])))


v = stats(sys.argv[1])
old = stats(sys.argv[2]) if len(sys.argv) > 2 else None
checks = [("all landed", v["landed"] == v["n"] == 20),
          ("hits <= %s" % ("old - 3" if old else "7"), v["hits"] <= (old["hits"] - 3 if old else 7)),
          ("median <= %s" % ("old + 0.05" if old else "0.41"), v["med"] <= (old["med"] + 0.05 if old else 0.41)),
          ("max <= 2.0", v["max"] <= 2.0), ("descend median <= 6.5", v["desc"] <= 6.5)]
print("variant", {k: round(x, 2) for k, x in v.items()})
if old:
    print("old    ", {k: round(x, 2) for k, x in old.items()})
for name, ok in checks:
    print(f"  {'pass' if ok else 'FAIL'}  {name}")
print("PASS" if all(ok for _, ok in checks) else "FAIL")

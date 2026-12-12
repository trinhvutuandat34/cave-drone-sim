import re, sys
rows = []
for f in sys.argv[1:]:
    seed = None
    for line in open(f):
        m = re.match(r"seed (\d+) .*hits (\d+).*?(\| hand at\s+([\d.]+) s vxy ([\d.]+) vz ([+-][\d.]+) z ([\d.]+))?$", line.strip())
        if line.startswith("seed"):
            seed = dict(f=f.split("/")[-1][:-4], s=int(m.group(1)), hits=int(m.group(2)),
                        hand=None if not m.group(3) else tuple(float(m.group(i)) for i in (4, 5, 6, 7)), first=None)
            rows.append(seed)
        elif "contact" in line and seed and seed["first"] is None:
            c = re.findall(r"[-+]?\d+\.\d+|flying|landing|landed|HIT|touch", line)
            seed["first"] = (float(c[0]), c[1], float(c[2]), float(c[3]), float(c[4]), c[5])
for r in rows:
    h, c = r["hand"], r["first"]
    dt = (c[0] - h[0]) if (h and c) else None
    print(f"{r['f']:7s} s{r['s']:2d} hits {r['hits']} first {c[1] if c else '-':7s} {c[5] if c else '':7s} |v| {c[2] if c else 0:.2f} vxy {c[3] if c else 0:.2f} vz {c[4] if c else 0:+.2f}"
          + (f"  hand z {h[3]:.2f} vxy {h[1]:.2f} vz {h[2]:+.2f} wait {dt:4.1f}" if h else "  (no hand line)"))

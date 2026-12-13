"""Are two validation sets the same flights? Pairs runs by (target error, seed) and compares the evaluator score,
the true and odometry trails, and every 10 s progress row (pose, velocity, command, SLAM state, battery).

python cmp_same.py <runs dir> <hash prefix> <reference runs dir> <reference hash prefix>
Exit 0 only if every paired run is identical and both sets have the same (error, seed) pairs.
"""
import json
import sys
from pathlib import Path


def load(d, prefix):
    out = {}
    for f in sorted(Path(d).glob("team1_rescue_easy*.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        if r.get("sources", {}).get("team1.py", "").startswith(prefix) and r.get("finished"):
            prog = f.with_name(f.stem + "_progress.jsonl")
            rows = [json.loads(x) for x in prog.read_text(encoding="utf-8").splitlines()] if prog.exists() else None
            out[(r["target_error_m"], r["seed"])] = (r, rows)
    return out


def first_diff(a, b, path=""):
    if type(a) is not type(b):
        return path or "type"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{path}.{k} missing"
            d = first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
    elif isinstance(a, list):
        if len(a) != len(b):
            return f"{path} length {len(a)} vs {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
    elif a != b:
        return f"{path}: {a} vs {b}"
    return ""


new, ref = load(sys.argv[1], sys.argv[2]), load(sys.argv[3], sys.argv[4])
same = 0
for key in sorted(set(new) | set(ref)):
    err, seed = key
    tag = f"{'e20' if err else 'std'} s{seed}"
    if key not in new or key not in ref:
        print(f"{tag}: only in {'new' if key in new else 'reference'}")
        continue
    (a, pa), (b, pb) = new[key], ref[key]
    d = (first_diff(a["score"], b["score"], "score") or first_diff(a["true"], b["true"], "true")
         or first_diff(a["odom"], b["odom"], "odom"))
    if not d and pa is not None and pb is not None:
        d = first_diff(pa, pb, "progress")
    rows = "no progress file" if pa is None or pb is None else f"{len(pa)} progress rows"
    print(f"{tag}: lap {a['score']['lap_time_s']} vs {b['score']['lap_time_s']}, "
          + ("IDENTICAL" if not d else f"DIFFERENT at {d[:160]}") + f" ({rows})")
    same += not d
print(f"{same} of {len(set(new) | set(ref))} identical (new {len(new)}, reference {len(ref)})")
sys.exit(0 if same == len(new) == len(ref) and set(new) == set(ref) else 1)

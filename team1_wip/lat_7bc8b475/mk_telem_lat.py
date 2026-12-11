"""telem_lat.py = telem.py + a truth audit of the cells LAT_R adds to the course (harness side only)."""
import sys
from pathlib import Path
src = Path(sys.argv[1]).read_text(encoding="utf-8")
src = src.replace('"""Fly one rescue lap', '"""LAT audit build of telem.py: every replan, the cells LAT_R adds to the course are checked with the\nreferee\'s rays (sim.py check_course: rock within ENCLOSED_M straight up and down); AUDIT lines when the path\nuses one, a summary at the end.\n\nFly one rescue lap', 1)
hook = '''
# ---- LAT audit: plan() with two lines added that keep the cells LAT_R added
import inspect, textwrap                                       # noqa: E402
from cavesim.sim import CAVE_GROUP, ENCLOSED_M                 # noqa: E402
_src = textwrap.dedent(inspect.getsource(team1.TeamAgent.plan)).split("\\n")
for _key, _add, _before in (("if LAT_R > 0:", "_c0 = course.copy()", True),
                            ("self.course_lo, self.course_mask = lo,", "self._lat = dict(lo=lo, extra=course & ~_c0) if LAT_R > 0 else None", True)):
    _hit = [i for i, s in enumerate(_src) if s.strip().startswith(_key)]
    assert len(_hit) == 1, _key
    _i = _hit[0]
    _src.insert(_i, _src[_i][:len(_src[_i]) - len(_src[_i].lstrip())] + _add)
_ns = dict(vars(team1))
exec("\\n".join(_src), _ns)
team1.TeamAgent.plan = _ns["plan"]
AUD = dict(replans=0, cells=0, cells_x=0, used=0, used_x=0, used_replans=0, worst=[])
_rng = np.random.default_rng(0)


def audit(ag, obs_pos):
    lat, ag._lat = getattr(ag, "_lat", None), None
    if lat is None:
        return
    d = sim.drones[0]
    shift = np.asarray(d.last_truth["pos"]) - obs_pos
    cells = np.argwhere(lat["extra"])
    on_path = np.zeros(0, int)
    if len(ag.path):
        q = np.array([ag.cell(p) for p in ag.path]) - lat["lo"]
        ok = np.all((q >= 0) & (q < lat["extra"].shape), axis=1)
        on_path = np.flatnonzero(ok)[lat["extra"][tuple(q[ok].T)]]
    AUD["replans"] += 1
    if not len(cells):
        return
    pick = cells if len(cells) <= 3000 else cells[_rng.choice(len(cells), 3000, replace=False)]
    pts = np.vstack([ag.world(pick + lat["lo"]), np.array([ag.path[i] for i in on_path]).reshape(-1, 3)]) + shift
    starts = [p.tolist() for p in pts for _ in (0, 1)]
    ends = [(p + [0, 0, s * ENCLOSED_M]).tolist() for p in pts for s in (1, -1)]
    hits = sim.pb.rayTestBatch(starts, ends, collisionFilterMask=CAVE_GROUP)
    inside = np.array([h[0] in sim.caves for h in hits]).reshape(-1, 2).all(axis=1)
    n = len(pick)
    AUD["cells"] += n; AUD["cells_x"] += int((~inside[:n]).sum())
    if len(on_path):
        AUD["used_replans"] += 1; AUD["used"] += len(on_path); AUD["used_x"] += int((~inside[n:]).sum())
        print(f"AUDIT t {obs_pos is not None and sim.t:.1f} pos {np.round(obs_pos, 1)} extra {len(cells)} (x {int((~inside[:n]).sum())}/{n}) "
              f"path pts in extra {len(on_path)} (x {int((~inside[n:]).sum())})", flush=True)
    for p in pts[:n][~inside[:n]][:3]:
        AUD["worst"].append(np.round(p, 1).tolist())

'''
key = "class Probe(team1.Agent):"
assert src.count(key) == 1
src = src.replace(key, hook + key, 1)
k2 = "    def step(self, obs):\n"
assert src.count(k2) == 1
i = src.index(k2) + len(k2)
# audit right after the agent's own step (plan() runs inside it)
j = src.index("cmd = super().step(obs)", i)
line_end = src.index("\n", j) + 1
indent = src[j - 8:j] if src[j - 8:j].strip() == "" else "        "
src = src[:line_end] + indent + "audit(self, REC.get('pos', obs.pos))\n" + src[line_end:]
k3 = 'print("saved", out,'
assert src.count(k3) == 1
src = src.replace(k3, 'print("LAT audit", json.dumps({k: v for k, v in AUD.items() if k != "worst"}), "out-of-course cells e.g.", AUD["worst"][:10], flush=True)\n' + k3, 1)
Path(sys.argv[2]).write_text(src, encoding="utf-8")
print("wrote", sys.argv[2])

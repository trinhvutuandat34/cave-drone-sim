"""LAT audit build of telem.py: every replan, the cells LAT_R adds to the course are checked with the
referee's rays (sim.py check_course: rock within ENCLOSED_M straight up and down); AUDIT lines when the path
uses one, a summary at the end.

Fly one rescue lap and log controller telemetry per agent tick (harness side: truth is read here only).

python telem.py <repo> <seed> <out.npz> [target_error] [NAME=VALUE ...]

NAME=VALUE sets a module constant of agents.team1 (RESCUE_LOOK=3.0); KP=/KD= set the path PID gains.
Records (npz "meta", first log line) the md5 of the agent files, whether cavesim matches origin/main, and every
module constant after the overrides. Roof columns: up_patch/up_mem/up_map rebuild the agent's roof estimate from
its parts (rep_ok = 1 when their minimum equals the agent's roof_gap), sup_* describe the LiDAR patch that set
up_patch, roof_true is a truth ray straight up, ov_* the map column 4 m over us. event bits: 1 ROOF_BLOCK,
2 ROOF_GUARD, 4 blacklisted for no progress, 8 spent region.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

repo, seed, out = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
rest = sys.argv[4:]
err = float(rest.pop(0)) if rest and "=" not in rest[0] else 0.0
sys.path.insert(0, str(repo))
from cavesim.sim import Simulator            # noqa: E402
from cavesim.config import SimConfig         # noqa: E402
from scipy.spatial import cKDTree            # noqa: E402
import agents.team1 as team1                 # noqa: E402

GAINS = {}
for a in rest:
    k, v = a.split("=")
    if k in ("KP", "KD"):
        GAINS[k.lower()] = float(v)
    elif k == "T_END":                       # stop early (s), recorded in meta overrides
        __import__("os").environ[k] = v
    else:
        assert hasattr(team1, k), k
        setattr(team1, k, eval(v))
    print("set", k, v, flush=True)

FILES = ["agents/team1.py", "agents/team1_slam.py", "agents/flight_control.py"]
META = {"seed": seed, "target_error": err, "repo": str(repo), "overrides": rest,
        "md5": {f: hashlib.md5((repo / f).read_bytes()).hexdigest() for f in FILES if (repo / f).exists()},
        "sha256_lf": {f: hashlib.sha256((repo / f).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for f in FILES if (repo / f).exists()},
        "cavesim_stock": subprocess.run(["git", "-C", str(repo), "diff", "--quiet", "origin/main", "--", "cavesim"]).returncode == 0,
        "settings": {k: getattr(team1, k) for k in dir(team1) if k.isupper() and isinstance(getattr(team1, k), (bool, int, float, tuple))}}
print("meta", json.dumps(META, default=str), flush=True)

REC = {}
COLS = ["t", "phase", "survivor", "has_path", "path_id", "x", "y", "z", "vx", "vy", "vz", "cx", "cy", "cz",
        "ax", "ay", "az", "xte", "px", "py", "pz", "corr_yaw", "corr_x", "corr_y", "rd", "tx", "ty", "tz",
        "tvx", "tvy", "tvz", "clear", "hit", "rock", "side", "gx", "gy", "gz"]
EXTRA = ["ox", "oy", "oz", "roof_gap", "roof_true", "up_patch", "up_mem", "up_map", "rep_ok", "sup_n", "sup_h", "sup_dz",
         "sup_nz", "ov_unknown", "ov_assumed", "ov_free", "climb", "lean", "v_follow_z", "n_black", "n_roofs", "n_spent",
         "event", "kept", "clustered", "searching", "goal_assumed", "br_rock", "br_unk"]
COLS += EXTRA
PHASES = ["approach", "outbound", "search", "return", "hold", "descend", "landed"]
LOG = []


def polyline_dist(p, P):
    if len(P) < 2:
        return np.linalg.norm(p - P[0]) if len(P) else np.nan
    a, b = P[:-1], P[1:]
    ab = b - a
    s = np.clip(((p - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-9), 0, 1)
    return float(np.linalg.norm(a + s[:, None] * ab - p, axis=1).min())


def roof_patch(obs):
    """Copy of the LiDAR part of TeamAgent.climb_cap: (roof estimate, patch count, horizontal offset, height,
    |normal z| of the patch that set it). Checked against the agent every tick through rep_ok."""
    p = obs.lidar @ team1.body_rotation(obs.roll, obs.pitch, obs.yaw).T
    m = (p[:, 2] > 0.2) & (np.hypot(p[:, 0], p[:, 1]) < 2.0 * p[:, 2])
    if not (len(p) >= 8 and m.any()):
        return (float(p[m, 2].min()) if m.any() else np.inf), int(m.sum()), np.nan, np.nan, np.nan
    d, nb = cKDTree(p).query(p[m], k=64, distance_upper_bound=0.9)
    w = np.isfinite(d)[:, :, None].astype(float)
    q = p[np.minimum(nb, len(p) - 1)]
    n = w.sum(1)
    mu = (w * q).sum(1) / n
    q = (q - mu[:, None]) * w
    ev, axes = np.linalg.eigh(np.einsum("nki,nkj->nij", q, q))
    normals = axes[:, :, 0]
    ceiling = (n[:, 0] >= 6) & (ev[:, 0] < 0.2 * ev[:, 1]) & (ev[:, 1] > 0.1 * ev[:, 2]) & (np.abs(normals[:, 2]) > 0.6)
    projected = np.einsum("ij,ij->i", normals, mu) / np.where(np.abs(normals[:, 2]) > 1e-6, normals[:, 2], np.inf)
    projected = np.maximum(projected, mu[:, 2] - 0.3)
    ceiling &= projected > 0.15
    if not ceiling.any():
        return np.inf, 0, np.nan, np.nan, np.nan
    j = np.flatnonzero(ceiling)[np.argmin(projected[ceiling])]
    return float(projected[j]), int(ceiling.sum()), float(np.hypot(*mu[j, :2])), float(mu[j, 2]), float(abs(normals[j, 2]))


def ray_cells(ag, p, u, r_max=3.0):
    """First distance along the cone around u (centre + 8 rays at 20 deg) to a known-rock cell / an unknown cell."""
    a = np.cross(u, [0, 0, 1.0]) if abs(u[2]) < 0.95 else np.cross(u, [1.0, 0, 0])
    a /= np.linalg.norm(a)
    b = np.cross(u, a)
    dirs = [u] + [np.cos(np.radians(20)) * u + np.sin(np.radians(20)) * (np.cos(k) * a + np.sin(k) * b)
                  for k in np.linspace(0, 2 * np.pi, 8, endpoint=False)]
    r = np.arange(0.5, r_max + 1e-9, 0.25)
    rock = unk = np.inf
    for w in dirs:
        c = ag.cell(p + r[:, None] * w)
        ins = ag.inside(c)
        for j in range(len(r)):
            if not ins[j]:
                unk = min(unk, r[j]); break
            kn = ag.known[tuple(c[j])]
            if kn and ag.L[tuple(c[j])] > 0:
                rock = min(rock, r[j]); break
            if not kn:
                unk = min(unk, r[j])
    return rock, unk



# ---- LAT audit: plan() with two lines added that keep the cells LAT_R added
import inspect, textwrap                                       # noqa: E402
from cavesim.sim import CAVE_GROUP, ENCLOSED_M                 # noqa: E402
_src = textwrap.dedent(inspect.getsource(team1.TeamAgent.plan)).split("\n")
for _key, _add, _before in (("if LAT_R > 0:", "_c0 = course.copy()", True),
                            ("self.course_lo, self.course_mask = lo,", "self._lat = dict(lo=lo, extra=course & ~_c0) if LAT_R > 0 else None", True)):
    _hit = [i for i, s in enumerate(_src) if s.strip().startswith(_key)]
    assert len(_hit) == 1, _key
    _i = _hit[0]
    _src.insert(_i, _src[_i][:len(_src[_i]) - len(_src[_i].lstrip())] + _add)
_ns = dict(vars(team1))
exec("\n".join(_src), _ns)
team1.TeamAgent.plan = _ns["plan"]
AUD = dict(replans=0, cells=0, cells_x=0, cells_x_air=0, used=0, used_x=0, used_x_air=0, used_rock=0, used_replans=0, worst=[])
# Truth air: the map's flyable voxels (cavesim/flyable.py: >= 0.3 m from every triangle, on course, reached from the
# base). A failing cell outside them is rock the map holds free, not air off the course.
from cavesim.flyable import keys_of                            # noqa: E402
_FLY = np.sort(np.load(repo / "maps" / "rescue_easy" / "flyable_30cm.npz")["keys"])


def is_air(pts):
    k = keys_of(np.floor(np.asarray(pts) / 0.5).astype(np.int64))
    i = np.clip(np.searchsorted(_FLY, k), 0, len(_FLY) - 1)
    return _FLY[i] == k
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
    air = is_air(pts)
    AUD["cells"] += n; AUD["cells_x"] += int((~inside[:n]).sum()); AUD["cells_x_air"] += int((~inside[:n] & air[:n]).sum())
    if len(on_path):
        AUD["used_replans"] += 1; AUD["used"] += len(on_path); AUD["used_x"] += int((~inside[n:]).sum())
        AUD["used_x_air"] += int((~inside[n:] & air[n:]).sum()); AUD["used_rock"] += int((~air[n:]).sum())
        print(f"AUDIT t {obs_pos is not None and sim.t:.1f} pos {np.round(obs_pos, 1)} extra {len(cells)} (x {int((~inside[:n]).sum())}/{n}) "
              f"path pts in extra {len(on_path)} (x {int((~inside[n:]).sum())})", flush=True)
    bad = np.flatnonzero(~inside[n:])
    if len(bad):   # diagnostic build: where the failing path points are (truth and estimate frames) and the route
        print('PATHX t %.1f truth_pos %s shift %s' % (sim.t, np.round(d.last_truth['pos'], 2).tolist(), np.round(shift, 2).tolist()), flush=True)
        for j in bad:
            i = on_path[j]
            print('PATHX  pt %d/%d truth %s est %s' % (i, len(ag.path), np.round(pts[n + j], 2).tolist(), np.round(ag.path[i], 2).tolist()), flush=True)
        print('PATHX  route_truth', np.round(np.array(ag.path) + shift, 1).tolist(), flush=True)
    for p in pts[:n][~inside[:n] & air[:n]][:3]:
        AUD["worst"].append(np.round(p, 1).tolist())

class Probe(team1.Agent):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        for g, v in GAINS.items():
            setattr(self.flight, g, v)
        upd = self.flight.update

        def update(e, vel, dt):
            v = upd(e, vel, dt)
            REC["aim"], REC["pid"] = REC["pos"] + e, v
            return v
        self.flight.update = update
        self.path_obj, self.path_n = None, 0

    def correct(self, obs):
        o = super().correct(obs)
        REC["pos"], REC["vel"] = o.pos.copy(), o.vel.copy()
        return o

    def climb_cap(self, obs):
        up_patch, *sup = roof_patch(obs)
        cap = super().climb_cap(obs)
        up_mem = up_map = np.inf
        if team1.ROOF_MEM > 0:
            R = self.roofs_seen
            z = np.sort(R[np.hypot(R[:, 0] - obs.pos[0], R[:, 1] - obs.pos[1]) < 1.0, 2])
            up_mem = z[1] - obs.pos[2] if len(z) >= 2 else np.inf
        c = self.cell(obs.pos)
        ov = [np.nan] * 3
        if self.inside(c):
            col = slice(c[2] + 1, c[2] + 9)
            kn, occ, asm = self.known[c[0], c[1], col], self.L[c[0], c[1], col] > 0, self.assumed[c[0], c[1], col]
            rock = np.flatnonzero(kn & occ)
            if len(rock):
                up_map = self.origin[2] + (c[2] + 1 + rock[0]) * team1.RES - obs.pos[2]
            ov = [(~kn).sum() * team1.RES, (kn & asm).sum() * team1.RES, (kn & ~occ & ~asm).sum() * team1.RES]
        est = min(up_patch, up_mem, up_map)
        REC.update(roof_gap=self.roof_gap, up_patch=up_patch, up_mem=up_mem, up_map=up_map,
                   rep_ok=float(est == self.roof_gap or np.isclose(est, self.roof_gap)),
                   sup_n=sup[0], sup_h=sup[1], sup_dz=sup[2], sup_nz=sup[3], ov_unknown=ov[0], ov_assumed=ov[1],
                   ov_free=ov[2], climb=cap, lean=self.lean)
        return cap

    def side_cap(self, obs):
        REC["side"] = super().side_cap(obs)
        return REC["side"]

    def follow(self, obs, v_cap=team1.V_MAX):
        v = super().follow(obs, v_cap)
        REC["v_follow_z"] = v[2]
        P = np.array(self.path[max(self.path_i - 2, 0):self.path_i + 15])
        REC["xte"] = polyline_dist(REC["pos"], P)
        return v

    def step(self, obs):
        REC.clear()
        REC.update(ox=obs.pos[0], oy=obs.pos[1], oz=obs.pos[2])
        n0 = len(self.blacklist), len(self.roofs), len(self.spent_regions)
        cmd = super().step(obs)
        audit(self, REC.get('pos', obs.pos))
        n1 = len(self.blacklist), len(self.roofs), len(self.spent_regions)
        ev = 0
        if n1[1] > n0[1]:
            ev |= 1 if self.roofs[-1][3] == 2.0 else 2
        elif n1[0] > n0[0]:
            ev |= 4
        if n1[2] > n0[2]:
            ev |= 8
        if "vel" in REC and np.linalg.norm(REC["vel"]) > 0.3:
            REC["br_rock"], REC["br_unk"] = ray_cells(self, REC["pos"], REC["vel"] / np.linalg.norm(REC["vel"]))
        tc = self.cell(self.target) if self.target is not None else None
        REC.update(n_black=n1[0], n_roofs=n1[1], n_spent=n1[2], event=ev, kept=self.stats.get("kept", np.nan),
                   clustered=self.stats.get("clustered", np.nan), searching=float(self.searching),
                   goal_assumed=float(self.inside(tc) and self.assumed[tuple(tc)]) if tc is not None else np.nan)
        if self.path is not self.path_obj:
            self.path_obj, self.path_n = self.path, self.path_n + 1
        phase = ("landed" if obs.landed else "approach" if self.enter_i < len(self.approach)
                 else "search" if self.mode == "explore" and self.searching
                 else "outbound" if self.mode == "explore" else self.mode)
        d = sim.drones[0]
        tv = np.asarray(sim.pb.getBaseVelocity(d.body)[0])
        tp = np.asarray(d.last_truth["pos"])
        ray = sim.pb.rayTest((tp + [0, 0, 0.15]).tolist(), (tp + [0, 0, 15.0]).tolist())[0]
        REC["roof_true"] = 0.15 + 14.85 * ray[2] if ray[0] >= 0 and ray[0] != d.body else np.inf
        c = team1.rot_z(self.corr[0]) @ (cmd.vel if cmd.vel is not None else np.zeros(3))
        nan3 = [np.nan] * 3
        rock = np.linalg.norm(obs.lidar, axis=1).min() if len(obs.lidar) else np.inf
        LOG.append((obs.t, PHASES.index(phase), self.mode == "explore" and any(x.type == "survivor" for x in obs.detections),
                    bool(self.path), self.path_n, *REC.get("pos", nan3), *REC.get("vel", nan3), *c, *REC.get("aim", nan3),
                    REC.get("xte", np.nan), *REC.get("pid", nan3), self.corr[0], *self.corr[1][:2], obs.range_down,
                    *d.last_truth["pos"], *tv, d.clearance, 0.0, rock, REC.get("side", np.nan),
                    *(self.target if self.mode == "explore" and self.target is not None else nan3),
                    *[REC.get(k, np.nan) for k in EXTRA]))
        return cmd


T_END = float(__import__("os").environ.get("T_END", "inf"))    # smoke tests stop early
sim = Simulator(repo / "maps" / "rescue_easy", 1, Probe, lidar="lite", seed=seed, cfg=SimConfig(target_error_m=err))
hits = 0
while True:
    running = sim.step()
    d = sim.drones[0]
    if len(d.hits) > hits and LOG:
        row = list(LOG[-1])
        row[COLS.index("hit")] = max(d.hits[hits:])
        LOG[-1] = tuple(row)
        hits = len(d.hits)
    if sim.tick % 3000 == 0:
        print(round(sim.t), d.status, flush=True)
    if not running or d.status == "landed" or sim.t >= T_END:
        break
score = sim.score()
np.savez(out, log=np.array(LOG, float), cols=np.array(COLS), phases=np.array(PHASES), score=np.array(repr(score)), meta=np.array(json.dumps(META, default=str)))
print("LAT audit", json.dumps({k: v for k, v in AUD.items() if k != "worst"}), "out-of-course cells e.g.", AUD["worst"][:10], flush=True)
print("saved", out, len(LOG), "ticks", score, flush=True)
sim.close()

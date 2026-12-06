"""Pose-graph LiDAR SLAM for the team1 agent, from `obs` alone.

Odometry (`obs.pos`, `obs.yaw`) drifts, mostly in heading: a degree or two of yaw error swings every
later metre sideways (2-10 m by the survivor). This module keeps a graph of keyframes, one every 2 m
flown or 3 s. Each holds the LiDAR returns gathered since the one before (deskewed, in its own frame,
with surface normals). Edges come from three sources:

- odometry between consecutive keyframes, weighted by how far and how much we turned;
- scan matching of each keyframe against the 1, 2, 4 and 8 before it (SEQ): the rock itself measures the turn between
  them, so heading no longer walks with odometry's turning noise;
- loop closures: a keyframe that matches one from more than 30 s earlier (the way back over the way
  out, searching around the same chamber) or the takeoff scans near home. Caves repeat themselves, so a
  closure counts only when the next keyframe's match agrees with it, and one the optimised graph
  cannot explain is dropped again.

Gauss-Newton over x, y, z and yaw of every keyframe (roll and pitch come from the attitude estimate,
which does not drift) gives the trajectory; the first keyframe, taken in the first seconds while
odometry is still exact, is held fixed. `corr()` turns the newest keyframe into the correction the
agent applies to odometry: world ~= rot_z(yaw) @ odom + t.

    python -m agents.team1_slam        # self-test: scan matching and graph optimisation on synthetic data
"""
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree

from cavesim.api import body_rotation

ANCHOR_S = 5.0            # s of takeoff scans (odometry still exact): the first, fixed keyframe
KEY_DIST = 2.0            # m flown between keyframes...
KEY_T = 3.0               # ...or s, so hovering and spinning still get matched
VOXEL = 0.2               # m, keyframe cloud resolution (reference side)
SRC_VOXEL = 0.35          # m, the matched side: fewer points, same geometry
MAX_RANGE = 30.0          # m; past 15 m returns get sparse and 5 cm noisy
# s added to each beam's time stamp before deskewing. Matches turned 0.2% too far per radian without it
# (seeds 2 and 7, against truth offline); +5 ms took that to zero on both.
LIDAR_DT = 0.005
SEQ = (1, 2, 4, 8)        # keyframes back each new one is matched against: far ones tie heading over more metres
LOOP_R = 8.0              # m between keyframes worth trying as a loop closure
HOME_R = 25.0             # m from the takeoff keyframe within which we match against it
LOOP_AGE = 30.0           # s; younger keyframes are already tied in by odometry and scan matching
ICP_EFF = 80.0            # independent returns per match: neighbours' errors are correlated. Claims ~4.5 mrad
                          # of yaw per match against 3.1-3.6 measured; edges sharing a keyframe share its errors
COV_FLOOR = np.array([0.03, 0.03, 0.03, 0.002]) ** 2   # m, m, m, rad: no match is better than this
# Odometry edge variance: (per edge, per metre flown, per second) for position; (per edge, per
# second, per radian turned) for yaw.
VAR_P = (1e-4, 4e-4, 5e-4)
VAR_Y = (1e-6, 1e-6, 1e-5)


def rot_z(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def compose(a, d):
    """Pose a (x, y, z, yaw) followed by d, given in a's frame."""
    return np.r_[a[:3] + rot_z(a[3]) @ d[:3], wrap(a[3] + d[3])]


def between(a, b):
    """Pose b in a's frame."""
    return np.r_[rot_z(a[3]).T @ (b[:3] - a[:3]), wrap(b[3] - a[3])]


def voxel(p, size):
    """Mean point per occupied voxel."""
    _, inv, n = np.unique(np.floor(p / size).astype(np.int64), axis=0, return_inverse=True, return_counts=True)
    inv = inv.ravel()
    return np.stack([np.bincount(inv, p[:, k]) for k in range(3)], 1) / n[:, None]


class Scan:
    """A keyframe's returns in its own frame: reference points with normals, and a sparser copy to match."""

    def __init__(self, pts):
        self.pts = voxel(pts, VOXEL)
        self.src = voxel(pts, SRC_VOXEL)
        self.tree = cKDTree(self.pts)
        k = min(10, len(self.pts))
        _, nb = self.tree.query(self.pts, k=k)
        q = self.pts[nb] - self.pts[nb].mean(1, keepdims=True)
        ev, vec = np.linalg.eigh(np.einsum("nki,nkj->nij", q, q))
        self.normals = vec[:, :, 0]
        # Flat patches pin a point to a plane; corners and loose rubble do not, so they count less.
        self.weight = np.where(ev[:, 0] < 0.05 * ev.sum(1), 1.0, 0.2)


class Match:
    def __init__(self, pose, cov, fitness, rmse):
        self.pose, self.cov, self.fitness, self.rmse = pose, cov, fitness, rmse


def match(src, ref, guess, wide=False):
    """Pose of src's frame in ref's frame (x, y, z, yaw) from point-to-plane ICP, starting at guess.
    wide: first point-to-point steps with gates from 6 m, for loop closures several metres off."""
    yaw, t = float(guess[3]), np.array(guess[:3], float)
    if wide:
        for gate in (6.0, 4.0, 3.0, 2.0, 1.5):
            d, j = ref.tree.query(src @ rot_z(yaw).T + t, distance_upper_bound=gate)
            ok = np.isfinite(d)
            if ok.sum() < 100:
                return None
            a, b = src[ok], ref.pts[j[ok]]
            ca, cb = a.mean(0), b.mean(0)
            H = (a[:, :2] - ca[:2]).T @ (b[:, :2] - cb[:2])
            yaw = np.arctan2(H[0, 1] - H[1, 0], H[0, 0] + H[1, 1])
            t = cb - rot_z(yaw) @ ca
    for gate in (1.0, 0.6, 0.4, 0.3, 0.3, 0.3, 0.3, 0.3):
        J, r, w, ok = _plane_terms(src, ref, yaw, t, gate)
        if ok.sum() < 100:
            return None
        Hm = J.T @ (w[:, None] * J)
        step = np.linalg.solve(Hm + 1e-6 * np.eye(4), -(J.T @ (w * r)))
        t, yaw = t + step[:3], yaw + step[3]
        if np.abs(step).max() < 1e-4:
            break
    J, r, w, ok = _plane_terms(src, ref, yaw, t, 0.3)
    if ok.sum() < 100:
        return None
    rmse = float(np.sqrt(np.mean(r ** 2)))
    # Covariance of the fit: residual variance over the information the planes give each axis. Directions
    # no wall faces (a smooth straight tunnel) get almost none, so odometry carries them.
    Hm = J.T @ (w[:, None] * J)
    ev, V = np.linalg.eigh(Hm)
    ev = np.maximum(ev, 1e-9 * ev.max() + 1e-12)
    cov = max(rmse, 0.02) ** 2 * (V / ev) @ V.T * (ok.sum() / ICP_EFF) + np.diag(COV_FLOOR)
    return Match(np.r_[t, wrap(yaw)], cov, float(ok.mean()), rmse)


def _plane_terms(src, ref, yaw, t, gate):
    c, s = np.cos(yaw), np.sin(yaw)
    moved = src @ rot_z(yaw).T + t
    d, j = ref.tree.query(moved, distance_upper_bound=gate)
    ok = np.isfinite(d)
    j = j[ok]
    n = ref.normals[j]
    r = np.einsum("ij,ij->i", n, moved[ok] - ref.pts[j])
    sp = src[ok]
    turn = np.c_[-s * sp[:, 0] - c * sp[:, 1], c * sp[:, 0] - s * sp[:, 1], np.zeros(len(sp))]   # d moved / d yaw
    J = np.c_[n, np.einsum("ij,ij->i", n, turn)]
    scale = max(gate / 3.0, 0.05)
    w = ref.weight[j] / (1.0 + (r / scale) ** 2)          # Cauchy: a few wrong neighbours don't pull
    return J, r, w, ok


class Graph:
    """Keyframe poses (x, y, z, yaw) and relative-pose edges (i, j, measured pose of j in i, information, robust)."""

    def __init__(self):
        self.x = np.zeros((0, 4))
        self.edges = []

    def residuals(self, edges=None):
        E = self.edges if edges is None else edges
        i = np.array([e[0] for e in E])
        j = np.array([e[1] for e in E])
        z = np.array([e[2] for e in E])
        xi, xj = self.x[i], self.x[j]
        c, s = np.cos(xi[:, 3]), np.sin(xi[:, 3])
        dp = xj[:, :3] - xi[:, :3]
        local = np.c_[c * dp[:, 0] + s * dp[:, 1], -s * dp[:, 0] + c * dp[:, 1], dp[:, 2]]
        e = np.c_[local - z[:, :3], wrap(xj[:, 3] - xi[:, 3] - z[:, 3])]
        return i, j, e, c, s, dp

    def chi2(self, edges=None):
        E = self.edges if edges is None else edges
        _, _, e, *_ = self.residuals(E)
        return np.einsum("ei,eij,ej->e", e, np.array([x[3] for x in E]), e)

    def optimize(self, iters=10):
        N, E = len(self.x), self.edges
        if N < 2 or not E:
            return
        om = np.array([e[3] for e in E])
        robust = np.array([e[4] for e in E])
        for _ in range(iters):
            i, j, e, c, s, dp = self.residuals()
            n = len(E)
            A = np.zeros((n, 4, 4))
            B = np.zeros((n, 4, 4))
            RT = np.zeros((n, 3, 3))
            RT[:, 0, 0], RT[:, 0, 1], RT[:, 1, 0], RT[:, 1, 1], RT[:, 2, 2] = c, s, -s, c, 1.0
            A[:, :3, :3], B[:, :3, :3] = -RT, RT
            A[:, 0, 3] = -s * dp[:, 0] + c * dp[:, 1]
            A[:, 1, 3] = -c * dp[:, 0] - s * dp[:, 1]
            A[:, 3, 3], B[:, 3, 3] = -1.0, 1.0
            chi2 = np.einsum("ei,eij,ej->e", e, om, e)
            W = om * np.where(robust, 1.0 / (1.0 + chi2 / 9.0), 1.0)[:, None, None]
            blocks, rows, cols = [], [], []
            k4 = np.arange(4)
            for P, Q, a, b in ((A, A, i, i), (A, B, i, j), (B, A, j, i), (B, B, j, j)):
                blocks.append(np.einsum("eki,ekl,elj->eij", P, W, Q))
                rows.append(np.broadcast_to((4 * a)[:, None, None] + k4[None, :, None], (n, 4, 4)))
                cols.append(np.broadcast_to((4 * b)[:, None, None] + k4[None, None, :], (n, 4, 4)))
            blocks.append(1e8 * np.eye(4)[None])            # the takeoff keyframe stays where it is
            rows.append(k4[None, :, None] + np.zeros((1, 4, 4), int))
            cols.append(k4[None, None, :] + np.zeros((1, 4, 4), int))
            H = sparse.coo_matrix((np.concatenate([b.ravel() for b in blocks]),
                                   (np.concatenate([r.ravel() for r in rows]), np.concatenate([q.ravel() for q in cols]))),
                                  shape=(4 * N, 4 * N)).tocsc()
            g = np.zeros(4 * N)
            np.add.at(g, (4 * i)[:, None] + k4, np.einsum("eki,ekl,el->ei", A, W, e))
            np.add.at(g, (4 * j)[:, None] + k4, np.einsum("eki,ekl,el->ei", B, W, e))
            dx = spsolve(H, -g).reshape(N, 4)
            self.x += dx
            self.x[:, 3] = wrap(self.x[:, 3])
            if np.abs(dx).max() < 1e-4:
                break


class Slam:
    def __init__(self, stride=4):
        self.stride = stride            # every n-th LiDAR return is plenty at 0.2-0.35 m resolution
        self.g = Graph()
        self.odom, self.scans, self.born, self.flown = [], [], [], []
        self.anchor, self.buf = [], []
        self.prev = None                # last odometry pose (x, y, z, yaw) and its time
        self.dist = self.turn = self.total = 0.0
        self.pending = None             # a loop closure waiting for the next keyframe to agree
        self.stats = {"keys": 0, "seq": 0, "loop": 0, "pending": 0, "dropped": 0}

    def points(self, obs, w):
        """This sweep's returns in the odometry frame. Each was fired up to 0.1 s before obs.t, from where
        we were then: move it back along our velocity and turn rate."""
        hit = np.isfinite(obs.lidar_ranges)
        p = np.asarray(obs.lidar)[::self.stride]
        lt = getattr(obs, "lidar_t", None)
        dt = (np.asarray(lt)[hit] - obs.t)[::self.stride] if lt is not None and len(lt) == len(hit) else np.zeros(len(p))
        dt = dt + LIDAR_DT
        r = np.linalg.norm(p, axis=1)
        keep = (r > 0.5) & (r < MAX_RANGE)
        p, dt = p[keep], dt[keep]
        v = p @ body_rotation(obs.roll, obs.pitch, obs.yaw).T
        a = w * dt
        ca, sa = np.cos(a), np.sin(a)
        v = np.c_[ca * v[:, 0] - sa * v[:, 1], sa * v[:, 0] + ca * v[:, 1], v[:, 2]]
        return v + obs.pos + dt[:, None] * np.asarray(obs.vel)

    def update(self, obs):
        """obs in the odometry frame. True when the keyframe poses changed (a keyframe was added)."""
        o = np.r_[obs.pos, obs.yaw]
        w = 0.0
        if self.prev is not None:
            step = float(np.linalg.norm(o[:3] - self.prev[0][:3]))
            dyaw = wrap(o[3] - self.prev[0][3])
            dt = obs.t - self.prev[1]
            self.dist += step
            self.total += step
            self.turn += abs(dyaw)
            w = dyaw / dt if dt > 0 else 0.0
        self.prev = (o, obs.t)
        pts = self.points(obs, w)
        if not self.odom:
            self.anchor.append(pts)
            if obs.t >= ANCHOR_S:
                self.add_key(o, np.vstack(self.anchor), obs.t)
                self.anchor = []
                return True
            return False
        self.buf.append(pts)
        if self.dist < KEY_DIST and obs.t - self.born[-1] < KEY_T:
            return False
        self.add_key(o, np.vstack(self.buf[-10:]), obs.t)
        return True

    def add_key(self, o, pts, t):
        scan = Scan((pts - o[:3]) @ rot_z(o[3]))        # into the keyframe's own frame
        j = len(self.odom)
        if j == 0:
            self.g.x = o[None].copy()
        else:
            i = j - 1
            rel = between(self.odom[i], o)
            dt = t - self.born[i]
            guess = compose(self.g.x[i], rel)
            self.g.x = np.vstack([self.g.x, guess])
            var = np.r_[[VAR_P[0] + VAR_P[1] * self.dist + VAR_P[2] * dt] * 3, VAR_Y[0] + VAR_Y[1] * dt + VAR_Y[2] * self.turn]
            self.g.edges.append((i, j, rel, np.diag(1.0 / var), False))
            for k in sorted({max(j - n, 0) for n in SEQ}, reverse=True):
                prior = between(self.g.x[k], guess)
                m = match(scan.src, self.scans[k], prior)
                # Odometry over a few metres is good to centimetres and a fraction of a degree; a match that
                # disagrees more slid along a featureless wall.
                if m and m.fitness >= 0.35 and m.rmse < 0.1 and np.linalg.norm(m.pose[:3] - prior[:3]) < 0.5 \
                        and abs(wrap(m.pose[3] - prior[3])) < 0.05:
                    self.g.edges.append((k, j, m.pose, np.linalg.inv(m.cov), False))
                    self.stats["seq"] += 1
        self.odom.append(o)
        self.scans.append(scan)
        self.born.append(t)
        self.flown.append(self.total)
        self.dist = self.turn = 0.0
        self.buf = []
        self.stats["keys"] += 1
        if j:
            self.close_loop(j)
            self.g.optimize()
            self.check_loops()

    def close_loop(self, j):
        x = self.g.x
        d = np.linalg.norm(x[:j, :3] - x[j, :3], axis=1)
        age = self.born[j] - np.array(self.born[:j])
        ok = (age > LOOP_AGE) & (d < LOOP_R) & (np.abs(x[:j, 2] - x[j, 2]) < 3.0)
        ok[0] = d[0] < HOME_R and j > 2
        for i in np.flatnonzero(ok)[np.argsort(d[ok])][:2]:
            prior = between(x[i], x[j])
            m = match(self.scans[j].src, self.scans[i], prior, wide=True)
            if not m or m.fitness < 0.5 or m.rmse > 0.1:
                continue
            fix = compose(x[i], m.pose)
            # Drift grows about 2% of the distance flown between the two; more than that is a wrong match.
            if abs(wrap(fix[3] - x[j, 3])) > 0.2 or np.linalg.norm(fix[:3] - x[j, :3]) > 2.0 + 0.05 * (self.flown[j] - self.flown[i]):
                continue
            edge = (int(i), j, m.pose, np.linalg.inv(m.cov), True)
            p = self.pending
            if p is not None and j - p[0] <= 3:
                # Agreement: the earlier closure's correction, applied to this keyframe, lands where this one does.
                (pj, pedge, pfix) = p
                dyaw = wrap(pfix[3] - x[pj, 3])
                there = rot_z(dyaw) @ (x[j, :3] - x[pj, :3]) + pfix[:3]
                if np.linalg.norm(there - fix[:3]) < 0.5 and abs(wrap(dyaw - (fix[3] - x[j, 3]))) < 0.03:
                    self.g.edges += [pedge, edge]
                    self.stats["loop"] += 2
                    self.pending = None
                    return
            self.pending = (j, edge, fix)
            self.stats["pending"] += 1
            return

    def check_loops(self):
        """Drop loop closures the optimised graph cannot explain, then optimise again without them."""
        loops = [k for k, e in enumerate(self.g.edges) if e[4]]
        if not loops:
            return
        bad = [k for k, c in zip(loops, self.g.chi2([self.g.edges[k] for k in loops])) if c > 30.0]
        if bad:
            self.g.edges = [e for k, e in enumerate(self.g.edges) if k not in set(bad)]
            self.stats["dropped"] += len(bad)
            self.g.optimize()

    def corr(self):
        """(yaw, t) with world ~= rot_z(yaw) @ odom + t, from the newest keyframe."""
        if not self.odom:
            return 0.0, np.zeros(3)
        x, o = self.g.x[-1], self.odom[-1]
        yaw = wrap(x[3] - o[3])
        return yaw, x[:3] - rot_z(yaw) @ o[:3]


def _selftest():
    rng = np.random.default_rng(0)
    # A bent tunnel with boulders: walls on two sides, floor, roof, and some rubble.
    u = rng.uniform(-12, 12, 6000)
    v = rng.uniform(-2, 2, 6000)
    wall = np.r_[np.c_[u[:2000], np.full(2000, 2.5) + 0.3 * np.sin(u[:2000]), v[:2000]],
                 np.c_[u[2000:4000], np.full(2000, -2.5) + 0.2 * np.cos(0.7 * u[2000:4000]), v[2000:4000]],
                 np.c_[u[4000:5000], v[4000:5000], np.full(1000, -2.0)],
                 np.c_[u[5000:], v[5000:], np.full(1000, 2.0) + 0.2 * np.sin(u[5000:])],
                 rng.normal([4, 1, -1], 0.4, (300, 3)), rng.normal([-6, -1, 0], 0.5, (300, 3))]
    ref = Scan(wall + rng.normal(0, 0.01, wall.shape))
    truth = np.array([0.4, -0.2, 0.1, 0.06])
    moved = (wall - truth[:3]) @ rot_z(truth[3])        # the same rock seen from pose `truth`
    m = match(Scan(moved + rng.normal(0, 0.01, moved.shape)).src, ref, np.zeros(4))
    assert m and np.abs(m.pose - truth).max() < 0.03, m and m.pose
    m = match(Scan(moved).src, ref, truth + [1.5, 1.0, 0.0, -0.1], wide=True)
    assert m and np.abs(m.pose - truth).max() < 0.05, m and m.pose

    # A square loop whose odometry turns 3 deg too far at each corner; one loop closure fixes it.
    g = Graph()
    true = np.array([[0, 0, 0, 0], [10, 0, 0, np.pi / 2], [10, 10, 0, np.pi], [0, 10, 0, -np.pi / 2], [0, 0, 0, 0]], float)
    est = [true[0]]
    for a, b in zip(true, true[1:]):
        step = between(a, b) + [0, 0, 0, np.radians(3)]
        est.append(compose(est[-1], step))
        g.edges.append((len(est) - 2, len(est) - 1, step, np.diag([100, 100, 100, 400.0]), False))
    g.x = np.array(est)
    g.edges.append((0, 4, np.zeros(4), np.diag([1e4] * 4), True))
    before = np.linalg.norm(g.x[4, :3])
    g.optimize()
    assert before > 1.0 and np.linalg.norm(g.x[4, :3]) < 0.1 and np.abs(g.x[0] - true[0]).max() < 1e-6, g.x
    print("slam self-test ok")


if __name__ == "__main__":
    _selftest()

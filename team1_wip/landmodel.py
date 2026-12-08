"""Monte Carlo of the last half metre of team1's landing, built from the stock sim's own pieces (cavesim/onboard.py
VelocityController: PI 3/s + 1/s^2 in a 0.3 m/s band, tilt 25 deg, +-4 m/s^2 z; cavesim/sim.py: ground effect
0.15 g (1 - gap/0.6)^2, OU gusts tau 0.5 s, std 0.25 + 1.5 near^2, landing mode = setpoint (0, 0, -0.5), landed on a
contact under 0.6 m/s, else a hit from 0.3 m/s; rangefinder from the centre, blank under 0.1 m, noise 0.03).
On the floor the disc cannot tilt, so it has no sideways authority: gusts slide it (the telemetry's puck slides),
against drag and an assumed 0.5 m/s^2 of friction. Not modelled: walls, attitude dynamics beyond a 0.05 s lag.
"push" is the second fix: gap from odometry height minus a floor estimate (bias 0.01, noise 0.004), ground effect fed
forward, hold height under 0.2 m while sideways speed >= vgate, else sink at `push`; hand over when the gap is under
`push` x lead seconds (or the rangefinder blanks, or `wait` s under 0.3 m).   python landmodel.py [runs]"""
import sys
import numpy as np

G, DT, HALF = 9.81, 0.005, 0.09
A_XY = G * np.tan(np.radians(25))
LAG_XY = 0.05                                    # s, attitude + motor lag of sideways thrust
BIAS_SD = 0.01                                   # m, error of the floor height estimate


def ge(gap):
    return 0.15 * G * max(0.0, 1 - max(gap, 0.0) / 0.6) ** 2


def run(rule, rng, push=0.3, lead=0.15, vgate=0.3, wait=5.0, damp=0.5, cap=0.5):
    p = np.array([rng.normal(0, 0.1), rng.normal(0, 0.1), 0.51])     # x, y, floor gap; start 0.6 m centre height
    v = np.array([*rng.normal(0, 0.15, 2), -0.2])
    gust, integ, acc = rng.normal(0, 1, 3), np.zeros(3), np.zeros(3)
    bias = rng.normal(0, BIAS_SD)
    status, low_t, cmd, hits, t, first, touching = "flying", None, np.zeros(3), [], 0.0, None, False
    while t < 20.0:
        if round(t / DT) % 20 == 0 and status == "flying":                # agent at 10 Hz
            r = p[2] + HALF
            fd = r + rng.normal(0, 0.03) if r >= 0.1 else 0.0
            gap = p[2] + bias + rng.normal(0, 0.004)
            ov = v + rng.normal(0, 0.03, 3)
            vxy = np.hypot(*ov[:2])
            if fd < 0.3:
                low_t = t if low_t is None else low_t
                if rule == "push":
                    if gap < push * lead or fd == 0.0 or t - low_t > wait:
                        status = "landing"
                elif rule == "touch":
                    if fd == 0.0 or t - low_t > 5.0:
                        status = "landing"
                elif vxy < 0.25 or fd == 0.0 or t - low_t > 2.0:
                    status = "landing"
            if status == "flying":
                vz = -0.25 if fd >= 0.3 else -0.2
                if rule == "push" and gap < 0.2:
                    vz = -push if vxy < vgate else 0.0
                vz += 1.5 * (vz - ov[2])
                if rule == "push":
                    vz -= ge(gap) / 3.0
                xy = -damp * ov[:2]
                if fd >= 0.3 or rule == "touch":
                    pull = -0.5 * p[:2]
                    xy = xy + pull * min(1.0, 0.25 / max(np.linalg.norm(pull), 1e-9))
                xy = xy * min(1.0, (cap if fd < 0.3 else 0.5) / max(np.linalg.norm(xy), 1e-6))
                cmd = np.array([*xy, np.clip(vz, -1.5, 1.5)])
        sp = np.array([0.0, 0.0, -0.5]) if status == "landing" else cmd
        e = sp - v
        a = 3.0 * e + integ
        sat = np.hypot(*a[:2]) > A_XY or abs(a[2]) > 4.0
        a[:2] *= min(1.0, A_XY / max(np.hypot(*a[:2]), 1e-9))
        a[2] = np.clip(a[2], -4.0, 4.0)
        if not sat:
            integ = np.clip(integ + e * (np.abs(e) < 0.3) * DT, -2.0, 2.0)
        acc += (a - acc) * DT / np.array([LAG_XY, LAG_XY, 0.03])
        phi = np.exp(-DT / 0.5)
        gust = phi * gust + np.sqrt(1 - phi ** 2) * rng.normal(0, 1, 3)
        near = np.clip(1 - max(p[2], 0.0) / 1.2, 0, 1)
        aero = (0.25 + 1.5 * near ** 2) * gust
        aero[2] += ge(p[2])
        f = acc + aero - 0.15 * v
        if touching:                                    # on the floor: no tilt, so no sideways control
            f[:2] = aero[:2] - 0.15 * v[:2]
            s = np.hypot(*v[:2])
            if s > 1e-3:
                f[:2] -= min(0.5, s / DT) * v[:2] / s
        v_before = v.copy()
        v = v + DT * f
        p = p + DT * v
        t += DT
        if p[2] <= 0.0:                                 # floor contact
            if status == "landing" and np.linalg.norm(v_before) < 0.6:
                first = True if first is None else first
                return dict(dist=np.hypot(*p[:2]), t=t, hits=hits, ok=True, first=first)
            first = False if first is None else first
            if -v_before[2] >= 0.3 and not touching:
                hits.append(-v_before[2])
            touching = True
            p[2], v[2] = 0.0, max(-0.3 * v[2], 0.0)
        else:
            touching = False
    return dict(dist=np.hypot(*p[:2]), t=t, hits=hits, ok=False, first=False)


n = int(sys.argv[1]) if len(sys.argv) > 1 else 300
for rule, kw in [("old", {}), ("touch", {}), ("push", {}), ("push", dict(push=0.4)), ("push", dict(push=0.2)),
                 ("push", dict(lead=0.25)), ("push", dict(lead=0.08)), ("push", dict(vgate=0.4)),
                 ("push", dict(damp=1.0))]:
    rng = np.random.default_rng(1)
    R = [run(rule, rng, **kw) for _ in range(n)]
    d = np.array([r["dist"] for r in R])
    print(f"{rule:5s} {str(kw):17s} first-contact landing {np.mean([r['first'] for r in R]):.2f} | dist median"
          f" {np.median(d):.2f} p90 {np.percentile(d, 90):.2f} >1.0 {np.mean(d > 1.0):.3f} >1.5 {np.mean(d > 1.5):.3f}"
          f" | time {np.median([r['t'] for r in R]):.1f} s | hits/landing {np.mean([len(r['hits']) for r in R]):.2f}")

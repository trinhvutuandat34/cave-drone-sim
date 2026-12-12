# 1-D vertical velocity loop under floor gusts: onboard PI (KP 3, KI 1 within 0.3 m/s, |a|<=4), motor lag 0.03 s,
# agent at 10 Hz commanding vd + K (vd - v_meas), v_meas = v + N(0, 0.03). Gust: Gauss-Markov 1.75 m/s^2, tau 0.5 s.
import numpy as np
def run(K, seed=0, T=2000.0, dt=1/240, vd=-0.2):
    rng = np.random.default_rng(seed)
    phi = np.exp(-dt / 0.5); g = 0.0; v = vd; i = 0.0; f = 0.0; cmd = vd; out = []
    n_agent = int(round(0.1 / dt))
    for k in range(int(T / dt)):
        if k % n_agent == 0:
            cmd = vd + K * (vd - (v + rng.normal(0, 0.03)))
            cmd = float(np.clip(cmd, -1.5, 1.5))
        e = cmd - v
        a_cmd = np.clip(3.0 * e + i, -4, 4)
        if abs(e) < 0.3 and abs(3.0 * e + i) < 4:
            i = np.clip(i + 1.0 * e * dt, -2, 2)
        f += (a_cmd - f) * min(1.0, dt / 0.03)
        g = phi * g + np.sqrt(1 - phi ** 2) * rng.normal()
        v += (f + 1.75 * g) * dt
        out.append(v)
    out = np.array(out[int(5 / dt):])
    return np.std(out - vd), np.mean(out < -0.5), np.mean(out < -0.6)
for K in (0.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0):
    s, p5, p6 = run(K)
    print(f"K {K:3.1f}: vz err std {s:.3f}  P(vz<-0.5) {p5:.3f}  P(vz<-0.6) {p6:.3f}")

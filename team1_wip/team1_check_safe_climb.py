"""Self-check of team1_trials.SAFE_CLIMB (climb_cap only, no simulator): python team1_wip/team1_check_safe_climb.py"""
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here.parent), str(here)]
import team1_trials as T  # noqa: E402


def agent():
    a = T.TeamAgent.__new__(T.TeamAgent)
    a.origin, a.shape = np.array([-10.0, -10.0, -10.0]), (40, 40, 40)
    a.known, a.L = np.zeros(a.shape, bool), np.zeros(a.shape, np.int8)
    a.roofs_seen, a.roof_hold = np.zeros((0, 4)), None
    return a


def obs(z, roof=None, x=0.0):
    """Side walls 3 m out (low returns only); a flat ceiling patch `roof` m over us if given."""
    az = np.linspace(0, 2 * np.pi, 64, endpoint=False)
    pts = [np.c_[3 * np.cos(az), 3 * np.sin(az), np.zeros(64)]]
    if roof is not None:
        g = np.stack(np.meshgrid(np.linspace(-0.6, 0.6, 7), np.linspace(-0.6, 0.6, 7)), -1).reshape(-1, 2)
        pts.append(np.c_[g, np.full(len(g), roof)])
    return SimpleNamespace(lidar=np.vstack(pts), roll=0.0, pitch=0.0, yaw=0.0, pos=np.array([x, 0.0, z]), t=0.0)


def run(switch):
    T.SAFE_CLIMB = switch
    a = agent()
    caps = [a.climb_cap(obs(0.0, roof=1.3))]                  # roof seen 1.3 m up
    gaps = [a.roof_gap]
    for k in range(1, 10):                                    # then it drops out while we climb 0.05 m a tick
        caps.append(a.climb_cap(obs(0.05 * k)))
        gaps.append(a.roof_gap)
    return np.array(caps), np.array(gaps)


caps, gaps = run(False)
assert np.isclose(gaps[0], 1.3, atol=0.02) and np.isinf(gaps[1:]).all() and (caps[1:] == 1.5).all(), (caps, gaps)
caps, gaps = run(True)
assert np.allclose(gaps[1:9], 1.3 - 0.05 * np.arange(1, 9), atol=0.02), gaps     # held 8 ticks, lowered by our climb
assert (caps[:9] < 0.45).all() and np.isinf(gaps[9]) and caps[9] == 1.5, (caps, gaps)   # then released
T.SAFE_CLIMB = True
a = agent()
a.climb_cap(obs(0.0, roof=2.0))
assert a.roof_hold is None and a.climb_cap(obs(0.0)) == 1.5        # 2 m readings (mostly shaft walls) are not held
a.climb_cap(obs(0.0, roof=1.3))
assert np.isinf((a.climb_cap(obs(0.0, x=1.2)), a.roof_gap)[1])     # moved out from under it: released
# Lag-aware braking: full 1.5 m/s from ~2.9 m, 0 at the 1.2 m the old cap stops at, never above the old cap.
for up, want in ((3.0, 1.5), (2.7, 1.41), (2.0, 1.0), (1.5, 0.62), (1.2, 0.0)):
    a = agent()
    got = a.climb_cap(obs(0.0, roof=up))
    assert abs(got - want) < 0.03, (up, got, want)
print("SAFE_CLIMB checks passed")

import numpy as np

from agents.team1_pid import PID


def test_pid_terms():
    e = np.array([2.0, -1.0, 0.5])
    assert np.allclose(PID(1.0, 0.0, 0.0).update(e, 0.1), e)                     # P only
    pid = PID(0.0, 1.0, 0.0, i_limit=0.3)
    for _ in range(10):
        out = pid.update(e, 0.1)
    assert np.allclose(out, [0.3, -0.3, 0.3])                                     # integral clipped
    assert np.allclose(PID(0.0, 0.0, 0.5).update(e, 0.1, vel=[1.0, 0.0, -2.0]), [-0.5, 0.0, 1.0])   # D damps velocity

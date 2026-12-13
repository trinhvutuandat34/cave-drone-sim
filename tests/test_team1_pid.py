import json
from types import SimpleNamespace

import numpy as np
import pytest

from agents.team1_flight_control import safe_velocity
from agents.team1_pid import PID, prepare_route, slide


def test_slide_goes_round_a_rock_edge_that_stops_the_straight_line():
    # Wall at x = 0.4 ending at y = 0.2; the goal is past its edge. Straight at it, the safety layer stops us dead.
    y, z = np.meshgrid(np.arange(-3, 0.21, 0.05), np.arange(-1, 1.01, 0.1))
    wall = np.column_stack([np.full(y.size, 0.4), y.ravel(), z.ravel()])
    obs = SimpleNamespace(lidar=wall, roll=0.0, pitch=0.0, yaw=0.0, range_down=2.0)
    error = np.array([2.0, 1.5, 0.0])
    v = 1.5 * error / np.linalg.norm(error)
    assert np.linalg.norm(safe_velocity(obs, v.copy())) < 0.1
    out = slide(obs, v, error)
    assert out @ error > 0.5 and out[1] > 0.5             # round the open end, still toward the goal
    assert np.allclose(slide(obs, np.array([0.0, 1.5, 0.0]), np.array([0.0, 2.0, 0.0])), [0, 1.5, 0])   # clear: untouched


def test_pid_damps_motion_limits_integral_and_trims_the_failed_landing(tmp_path):
    pid = PID(kp=1, ki=1, kd=1, i_limit=0.5)
    assert np.allclose(pid.update(np.ones(3), np.ones(3), 1), 0.5)
    assert np.allclose(pid.update(np.ones(3), np.zeros(3), 1), 1.5)
    with pytest.raises(ValueError):
        pid.update(np.ones(3), np.zeros(3), 0)
    rows = [{"t": i, "pos": [i, 0, 1], "yaw": 0, "gps": [i, 0, 1] if i in (0, 4, 5) else None,
             "survivor": i == 2} for i in range(6)]
    log = tmp_path / "pilot.jsonl"
    log.write_text("\n".join(json.dumps(r) for r in rows))
    route = prepare_route(log, tmp_path / "route.json")
    assert route["times"][-1] == 4
    assert route["times"][route["survivor_waypoint"]] == 2

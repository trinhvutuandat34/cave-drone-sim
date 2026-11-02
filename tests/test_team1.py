"""Team 1 agent: the outdoor leg ends at the cave entrance without errors or hits (errors inside
an agent are caught by the simulator and leave the drone hovering, so a broken agent otherwise
looks idle)."""
from pathlib import Path

import numpy as np

from agents.team1 import TeamAgent
from cavesim.sim import Simulator

MAPS = Path(__file__).resolve().parent.parent / "maps"


def test_reaches_the_entrance_without_errors_or_hits():
    sim = Simulator(MAPS / "rescue_easy", 1, TeamAgent, lidar="lite", seed=0)
    try:
        d = sim.drones[0]
        entrance = np.array(sim.meta["entrance"])
        while sim.step() and sim.t < 20.0:
            assert d.error is None, d.error
        assert np.linalg.norm(d.true_pos() - entrance) < 3.0
        assert d.hits == [] and d.status == "flying"
    finally:
        sim.close()

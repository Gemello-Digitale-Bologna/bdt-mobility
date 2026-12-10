"""Emissions indicators of the dashboard on small hand-made series."""

from __future__ import annotations

import numpy as np
import pytest

from bdt_mobility.simulation.backend.output import MetricSeries
from bdt_mobility.simulation.ui.modules.transport.indicators import emission_effects, peak
from bdt_mobility.simulation.ui.utils.timesteps import step_time

pytestmark = pytest.mark.unit


def _series(base, modified):
    base, modified = np.asarray(base, dtype=float), np.asarray(modified, dtype=float)
    return MetricSeries(base=base, modified=modified,
                        base_zone=base[None], modified_zone=modified[None])


# Four steps: the policy acts on steps 1 and 2, with fewer vehicles and a cleaner fleet (factor
# 2 -> 1.5 g per vehicle); no traffic on the last step.
TRAFFIC = _series([10, 10, 10, 0], [10, 8, 6, 0])
EMISSIONS = _series([20, 20, 20, 0], [20, 12, 9, 0])


def test_the_change_splits_into_traffic_and_fleet():
    e = emission_effects(TRAFFIC, EMISSIONS)
    assert e["total"] == pytest.approx(-19.0)
    assert e["traffic"] == pytest.approx(2 * (-2) + 2 * (-4))  # base factor x fewer vehicles
    assert e["fleet"] == pytest.approx(8 * -0.5 + 6 * -0.5)  # policy traffic x cleaner factor
    assert e["traffic"] + e["fleet"] == pytest.approx(e["total"])
    assert e["steps"] == (1, 2)
    assert e["factor"] == pytest.approx((2.0, 1.5))


def test_no_fleet_change_without_the_policy():
    e = emission_effects(TRAFFIC, _series([20, 20, 20, 0], [20, 16, 12, 0]))
    assert e["fleet"] == pytest.approx(0.0) and e["steps"] is None


def test_peak_and_its_time():
    p = peak(_series([1, 5, 3], [4, 2, 3]))
    assert (p["before"], p["after"], p["before_step"], p["after_step"]) == (5, 4, 1, 0)
    assert step_time(0) == "00:00" and step_time(89) == "07:25" and step_time(287) == "23:55"

"""Emissions indicators of the dashboard on small hand-made series."""

from __future__ import annotations

import numpy as np
import pytest

from bdt_mobility.simulation.backend.output import MetricSeries
from bdt_mobility.simulation.ui.modules.transport.indicators import peak, zone_drops
from bdt_mobility.simulation.ui.utils.before_after import BeforeAfter
from bdt_mobility.simulation.ui.utils.timesteps import step_time

pytestmark = pytest.mark.unit


def _series(base, modified):
    base, modified = np.asarray(base, dtype=float), np.asarray(modified, dtype=float)
    return MetricSeries(base=base, modified=modified,
                        base_zone=base[None], modified_zone=modified[None])


def test_zone_drops_count_the_zones_and_find_the_largest():
    emissions = MetricSeries(base=np.zeros(2), modified=np.zeros(2),
                             base_zone=np.array([[10.0, 10.0], [20.0, 20.0], [5.0, 5.0]]),
                             modified_zone=np.array([[10.0, 10.0], [14.0, 20.0], [4.0, 5.0]]))
    drops = zone_drops(emissions)
    assert (drops.down, drops.zones) == (2, 3)
    assert drops.largest == (1, pytest.approx(-15.0))
    assert zone_drops(_series([1, 1], [1, 1])).largest is None  # nothing drops


def test_peak_and_its_time():
    p = peak(_series([1, 5, 3], [4, 2, 3]))
    assert p.value == BeforeAfter(5, 4) and p.step == BeforeAfter(1, 0)
    assert p.value.percent == pytest.approx(-20.0)
    assert step_time(0) == "00:00" and step_time(89) == "07:25" and step_time(287) == "23:55"


def test_before_after_on_numbers_and_arrays():
    assert BeforeAfter(4, 3).delta == -1 and BeforeAfter(4, 3).percent == pytest.approx(-25.0)
    assert BeforeAfter(0, 3).percent == 0.0  # nothing before
    np.testing.assert_allclose(BeforeAfter(np.array([2.0, 0.0]), np.array([1.0, 1.0])).percent,
                               [-50, 0])

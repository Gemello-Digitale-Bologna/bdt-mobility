"""Ethics indicators of the dashboard on small hand-made data.

The levels are data here, as they come from the model (computed by ``MpiLevelsModel``).
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from bdt_mobility.simulation.backend.output import EthicsData, EthicsMap
from bdt_mobility.simulation.ui.modules.ethics.indicators import (
    area_levels,
    case_indicators,
    group_delta,
    group_deltas,
    level_changes,
    member_groups,
    zone_levels,
)

pytestmark = pytest.mark.unit

THRESHOLDS = [1.0, 2.0, 3.0, 4.0]


def _maps(baseline, modified, residents, before=None, after=None):
    """Measures of one group; levels 0 unless given."""
    before = [0] * len(baseline) if before is None else before
    after = [0] * len(baseline) if after is None else after
    return {m: EthicsMap(column="c", values=dict(enumerate(map(float, v))))
            for m, v in (("baseline", baseline), ("modified", modified), ("residents", residents),
                         ("baseline_level", before), ("modified_level", after))}


def _data(areas: dict, zones: dict | None = None) -> EthicsData:
    """``areas``/``zones``: ``{group: arguments of _maps}``."""
    zones = zones or {g: ([0.0], [0.0], [0.0]) for g in areas}
    return EthicsData(thresholds=THRESHOLDS,
                      areas={g: _maps(*v) for g, v in areas.items()},
                      zones={g: _maps(*v) for g, v in zones.items()})


# Three areas: the second is raised from level 2 to 3, the third from 3 to 4 (Very High).
BY_GENDER = _data({
    "total/total": ([0.5, 2.5, 3.5], [0.6, 3.5, 4.5], [100, 200, 100], [0, 2, 3], [0, 3, 4]),
    "female/total": ([0.5, 2.5, 3.5], [0.9, 3.0, 4.0], [50, 100, 50], [0, 2, 3], [0, 2, 3]),
    "male/total": ([0.5, 2.5, 3.5], [0.5, 2.5, 3.5], [50, 100, 50], [0, 2, 3], [0, 2, 3]),
})


def test_area_levels():
    areas = area_levels(BY_GENDER)
    assert areas["area"].tolist() == [0, 1, 2]
    assert areas["before"].tolist() == [0, 2, 3]
    assert areas["after"].tolist() == [0, 3, 4]
    np.testing.assert_allclose(areas["delta"], [0.1, 1.0, 1.0])
    assert areas["residents"].tolist() == [100.0, 200.0, 100.0]
    assert area_levels(BY_GENDER, "male/total")["after"].tolist() == [0, 2, 3]


def test_member_groups_split_only_the_axes_of_the_case():
    assert member_groups(BY_GENDER) == ["female/total", "male/total"]
    both = _data({g: ([1.0], [1.0], [1.0]) for g in (
        "total/total", "female/total", "male/total", "total/italian", "total/foreign",
        "female/italian", "female/foreign", "male/italian", "male/foreign")})
    assert member_groups(both) == ["female/italian", "female/foreign", "male/italian",
                                   "male/foreign"]


def test_case_indicators():
    kpis = case_indicators(BY_GENDER)
    assert kpis["mean"] == pytest.approx((0.1 * 100 + 1.0 * 200 + 1.0 * 100) / 400)
    assert kpis["max"] == pytest.approx(1.0)
    assert kpis["raised"] == 2 and kpis["raised_residents"] == 300
    assert kpis["high"] == (1, 2)  # levels 3 and 4: one area before, two after
    female = (0.4 * 50 + 0.5 * 100 + 0.5 * 50) / 200
    assert kpis["top"] == ("female/total", pytest.approx(female))
    assert kpis["bottom"] == ("male/total", pytest.approx(0.0))


def test_the_first_group_wins_a_tie():
    tie = _data({g: ([1.0], [2.0], [10.0]) for g in ("total/total", "female/total",
                                                     "male/total")})
    kpis = case_indicators(tie)
    assert kpis["top"][0] == kpis["bottom"][0] == "female/total"


def test_group_delta_over_the_areas_or_the_zones():
    data = _data(
        {"total/total": ([1.0, 1.0], [2.0, 4.0], [1.0, 3.0])},
        zones={"total/total": ([1.0, 1.0, 1.0], [2.0, 3.0, 5.0], [1.0, 1.0, 2.0])},
    )
    assert group_delta(data) == pytest.approx((1 * 1 + 3 * 3) / 4)
    assert group_delta(data, zones=[1, 2, 7]) == pytest.approx((2 * 1 + 4 * 2) / 3)  # 7 not covered


def test_group_delta_without_residents_is_nan():
    assert math.isnan(group_delta(_data({"total/total": ([1.0], [2.0], [0.0])})))


def test_zone_levels_on_the_covered_zones():
    data = _data({"total/total": ([1.0], [1.0], [1.0])},
                 zones={"total/total": ([0.5, 2.5, 3.5], [1.5, 2.5, 4.5], [1.0, 1.0, 1.0],
                                        [0, 2, 3], [1, 2, 4])})
    before, after = zone_levels(data)
    assert before == {0: 0, 1: 2, 2: 3} and after == {0: 1, 1: 2, 2: 4}
    assert zone_levels(data, zones=[2, 9]) == ({2: 3}, {2: 4})


def test_group_deltas_over_the_city_or_one_area():
    female = (0.4 * 50 + 0.5 * 100 + 0.5 * 50) / 200
    assert group_deltas(BY_GENDER) == [("female/total", pytest.approx(female), 200.0),
                                       ("male/total", pytest.approx(0.0), 200.0)]
    assert group_deltas(BY_GENDER, area=1) == [("female/total", pytest.approx(0.5), 100.0),
                                               ("male/total", pytest.approx(0.0), 100.0)]


def test_level_changes_between_two_scenarios():
    other = _data({"total/total": ([0.5, 2.5, 3.5], [2.0, 2.5, 3.5], [100, 200, 100],
                                   [0, 2, 3], [1, 2, 3])})
    assert level_changes(BY_GENDER, other) == (1, 2)  # area 0 up; areas 1 and 2 down
    assert level_changes(BY_GENDER, BY_GENDER) == (0, 0)

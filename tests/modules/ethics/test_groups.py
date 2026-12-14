import numpy as np
import pandas as pd
import pytest

from bdt_mobility.modules.ethics.model.groups import (
    CITY_MEDIAN_INCOME,
    GROUP_CASES,
    GROUP_FLAGS,
    GROUP_LABELS,
    INCOME_THRESHOLD,
    area_origin_shares,
    cell_probabilities,
    driver_group_weights,
    group_flag,
    group_weights,
    income_ratio,
    zone_group_weights,
)

pytestmark = pytest.mark.unit


def _shares(rows, residents):
    df = pd.DataFrame(rows, columns=list(GROUP_CASES))
    df["residenti"] = residents
    return df


def _independent(shares):
    return np.array(
        [np.prod([s if f else 1 - s for s, f in zip(shares, flags)]) for flags in GROUP_FLAGS]
    )


def test_labels_and_flags():
    assert GROUP_LABELS[0] == "non_fragile"
    assert GROUP_LABELS[-1] == "income+minors+elderly"
    assert group_flag("income").tolist() == [0, 0, 0, 0, 1, 1, 1, 1]


def test_single_area_is_the_product():
    w = group_weights(_shares([[0.3, 0.2, 0.1]], [100]))
    np.testing.assert_allclose(w, _independent([0.3, 0.2, 0.1]))


def test_weights_sum_to_one():
    w = group_weights(_shares([[0.3, 0.2, 0.1], [0.5, 0.1, 0.0], [0.1, 0.15, 0.2]], [100, 50, 300]))
    assert w.sum() == pytest.approx(1.0)
    assert ((w >= 0) & (w <= 1)).all()


def test_equal_areas_give_city_wide_independence():
    w = group_weights(_shares([[0.3, 0.2, 0.1]] * 3, [10, 20, 30]))
    np.testing.assert_allclose(w, _independent([0.3, 0.2, 0.1]))


def test_co_located_fragilities_overlap_more_than_independence():
    # Half the city fully fragile, half not: same city-wide shares as 0.5 each.
    w = group_weights(_shares([[1.0, 1.0, 1.0], [0.0, 0.0, 0.0]], [50, 50]))
    assert w[-1] == pytest.approx(0.5)
    assert w[-1] > _independent([0.5, 0.5, 0.5])[-1]



def _areas(rows, residents):
    df = _shares(rows, residents)
    df["codice_area_statistica"] = range(1, len(df) + 1)
    return df


# Area 1 fragile-heavy, area 2 not; zone 10 = all of area 1, zone 20 = all of area 2.
_AREAS = _areas([[0.6, 0.3, 0.1], [0.1, 0.1, 0.0]], [100, 300])
_CROSSWALK = pd.DataFrame({"zone": [10, 20], "area": [1, 2], "weight": [1.0, 1.0]})


def _origins(flows, covered=(1.0, 1.0)):
    return pd.DataFrame({"zone": [10, 20], "flow": flows, "covered": covered})


def test_driver_weights_sum_to_one():
    w, _ = driver_group_weights(_AREAS, _CROSSWALK, _origins([3.0, 1.0]))
    assert w.sum() == pytest.approx(1.0)


def test_single_origin_gives_its_own_make_up():
    w, coverage = driver_group_weights(_AREAS, _CROSSWALK, _origins([1.0, 0.0]))
    np.testing.assert_allclose(w, _independent([0.6, 0.3, 0.1]))
    assert coverage == pytest.approx(1.0)


def test_drivers_not_residents_set_the_weights():
    # Same areas, but all drivers from the small fragile-heavy area: not the residents-weighted mix.
    w, _ = driver_group_weights(_AREAS, _CROSSWALK, _origins([1.0, 0.0]))
    assert not np.allclose(w, group_weights(_AREAS))


def test_uncovered_origins_fall_back_on_the_city():
    w, coverage = driver_group_weights(_AREAS, _CROSSWALK, _origins([1.0, 1.0], covered=(0.0, 0.0)))
    np.testing.assert_allclose(w, group_weights(_AREAS))
    assert coverage == 0.0


def test_partly_covered_origin_mixes_own_and_city():
    w, coverage = driver_group_weights(_AREAS, _CROSSWALK, _origins([1.0, 0.0], covered=(0.4, 1.0)))
    np.testing.assert_allclose(w, 0.4 * _independent([0.6, 0.3, 0.1]) + 0.6 * group_weights(_AREAS))
    assert coverage == pytest.approx(0.4)


def test_origin_without_crosswalk_rows_falls_back_on_the_city():
    origins = pd.DataFrame({"zone": [99], "flow": [1.0], "covered": [1.0]})
    w, coverage = driver_group_weights(_AREAS, _CROSSWALK, origins)
    np.testing.assert_allclose(w, group_weights(_AREAS))
    assert coverage == 0.0

# Zone 30 straddles both areas (half of area 1, a quarter of area 2), zone 40 has no area data.
_SPLIT_CROSSWALK = pd.DataFrame(
    {"zone": [10, 30, 30, 20], "area": [1, 1, 2, 2], "weight": [0.5, 0.5, 0.25, 0.75]}
)
_SPLIT_ORIGINS = pd.DataFrame(
    {"zone": [10, 30, 20, 40], "flow": [2.0, 3.0, 1.0, 4.0], "covered": [1.0, 0.8, 1.0, 1.0]}
)


def test_area_origin_columns_are_the_covered_flow():
    a = area_origin_shares(_AREAS, _SPLIT_CROSSWALK, _SPLIT_ORIGINS)
    p = _SPLIT_ORIGINS["flow"].to_numpy() / _SPLIT_ORIGINS["flow"].sum()
    np.testing.assert_allclose(a.sum(axis=0), p * [1.0, 0.8, 1.0, 0.0])
    _, coverage = driver_group_weights(_AREAS, _SPLIT_CROSSWALK, _SPLIT_ORIGINS)
    assert a.sum() == pytest.approx(coverage)


def test_area_origin_splits_a_zone_by_residents():
    # Zone 30: 0.5 · 100 residents of area 1, 0.25 · 300 of area 2
    a = area_origin_shares(_AREAS, _SPLIT_CROSSWALK, _SPLIT_ORIGINS)
    assert a[0, 1] / a[1, 1] == pytest.approx(50 / 75)


def test_areas_rebuild_the_zone_make_up():
    # The areas' cells, weighted by the drivers they send, give each covered zone its own make-up
    a = area_origin_shares(_AREAS, _SPLIT_CROSSWALK, _SPLIT_ORIGINS)
    per_zone, covered = zone_group_weights(_AREAS, _SPLIT_CROSSWALK, _SPLIT_ORIGINS)
    city = group_weights(_AREAS)
    p = _SPLIT_ORIGINS["flow"].to_numpy() / _SPLIT_ORIGINS["flow"].sum()
    rebuilt = (a.T @ cell_probabilities(_AREAS)) / p[:, None] + (1 - covered)[:, None] * city
    np.testing.assert_allclose(rebuilt, per_zone)


def test_income_ratio_recovers_a_lognormal():
    # Areas drawn from known lognormals: the fitted ratio is the sampled mean below the threshold.
    from scipy.stats import lognorm

    rng = np.random.default_rng(0)
    medians, sigmas = np.array([16000.0, 22000.0, 30000.0]), np.array([0.5, 0.8, 1.1])
    rows, mean_below, fragile = [], [], []
    for median, sigma in zip(medians, sigmas):
        x = lognorm.rvs(s=sigma, scale=median, size=400_000, random_state=rng)
        below = x[x < INCOME_THRESHOLD]
        rows.append({"income": below.size / x.size, "rmpe_fam": median, "residenti": 1000})
        mean_below.append(below.mean())
        fragile.append(1000 * below.size / x.size)
    expected = np.average(mean_below, weights=fragile) / CITY_MEDIAN_INCOME
    assert income_ratio(pd.DataFrame(rows)) == pytest.approx(expected, rel=5e-3)


def test_income_ratio_drops_inconsistent_areas():
    # Median above the threshold but more than half below it: no lognormal fits, the area is dropped.
    rows = pd.DataFrame(
        [{"income": 0.26, "rmpe_fam": 22000.0, "residenti": 1000},
         {"income": 0.55, "rmpe_fam": 14000.0, "residenti": 1000}]
    )
    assert income_ratio(rows) == pytest.approx(income_ratio(rows.iloc[:1]))

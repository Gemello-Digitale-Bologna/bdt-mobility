from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from bdt_mobility.model.axis import Citizenship, Gender
from bdt_mobility.modules.ethics.model import CASES, StructuralIndicator, load_indicators
from bdt_mobility.modules.ethics.model.cases import FRAGILITY
from bdt_mobility.modules.ethics.model.utils.data_loader import (
    group_array,
    projection_matrix,
    zone_crosswalk,
)
from bdt_mobility.modules.ethics.model.utils.indicators import (
    BY_GENDER,
    BY_GENDER_AND_CITIZENSHIP,
    Case,
)
from bdt_mobility.utils.paths import PathRegistry

YEAR = "2023"


@pytest.mark.unit
def test_columns_are_placed_by_label():
    indicator = StructuralIndicator("x", FRAGILITY, mpi_weight=1.0, axes=BY_GENDER_AND_CITIZENSHIP)
    df = pd.DataFrame({c: np.arange(2.0) + k for k, c in enumerate(indicator.columns.values())})
    array = group_array(df, indicator)
    assert array.shape == (2, 3, 3)
    np.testing.assert_array_equal(
        array[:, Gender.FEMALE, Citizenship.STRANIERI], df["x_female_stranieri"]
    )


@pytest.mark.unit
def test_groups_repeat_on_the_axes_the_indicator_is_not_measured_on():
    no_axes = StructuralIndicator("g", FRAGILITY, mpi_weight=1.0)
    no_axes_groups = group_array(pd.DataFrame({"g": [1.0]}), no_axes)
    np.testing.assert_array_equal(no_axes_groups, np.ones((1, 3, 3)))
    by_gender = StructuralIndicator("g", FRAGILITY, mpi_weight=1.0, axes=BY_GENDER)
    df = pd.DataFrame({"g": [1.0], "g_male": [2.0], "g_female": [3.0]})
    # Every citizenship reads the gender column.
    np.testing.assert_array_equal(group_array(df, by_gender)[0].T, [[1.0, 2.0, 3.0]] * 3)


OD_ZONES = pd.DataFrame({"id_zone": [14, 15], "index": [7, 9]})


def _crosswalk(areas, zone_ids, weights):
    return pd.DataFrame(
        {"codice_area_statistica": areas, "id_zone": zone_ids, "perc_area_intersect": weights}
    )


@pytest.mark.unit
def test_zone_crosswalk_translates_to_simulation_indices_and_sums_duplicates():
    crosswalk = zone_crosswalk(
        _crosswalk([101, 101, 102, 103], [14, 14, 14, 15], [0.25, 0.15, 0.60, 1.00]), OD_ZONES
    )
    assert crosswalk.to_dict("records") == [
        {"zone": 7, "area": 101, "weight": pytest.approx(0.40)},
        {"zone": 7, "area": 102, "weight": 0.60},
        {"zone": 9, "area": 103, "weight": 1.00},
    ]


@pytest.mark.unit
def test_zone_crosswalk_rejects_unmapped_zone_ids_and_negative_weights():
    with pytest.raises(ValueError, match="not present in the simulation zones"):
        zone_crosswalk(_crosswalk([101], [999], [1.0]), OD_ZONES)
    with pytest.raises(ValueError, match="non-negative"):
        zone_crosswalk(_crosswalk([101], [14], [-0.1]), OD_ZONES)


@pytest.mark.unit
def test_zone_crosswalk_keeps_last_duplicate_zone_mapping():
    od_zones = pd.DataFrame({"id_zone": [14, 14], "index": [7, 9]})
    assert zone_crosswalk(_crosswalk([101], [14], [1.0]), od_zones)["zone"].tolist() == [9]


@pytest.mark.unit
def test_projection_matrix_orders_zones_and_areas_and_skips_missing_areas():
    crosswalk = pd.DataFrame(
        {"zone": [7, 7, 9, 11], "area": [101, 102, 103, 999], "weight": [0.40, 0.60, 1.00, 0.50]}
    )
    matrix = projection_matrix(crosswalk, np.array([11, 7, 9, 13]), np.array([102, 101]))
    np.testing.assert_allclose(matrix, [[0.0, 0.0], [0.60, 0.40], [0.0, 0.0], [0.0, 0.0]])


def _population_case(tmp_path, monkeypatch, population_areas, x=(1.0, 2.0), residents=10):
    source = tmp_path / "indicators.parquet"
    pd.DataFrame(
        {"codice_area_statistica": range(1, len(x) + 1), "anno": YEAR, "x": x}
    ).to_parquet(source)
    population = tmp_path / "population.parquet"
    pd.DataFrame({
        "codice_area_statistica": population_areas,
        "anno": YEAR,
        "sesso": "Maschi",
        "cittadinanza": "Italiana",
        "residenti": residents,
    }).to_parquet(population)
    monkeypatch.setattr(PathRegistry, "POPULATION_BY_AREA", population)
    return Case("test", (StructuralIndicator("x", source, mpi_weight=1.0),), survey_category="")


@pytest.mark.unit
def test_groups_without_population_rows_have_no_residents(tmp_path, monkeypatch):
    data = load_indicators(_population_case(tmp_path, monkeypatch, [1, 2]))
    assert data["residenti"].tolist() == [10, 10]
    assert data["residenti_female_stranieri"].tolist() == [0, 0]


@pytest.mark.unit
def test_areas_without_population_rows_fail(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match="no residents for 1 "):
        load_indicators(_population_case(tmp_path, monkeypatch, [1]))


@pytest.mark.unit
def test_missing_values_are_the_residents_weighted_mean_of_the_year(tmp_path, monkeypatch):
    case = _population_case(
        tmp_path, monkeypatch, [1, 2, 3], x=(1.0, 4.0, np.nan), residents=[10, 30, 10]
    )
    assert load_indicators(case)["x"].tolist() == [1.0, 4.0, 3.25]


@pytest.mark.unit
def test_a_column_without_values_in_a_year_fails(tmp_path, monkeypatch):
    case = _population_case(tmp_path, monkeypatch, [1, 2], x=(np.nan, np.nan))
    with pytest.raises(ValueError, match=f"x has no values in {YEAR}"):
        load_indicators(case)


@pytest.mark.integration
@pytest.mark.parametrize("case", CASES.values(), ids=list(CASES))
def test_every_column_is_read(case):
    data = load_indicators(case)
    assert {c for i in case.indicators for c in i.columns.values()} <= set(data.columns)
    assert (data.loc[data["anno"] == YEAR, "residenti"] > 0).any()


@pytest.mark.integration
def test_income_columns_come_from_redditi():
    df = load_indicators(CASES["income"])
    df = df[df["anno"] == YEAR]
    assert "rmpe_fam" not in df
    assert df["median_income_stranieri"].mean() < df["median_income_italiani"].mean()
    assert df["median_income_female_stranieri"].mean() < df["median_income_male_italiani"].mean()


@pytest.mark.integration
def test_single_parents_are_rates_with_the_mean_of_mothers_and_fathers_as_total():
    df = load_indicators(CASES["minors"])
    for citizenship in ("", "_italiani", "_stranieri"):
        rate = df[f"single_parents_18y{citizenship}"]
        assert rate.between(0.0, 1.0).all()
        np.testing.assert_allclose(
            (df[f"single_parents_18y_female{citizenship}"]
             + df[f"single_parents_18y_male{citizenship}"]) / 2,
            rate,
        )
    np.testing.assert_allclose(
        (df["single_parents_14y_female"] + df["single_parents_14y_male"]) / 2,
        df["single_parents_14y"],
        atol=1e-4,
    )


@pytest.mark.integration
def test_residents_of_the_groups_add_up():
    df = load_indicators(CASES["minors"])
    np.testing.assert_array_equal(df["residenti_male"] + df["residenti_female"], df["residenti"])
    np.testing.assert_array_equal(
        df["residenti_italiani"] + df["residenti_stranieri"], df["residenti"]
    )
    np.testing.assert_array_equal(
        df["residenti_female_italiani"] + df["residenti_female_stranieri"], df["residenti_female"]
    )
    assert (df["residenti_male"] != df["residenti_italiani"]).any()

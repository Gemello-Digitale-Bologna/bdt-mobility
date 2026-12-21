from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from civic_digital_twins.dt_model import Evaluation, Scenario

from bdt_mobility.model.axis import Citizenship, Gender
from bdt_mobility.modules.ethics.model import (
    CASES,
    Case,
    PerceivedIndicator,
    Scale,
    StructuralIndicator,
    ampi_range,
    column_min_max,
    load_indicators,
    ratio,
    reference_range,
    yearly_indicators_index,
)
from bdt_mobility.modules.ethics.model.cases import FRAGILITY
from bdt_mobility.modules.ethics.model.submodels import NormalizationModel
from bdt_mobility.modules.ethics.model.utils.indicators import BY_GENDER
from bdt_mobility.modules.ethics.model.utils.normalization import reference_value

YEAR = "2023"


def _evaluate(model):
    scenario = Scenario(model)
    return Evaluation(scenario).evaluate()


def _normalized(indicator, data, year, technique=reference_range):
    """``indicator`` through [H.1] on the indicators of ``year``; read by group."""
    case = Case("test", (indicator,), survey_category="elderly")
    model = NormalizationModel(
        inputs=NormalizationModel.Inputs(indicators=yearly_indicators_index(case, data, year)),
        config=NormalizationModel.Config(case=case, data=data, year=year, technique=technique),
    )
    normalized = _evaluate(model).labeled(model.outputs.normalized_indicators)

    def read(gender=Gender.TOTAL, citizenship=Citizenship.TOTAL):
        return normalized.sel(
            **{case.axis.name: 0}, gender=gender, citizenship=citizenship
        ).values

    return read


def _data(**columns):
    """Two areas in 2023 and 2022, one resident each."""
    return pd.DataFrame(
        {"codice_area_statistica": [1, 2, 1, 2], "anno": ["2023", "2023", "2022", "2022"],
         "residenti": 1} | columns
    )


@pytest.mark.unit
def test_reference_range_pools_every_group():
    parents = StructuralIndicator("p", FRAGILITY, mpi_weight=1.0, axes=BY_GENDER)
    data = _data(p=[5.0, 15.0, 0, 0], p_male=[4.0, 6.0, 0, 0], p_female=[6.0, 24.0, 0, 0])
    # ref 10; one range 24 - 4 over male, female and total in 2023, 2022 left out
    read = _normalized(parents, data, YEAR)
    np.testing.assert_allclose(read(), 100 + 100 * (np.array([5.0, 15.0]) - 10) / 20)
    np.testing.assert_allclose(read(Gender.MALE), 100 + 100 * (np.array([4.0, 6.0]) - 10) / 20)
    np.testing.assert_allclose(read(Gender.FEMALE), 100 + 100 * (np.array([6.0, 24.0]) - 10) / 20)


@pytest.mark.unit
def test_reference_range_is_on_the_simulated_year():
    x = StructuralIndicator("x", FRAGILITY, mpi_weight=1.0)
    data = _data(x=[5.0, 15.0, 0.0, 40.0])
    # 2022: ref 20, range 0 - 40; the 2023 rows are left out.
    np.testing.assert_allclose(
        _normalized(x, data, "2022")(), 100 + 100 * (np.array([0.0, 40.0]) - 20) / 40
    )


@pytest.mark.unit
def test_ampi_range_is_fixed_on_the_history():
    x = StructuralIndicator("x", FRAGILITY, mpi_weight=1.0)
    data = _data(x=[5.0, 15.0, 0.0, 30.0])
    # ref 10 in 2023, one range 30 - 0 over 2022 and 2023.
    np.testing.assert_allclose(
        _normalized(x, data, YEAR, ampi_range)(), 100 + 100 * (np.array([5.0, 15.0]) - 10) / 30
    )
    # Whatever the simulated year.
    assert ampi_range(data, x, "2022") == ampi_range(data, x, YEAR)


@pytest.mark.unit
def test_reference_range_needs_its_years():
    indicator = StructuralIndicator("x", FRAGILITY, mpi_weight=1.0)
    data = pd.DataFrame({"codice_area_statistica": [1], "anno": ["2022"], "x": [1.0]})
    with pytest.raises(ValueError, match="no data"):
        reference_range(data, indicator, YEAR)


@pytest.mark.unit
def test_a_flat_indicator_is_the_reference_everywhere():
    read = _normalized(StructuralIndicator("x", FRAGILITY, mpi_weight=1.0), _data(x=5.0), YEAR)
    np.testing.assert_allclose(read(), [100.0, 100.0])


@pytest.mark.unit
def test_ratio():
    data = _data(x=[10.0, 30.0, 0.0, 0.0])
    x = StructuralIndicator("x", FRAGILITY, mpi_weight=1.0)
    # ref 20 in 2023.
    np.testing.assert_allclose(_normalized(x, data, YEAR, ratio)(), [50.0, 150.0])
    # Inverse: higher value, less fragile.
    income = StructuralIndicator("x", FRAGILITY, mpi_weight=1.0, inverse=True)
    np.testing.assert_allclose(_normalized(income, data, YEAR, ratio)(), [200.0, 200.0 / 3])


@pytest.mark.unit
def test_column_min_max_has_one_range_per_group():
    parents = StructuralIndicator("p", FRAGILITY, mpi_weight=1.0, axes=BY_GENDER)
    data = _data(p=[5.0, 15.0, 0, 0], p_male=[4.0, 6.0, 0, 0], p_female=[6.0, 24.0, 0, 0])
    # refs total 10, male 5, female 15; ranges total 5-15, male 4-6, female 6-24 (2023)
    read = _normalized(parents, data, YEAR, column_min_max)
    np.testing.assert_allclose(read(), 100 + 100 * (np.array([5.0, 15.0]) - 10) / 10)
    np.testing.assert_allclose(read(Gender.MALE), 100 + 100 * (np.array([4.0, 6.0]) - 5) / 2)
    np.testing.assert_allclose(read(Gender.FEMALE), 100 + 100 * (np.array([6.0, 24.0]) - 15) / 18)
    inverse = StructuralIndicator("p", FRAGILITY, mpi_weight=1.0, axes=BY_GENDER, inverse=True)
    read = _normalized(inverse, data, YEAR, column_min_max)
    np.testing.assert_allclose(read(Gender.MALE), 100 - 100 * (np.array([4.0, 6.0]) - 5) / 2)


@pytest.mark.unit
def test_perceived_indicators_are_used_as_is():
    care_load = PerceivedIndicator("c", mpi_weight=1.0, sensibility=1.0, axes=BY_GENDER)
    read = _normalized(care_load, _data(c=7.0, c_male=5.0, c_female=9.0), YEAR)
    np.testing.assert_allclose(read(Gender.FEMALE), [9.0, 9.0])


@pytest.mark.unit
def test_a_new_technique_is_one_function():
    def double(data, indicator, year):
        return Scale(base=0.0, center=0.0, span=50.0)

    indicator = StructuralIndicator("x", FRAGILITY, mpi_weight=1.0)
    read = _normalized(indicator, _data(x=[1.0, 3.0, 1.0, 1.0]), YEAR, double)
    np.testing.assert_allclose(read(), [2.0, 6.0])


def _real(case_id: str):
    case = CASES[case_id]
    data = load_indicators(case)
    model = NormalizationModel(
        inputs=NormalizationModel.Inputs(indicators=yearly_indicators_index(case, data, YEAR)),
        config=NormalizationModel.Config(
            case=case, data=data, year=YEAR, technique=reference_range
        ),
    )
    normalized = _evaluate(model).labeled(model.outputs.normalized_indicators)

    def read(indicator, gender=Gender.TOTAL, citizenship=Citizenship.TOTAL):
        position = case.labels.index(indicator)
        return normalized.sel(
            **{case.axis.name: position}, gender=gender, citizenship=citizenship
        ).values

    return read


@pytest.mark.integration
def test_normalized_groups_keep_their_order():
    # Inverse indicator: less income, higher value.
    income = _real("income")
    assert (
        income("median_income", citizenship=Citizenship.STRANIERI).mean()
        - income("median_income", citizenship=Citizenship.ITALIANI).mean()
        > 30.0
    )
    minors = _real("minors")
    female, male = (minors("single_parents_18y", g).mean() for g in (Gender.FEMALE, Gender.MALE))
    assert female > male


@pytest.mark.integration
def test_survey_indicators_are_not_normalized():
    data = load_indicators(CASES["elderly"])
    care_load = _real("elderly")("care_load", Gender.FEMALE)
    np.testing.assert_allclose(care_load, data["care_load_female"].iloc[0])
    assert data["care_load_female"].iloc[0] != pytest.approx(data["care_load_male"].iloc[0])


@pytest.mark.unit
def test_reference_value_fails_without_residents():
    data = pd.DataFrame({"anno": [YEAR] * 2, "x": [1.0, 2.0], "residenti": [0, 0]})
    with pytest.raises(ValueError, match="no residents"):
        reference_value(data, "x", YEAR)

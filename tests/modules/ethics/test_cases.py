from __future__ import annotations

import subprocess
import sys

import pytest

from bdt_mobility.model.axis import CITIZENSHIP_AXIS, GENDER_AXIS, POPULATION, Citizenship, Gender
from bdt_mobility.modules.ethics.model import (
    CASES,
    ELDERLY,
    INCOME,
    PerceivedIndicator,
    StructuralIndicator,
)
from bdt_mobility.modules.ethics.model.cases import FRAGILITY
from bdt_mobility.modules.ethics.model.utils.indicators import BY_GENDER_AND_CITIZENSHIP

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("case", CASES.values(), ids=list(CASES))
def test_case_weights_sum_to_one(case):
    assert sum(i.mpi_weight for i in case.indicators) == pytest.approx(1.0)


def test_every_indicator_has_a_total_column():
    assert all(
        tuple(POPULATION[a].TOTAL for a in i.axes) in i.columns
        for c in CASES.values()
        for i in c.indicators
    )


def test_case_axes_follow_the_indicators():
    assert ELDERLY.axes == (GENDER_AXIS,)
    assert CASES["minors"].axes == INCOME.axes == (GENDER_AXIS, CITIZENSHIP_AXIS)
    assert ELDERLY.axis != INCOME.axis


def test_columns_are_named_by_member():
    indicator = StructuralIndicator("x", FRAGILITY, mpi_weight=1.0, axes=BY_GENDER_AND_CITIZENSHIP)
    assert indicator.columns[(Gender.TOTAL, Citizenship.STRANIERI)] == "x_stranieri"
    assert indicator.columns[(Gender.FEMALE, Citizenship.ITALIANI)] == "x_female_italiani"


def test_structural_and_perceived_indicators_carry_their_own_weights():
    with pytest.raises(TypeError):
        PerceivedIndicator("p", mpi_weight=1.0, sensibility=0.5, vulnerability=0.1)
    with pytest.raises(TypeError):
        StructuralIndicator("s", FRAGILITY, mpi_weight=1.0, sensibility=0.5)


def test_indicator_rows_are_validated():
    with pytest.raises(ValueError):
        StructuralIndicator("x", FRAGILITY, mpi_weight=1.0, axes=(CITIZENSHIP_AXIS, GENDER_AXIS))


def test_weights_are_zero_where_a_kind_is_not_carried():
    sensibility = dict(zip(INCOME.labels, INCOME.sensibility_weights._value))
    assert sensibility["struggle"] == 0.40 and sensibility["median_income"] == 0.0


def test_the_ethics_package_imports_first():
    code = "import bdt_mobility.modules.ethics.model"
    subprocess.run([sys.executable, "-c", code], check=True)

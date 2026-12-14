"""Parameters in config_vars that are taken from the data: they must stay what the data gives."""

import pytest

pytestmark = pytest.mark.simulation


def test_income_ratio_matches_the_data():
    from bdt_mobility.model.config_vars import ETHICAL_YEAR, i_b_income_ratio
    from bdt_mobility.modules.ethics.model.groups import group_shares, income_ratio

    assert i_b_income_ratio._value == pytest.approx(income_ratio(group_shares(str(ETHICAL_YEAR))), rel=0.01)

from __future__ import annotations

from itertools import product

import numpy as np
import pytest

from bdt_mobility.model import MobilityModel, evaluate_model
from bdt_mobility.model.axis import POPULATION, Citizenship, Gender
from bdt_mobility.model.config_vars import behavioral_params, config_params, policy_params
from bdt_mobility.modules.ethics.model import (
    CASES,
    ELDERLY,
    MINORS,
    covered_zones,
    delta_mpi_map,
)

pytestmark = pytest.mark.integration

ENSEMBLE_SIZE = 10
TOTAL = dict(gender=Gender.TOTAL, citizenship=Citizenship.TOTAL)


@pytest.fixture(scope="module")
def model_and_subs():
    default_config = MobilityModel.default_config(
        config_params={**config_params, "enable_ethics": True}
    )
    default_inputs = MobilityModel.default_inputs(
        config=default_config,
        policy_params=policy_params,
        behavioral_params=behavioral_params
    )
    m = MobilityModel(
        config=default_config,
        inputs=default_inputs,
    )
    subs = evaluate_model(m, overrides=None, size=ENSEMBLE_SIZE)
    return m, subs


def test_every_case_is_built_and_exposed(model_and_subs):
    m, _ = model_and_subs
    assert set(m.ethical.outputs.delta_mpi) == set(m.expose.ethical_delta_mpi) == set(CASES)



def test_level_data_are_evaluated_without_extra_indexes(model_and_subs):
    m, subs = model_and_subs
    for case_id in CASES:
        thresholds = subs.expected_value(m.ethical.outputs.fragility_thresholds[case_id])
        assert np.all(np.diff(thresholds) > 0), case_id
        baseline = subs.labeled(m.ethical.outputs.baseline_mpi[case_id]).sel(**TOTAL).values
        modified = subs.labeled(m.ethical.outputs.modified_mpi[case_id]).sel(**TOTAL).values
        assert baseline.shape == modified.shape, case_id

def test_every_case_maps_the_delta_mpi_of_every_group(model_and_subs):
    m, subs = model_and_subs
    for case_id, delta_mpi in m.ethical.outputs.delta_mpi.items():
        axes = CASES[case_id].axes
        for members in product(*(POPULATION[a] for a in axes)):
            group = {a.name: g for a, g in zip(axes, members)}
            covered = m.ethical.outputs.covered[case_id]
            delta = delta_mpi_map(subs, delta_mpi, covered, m.in_zones, **group)
            zones = np.asarray(m.in_zones)[covered_zones(covered, **group)]
            assert set(delta) == set(zones.tolist()), f"[{case_id}] {members}"


def test_sub_models_of_a_case_can_be_evaluated(model_and_subs):
    m, _ = model_and_subs
    elderly = m.ethical.expose.elderly
    vulnerability = elderly.vulnerability
    normalized = elderly.normalized_indicators
    baseline = m.ethical.outputs.baseline_mpi[ELDERLY.name]
    subs = evaluate_model(m, overrides=None, extra_indexes=[vulnerability, normalized, baseline])
    ultra80 = {ELDERLY.axis.name: ELDERLY.labels.index("ultra80")}
    assert subs.labeled(vulnerability).sel(**TOTAL).values.mean() == pytest.approx(1.0)
    assert (subs.labeled(normalized).sel(**ultra80, **TOTAL).values > 0.0).any()
    assert (subs.labeled(baseline).sel(**TOTAL).values > 0.0).all()


def test_a_weight_override_changes_only_its_case(model_and_subs):
    m, subs = model_and_subs
    insensible = {m.inputs.i_e_sensibility_weights_minors: np.zeros(len(MINORS.labels))}
    overridden = evaluate_model(m, overrides=insensible, size=ENSEMBLE_SIZE)
    for case_id, delta_mpi in m.ethical.outputs.delta_mpi.items():
        before = subs.labeled(delta_mpi).sel(**TOTAL).values
        after = overridden.labeled(delta_mpi).sel(**TOTAL).values
        if case_id == "minors":
            assert (after <= before).all() and (after < before).any()
        else:
            np.testing.assert_array_equal(after, before)


def test_an_indicators_override_is_a_what_if(model_and_subs):
    m, subs = model_and_subs
    indicators = m.inputs.ethical_indicators["elderly"]
    more_alone = np.array(indicators.concrete_default, copy=True)
    more_alone[0, ELDERLY.labels.index("soli_65")] *= 2
    overridden = evaluate_model(m, overrides={indicators: more_alone}, size=ENSEMBLE_SIZE)
    for case_id, delta_mpi in m.ethical.outputs.delta_mpi.items():
        before = subs.labeled(delta_mpi).sel(**TOTAL).values
        after = overridden.labeled(delta_mpi).sel(**TOTAL).values
        if case_id == "elderly":
            assert not np.allclose(after, before)
        else:
            np.testing.assert_array_equal(after, before)

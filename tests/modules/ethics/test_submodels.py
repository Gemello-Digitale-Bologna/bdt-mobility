from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from civic_digital_twins.dt_model import (
    ConstIndex,
    Evaluation,
    Index,
    Scenario,
)

from bdt_mobility.model.axis import (
    AREA_AXIS,
    CITIZENSHIP_AXIS,
    ECL_AXIS,
    FRAGILITY_GROUP_AXIS,
    GENDER_AXIS,
    POPULATION_AXES,
    POPULATION_SHAPE,
    ZONE_PT_AXIS,
    AreaGroupIndex,
    CareWindowIndex,
    Citizenship,
    EclIndex,
    FragilityGroupIndex,
    Gender,
    ZonePtIndex,
)
from bdt_mobility.modules.ethics.model import (
    ELDERLY,
    INCOME,
    CareEthicalModel,
    TicketBurdenEthicalModel,
    delta_mpi_map,
    fragility_levels,
    ratio,
    yearly_indicators_index,
)
from bdt_mobility.modules.ethics.model.cases import TICKET_EXEMPT, TICKET_INCOME
from bdt_mobility.modules.ethics.model.submodels import (
    BehaviorEffectModel,
    CareTimeEffectModel,
    MpiLevelsModel,
    MpiModel,
    ProjectionModel,
    TicketBurdenEffectModel,
    VulnerabilityModel,
)
from bdt_mobility.modules.ethics.model.utils.data_loader import RESIDENTS, indicator_array

pytestmark = pytest.mark.unit

TOTAL = dict(gender=Gender.TOTAL, citizenship=Citizenship.TOTAL)


def _result(model, overrides=None, extra=()):
    scenario = Scenario(model, overrides=overrides or {})
    return Evaluation(scenario).evaluate([*model.indexes, *extra] if extra else None)


def _evaluate(model, *indexes, overrides=None, **labels):
    result = _result(model, overrides)
    return [result.labeled(i).sel(**(TOTAL | labels)).values for i in indexes]


def _area(name, values):
    """Same values for every group."""
    cells = ConstIndex(name, np.asarray(values, dtype=float), axes=(AREA_AXIS,))
    return AreaGroupIndex(f"{name} by group", cells.broadcast(*POPULATION_AXES))


def _normalized(case, name, **by_name):
    """Normalized indicators per area of ``case``, the same for every group; 0 for the indicators
    not given."""
    areas = len(next(iter(by_name.values())))
    cells = np.zeros((areas, len(case.labels), *POPULATION_SHAPE))
    for indicator, values in by_name.items():
        cells[:, case.labels.index(indicator)] = np.asarray(values, dtype=float)[:, None, None]
    return ConstIndex(name, cells, axes=(AREA_AXIS, case.axis, *POPULATION_AXES))


def _weights(case, name, **by_name):
    return Index(name, np.array([by_name.get(n, 0.0) for n in case.labels]), axes=(case.axis,))


def _care_inputs(start_h=8.0, end_h=12.0):
    return dict(
        i_p_start_time=Index("start", start_h * 3600),
        i_p_end_time=Index("end", end_h * 3600),
        i_b_p50_postponing=Index("ap", 3.0),
        i_b_p50_anticipating=Index("aa", 0.0),
        i_b_p50_postponement=Index("mp", 0.5),
        i_b_p50_anticipation=Index("ma", 0.5),
        i_e_care_start=CareWindowIndex("care start", np.array([7.0, 12.0, 15.0])),
        i_e_care_end=CareWindowIndex("care end", np.array([9.0, 13.0, 16.0])),
    )


def test_vulnerability_is_relative_to_the_mean_area():
    model = VulnerabilityModel(
        inputs=VulnerabilityModel.Inputs(
            normalized_indicators=_normalized(
                ELDERLY, "x", ultra80=[50, 100, 150], soli_65=[7, 7, 7]
            ),
            weights=_weights(ELDERLY, "w", ultra80=0.5),
        ),
        config=VulnerabilityModel.Config(case=ELDERLY),
    )
    v, score = _evaluate(model, model.outputs.vulnerability, model.expose.score)
    np.testing.assert_allclose(v, [0.5, 1.0, 1.5])
    np.testing.assert_allclose(score, [25.0, 50.0, 75.0])


def test_vulnerability_keeps_the_differences_between_groups():
    # ultra80 per area: total 50, 100; women twice the total, men half.
    cells = np.zeros((2, len(ELDERLY.labels), *POPULATION_SHAPE))
    base = np.array([50.0, 100.0])
    position = ELDERLY.labels.index("ultra80")
    cells[:, position] = base[:, None, None]
    cells[:, position, Gender.FEMALE] = 2 * base[:, None]
    cells[:, position, Gender.MALE] = base[:, None] / 2
    model = VulnerabilityModel(
        inputs=VulnerabilityModel.Inputs(
            normalized_indicators=ConstIndex(
                "x groups", cells, axes=(AREA_AXIS, ELDERLY.axis, *POPULATION_AXES)
            ),
            weights=_weights(ELDERLY, "w", ultra80=1.0),
        ),
        config=VulnerabilityModel.Config(case=ELDERLY),
    )
    (total,) = _evaluate(model, model.outputs.vulnerability)
    (women,) = _evaluate(model, model.outputs.vulnerability, gender=Gender.FEMALE)
    (men,) = _evaluate(model, model.outputs.vulnerability, gender=Gender.MALE)
    # All relative to the total's mean area, 75.
    np.testing.assert_allclose(total, base / 75)
    np.testing.assert_allclose(women, 2 * base / 75)
    np.testing.assert_allclose(men, base / 2 / 75)


def _mpi_model(k_scale):
    return MpiModel(
        inputs=MpiModel.Inputs(
            normalized_indicators=_normalized(ELDERLY, "x", care_load=[10, 20], ultra80=[100, 100]),
            effect=_area("effect", [0.5, 0.5]),
            vulnerability=_area("v", [1.0, 2.0]),
            mpi_weights=_weights(ELDERLY, "w", care_load=0.5, ultra80=0.5),
            sensibility_weights=_weights(ELDERLY, "s", care_load=1.0),
            k_scale=k_scale,
        ),
        config=MpiModel.Config(case=ELDERLY),
    )


def test_mpi_is_modified_minus_baseline():
    k_scale = Index("k", 1.0)
    model = _mpi_model(k_scale)
    result = _result(model)
    # Baseline: Σ w · x
    np.testing.assert_allclose(
        result.labeled(model.expose.baseline_mpi).sel(**TOTAL).values,
        [0.5 * 10 + 50, 0.5 * 20 + 50],
    )
    # Only care_load moves: x · (1 + k · effect · v)
    modified = result.labeled(model.expose.modified_normalized_indicators).sel(**TOTAL)
    moved, fixed = (
        modified.sel(**{ELDERLY.axis.name: ELDERLY.labels.index(name)}).values
        for name in ("care_load", "ultra80")
    )
    np.testing.assert_allclose(moved, [10 * 1.5, 20 * 2.0])
    np.testing.assert_allclose(fixed, [100, 100])
    # delta: 0.5 · x · k · effect · v
    np.testing.assert_allclose(
        result.labeled(model.outputs.delta_mpi).sel(**TOTAL).values,
        [0.5 * 10 * 0.5, 0.5 * 20 * 0.5 * 2],
    )
    (no_effect,) = _evaluate(model, model.outputs.delta_mpi, overrides={k_scale: 0.0})
    np.testing.assert_allclose(no_effect, 0.0)


def test_care_time_effect():
    model = CareTimeEffectModel(
        inputs=CareTimeEffectModel.Inputs(**_care_inputs()),
        config=CareTimeEffectModel.Config(case=ELDERLY),
    )
    result = _result(model)
    (effect,) = _evaluate(model, model.outputs.effect)
    overlap, flexibility, hours = (
        float(result.expected_value(i))
        for i in (model.expose.overlap_factor, model.expose.flexibility,
                  model.expose.median_shift_hours)
    )
    # 1h of 4h of care windows covered; flexibility (3/6 + 0) / 2; median 0.5h
    assert (overlap, flexibility, hours) == pytest.approx((0.25**0.7, 0.25, 0.5))
    assert effect == pytest.approx(0.25**0.7 * 0.75 * 0.5)


def test_care_time_effect_without_windows_uses_the_fallback():
    model = CareTimeEffectModel(
        inputs=CareTimeEffectModel.Inputs(**_care_inputs()),
        config=CareTimeEffectModel.Config(case=ELDERLY, fixed_overlap=True),
    )
    (effect,) = _evaluate(model, model.outputs.effect)
    assert effect == pytest.approx(0.2 * 0.75 * 0.5)


def _ticket_burden(income, exempt, income_ref=1.0, cost=(3.0, 8.0, 12.0, 20.0)):
    return TicketBurdenEffectModel(
        inputs=TicketBurdenEffectModel.Inputs(
            i_p_cost=EclIndex("cost", np.array(cost)),
            euro_class_split=EclIndex("split", np.full(4, 0.25)),
            income=income,
            exempt_share=exempt,
            income_ref=Index("income ref", income_ref),
        ),
        config=TicketBurdenEffectModel.Config(case=INCOME),
    )


def test_ticket_burden_per_area():
    # Band 4r–11r €: income ratio 1 -> 4–11, 2 -> 8–22, 0.5 -> 2–5.5 (half of it exempt).
    model = _ticket_burden(_area("income", [1.0, 2.0, 0.5]), _area("exempt", [0.0, 0.0, 0.5]))
    (effect,) = _evaluate(model, model.outputs.effect)
    expected = [
        (0 + 4 / 7 + 1 + 1) / 4,
        (0 + 0 + 4 / 14 + 12 / 14) / 4,
        ((3 - 2) / 3.5 + 1 + 1 + 1) / 4 * 0.5,
    ]
    np.testing.assert_allclose(effect, expected)


def test_ticket_burden_follows_the_income_of_each_group():
    # Band 2–5.5 € for foreigners (ratio 0.5), 8–22 € for Italians (ratio 2): a 6 € fee is 1 and 0.
    by_citizenship = ConstIndex(
        "by citizenship", np.array([100.0, 200.0, 50.0]), axes=(CITIZENSHIP_AXIS,)
    )
    income = AreaGroupIndex("income", by_citizenship.broadcast(AREA_AXIS, GENDER_AXIS))
    model = _ticket_burden(income, _area("exempt", [0.0]), income_ref=100.0, cost=(6.0,) * 4)
    (foreigners,) = _evaluate(model, model.outputs.effect, citizenship=Citizenship.STRANIERI)
    (italians,) = _evaluate(model, model.outputs.effect, citizenship=Citizenship.ITALIANI)
    np.testing.assert_allclose(foreigners, 1.0)
    np.testing.assert_allclose(italians, 0.0)


def test_ticket_burden_on_the_reference_band_without_reference_income():
    # No reference income: ratio 1 whatever the income, band 4–11 €.
    model = _ticket_burden(_area("income", [4.0, 6.0]), _area("exempt", [0.0, 0.0]), income_ref=0.0)
    (effect,) = _evaluate(model, model.outputs.effect)
    np.testing.assert_allclose(effect, [(0 + 4 / 7 + 1 + 1) / 4] * 2)


CROSSWALK = pd.DataFrame({"zone": [7, 7, 9], "area": [101, 102, 103], "weight": [0.5, 0.5, 1.0]})
ZONES = np.array([7, 8, 9])


def test_projection_averages_areas_over_residents_for_every_group():
    factors = {Gender.TOTAL: 1.0, Gender.MALE: 2.0, Gender.FEMALE: 3.0}
    cells = ConstIndex(
        "mpi cells",
        np.array([10.0, 30.0, 5.0])[:, None] * np.array(list(factors.values())),
        axes=(AREA_AXIS, GENDER_AXIS),
    )
    model = ProjectionModel(
        inputs=ProjectionModel.Inputs(
            area_values=AreaGroupIndex("mpi", cells.broadcast(CITIZENSHIP_AXIS))
        ),
        config=ProjectionModel.Config(
            crosswalk=CROSSWALK, zones=ZONES, areas=np.array([101, 102, 103]), name="mpi test",
            # same residents for every group
            residents=np.broadcast_to(np.array([100.0, 300.0, 50.0]).reshape(3, 1, 1), (3, *POPULATION_SHAPE)),
        ),
    )
    zone_values = _result(model).labeled(model.outputs.zone_values)
    for gender, factor in factors.items():
        np.testing.assert_allclose(
            zone_values.sel(gender=gender, citizenship=Citizenship.TOTAL).values,
            # Zone 7: half of 101 (50 residents, 10) and of 102 (150, 30); zone 8 no area
            np.array([(50 * 10.0 + 150 * 30.0) / 200, 0.0, 5.0]) * factor,
        )
    assert model.outputs.zone_values.name == "mpi test"
    np.testing.assert_array_equal(model.outputs.covered.concrete_default[:, 0, 0], [1.0, 0.0, 1.0])


def test_projection_weights_the_areas_by_share_and_residents_of_the_group():
    residents = np.ones((3, *POPULATION_SHAPE))
    residents[:, Gender.MALE] = np.array([1.0, 3.0, 1.0])[:, None]
    residents[:, Gender.FEMALE] = np.array([3.0, 1.0, 1.0])[:, None]
    model = ProjectionModel(
        inputs=ProjectionModel.Inputs(area_values=_area("mpi", [10.0, 30.0, 5.0])),
        config=ProjectionModel.Config(
            crosswalk=CROSSWALK, zones=ZONES, areas=np.array([101, 102, 103]), residents=residents
        ),
    )
    (male,) = _evaluate(model, model.outputs.zone_values, gender=Gender.MALE)
    (female,) = _evaluate(model, model.outputs.zone_values, gender=Gender.FEMALE)
    # Zone 7: (0.5·1·10 + 0.5·3·30) / (0.5·1 + 0.5·3) for men, 3 and 1 swapped for women.
    np.testing.assert_allclose(male, [25.0, 0.0, 5.0])
    np.testing.assert_allclose(female, [15.0, 0.0, 5.0])


def test_zones_without_residents_of_a_group_are_not_covered_for_it():
    residents = np.ones((3, *POPULATION_SHAPE))
    residents[2, :, Citizenship.STRANIERI] = 0.0
    model = ProjectionModel(
        inputs=ProjectionModel.Inputs(area_values=_area("mpi", [10.0, 30.0, 5.0])),
        config=ProjectionModel.Config(
            crosswalk=CROSSWALK, zones=ZONES, areas=np.array([101, 102, 103]), residents=residents
        ),
    )
    result = _result(model)
    zone_values, covered = model.outputs.zone_values, model.outputs.covered
    assert delta_mpi_map(result, zone_values, covered, ZONES) == {7: 20.0, 9: 5.0}
    assert delta_mpi_map(
        result, zone_values, covered, ZONES, citizenship=Citizenship.STRANIERI
    ) == {7: 20.0}


def test_fragility_thresholds_around_the_reference_mpi():
    case = ELDERLY
    data = _data(case, {})
    # Three areas, baseline MPI 50, 60, 70: σ 10 (ddof 1).
    weights = _weights(case, "weights", **{n: 1.0 / len(case.labels) for n in case.labels})
    model = MpiLevelsModel(
        inputs=MpiLevelsModel.Inputs(
            mpi_weights=weights, baseline_mpi=_area("baseline", [50.0, 60.0, 70.0])
        ),
        config=MpiLevelsModel.Config(case=case, data=data, year="2023", technique=ratio),
    )
    thresholds = _result(model).expected_value(model.outputs.thresholds)
    # Center 100: structural at their base 100, perceived as in the data (100 in the first area).
    np.testing.assert_allclose(thresholds, 100.0 + np.array([-10.0, -5.0, 5.0, 10.0]))
    np.testing.assert_array_equal(
        fragility_levels([80.0, 92.0, 100.0, 107.0, 115.0], thresholds), [0, 1, 2, 3, 4]
    )


def test_fragility_sigma_over_the_history_years():
    case = ELDERLY
    data = _data(case, {})
    columns = [c for c in data.columns if c not in ("codice_area_statistica", "anno", "residenti")]
    data.loc[data["anno"] == "2022", columns] = 200.0
    weights = _weights(case, "weights", **{n: 1.0 / len(case.labels) for n in case.labels})
    model = MpiLevelsModel(
        inputs=MpiLevelsModel.Inputs(
            mpi_weights=weights, baseline_mpi=_area("baseline", [0.0, 0.0, 0.0])
        ),
        config=MpiLevelsModel.Config(
            case=case, data=data, year="2023", technique=ratio, history_years=("2022", "2023")
        ),
    )
    thresholds = _result(model).expected_value(model.outputs.thresholds)
    # Half structural (100 · x / 110, ref 2023), half perceived (x): MPI = x · (100 / 110 + 1) / 2.
    x = np.array([100.0, 110.0, 120.0, 200.0, 200.0, 200.0])
    sigma = np.std(x * (100 / 110 + 1) / 2, ddof=1)
    np.testing.assert_allclose(thresholds, 100.0 + sigma * np.array([-1.0, -0.5, 0.5, 1.0]))


def _data(case, columns):
    """Indicator columns of ``case`` on 3 areas in 2022 and 2023, 1 resident each; ``columns`` by
    name, the others 100 + 10 · area."""
    names = {c for i in case.indicators for c in i.columns.values()}
    rows = []
    for year in ("2022", "2023"):
        for k, area in enumerate((101, 102, 103)):
            row = {"codice_area_statistica": area, "anno": year}
            row |= dict.fromkeys(RESIDENTS.columns.values(), 1)
            row |= {c: columns.get(c, 100.0 + 10.0 * k) for c in names}
            rows.append(row)
    return pd.DataFrame(rows)


def _case_config(case, data):
    return dict(case=case, data=data, year="2023", crosswalk=CROSSWALK, zones=ZONES)


def test_care_model_projects_every_group_on_zones():
    k_scale = Index("k", 1.0)
    data = _data(ELDERLY, {})
    indicators = yearly_indicators_index(ELDERLY, data, "2023")
    inputs = CareEthicalModel.Inputs(
        **_care_inputs(),
        indicators=indicators,
        i_e_mpi_weights=ELDERLY.mpi_weights,
        i_e_vulnerability_weights=ELDERLY.vulnerability_weights,
        i_e_sensibility_weights=ELDERLY.sensibility_weights,
        i_e_k_scale=k_scale,
    )
    model = CareEthicalModel(
        inputs=inputs,
        config=CareEthicalModel.Config(**_case_config(ELDERLY, data), fixed_overlap=True),
    )
    result = _result(model)
    delta_mpi = result.labeled(model.outputs.delta_mpi)
    delta = delta_mpi.sel(**TOTAL).values
    assert (delta[[0, 2]] > 0).all() and delta[1] == 0.0
    # Elderly has no citizenship axis: every citizenship reads the gender value.
    female = delta_mpi.sel(gender=Gender.FEMALE)
    np.testing.assert_allclose(
        female.sel(citizenship=Citizenship.STRANIERI).values,
        female.sel(citizenship=Citizenship.TOTAL).values,
    )
    # Zone 8 has no statistical area.
    covered = model.outputs.covered
    assert delta_mpi_map(result, model.outputs.delta_mpi, covered, ZONES) == {
        7: delta[0],
        9: delta[2],
    }

    # k_scale and the weights are model inputs: a scenario can override them.
    (no_effect,) = _evaluate(model, model.outputs.delta_mpi, overrides={k_scale: 0.0})
    np.testing.assert_allclose(no_effect, 0.0)
    insensible = {ELDERLY.sensibility_weights: np.zeros(len(ELDERLY.labels))}
    (unmoved,) = _evaluate(model, model.outputs.delta_mpi, overrides=insensible)
    np.testing.assert_allclose(unmoved, 0.0)

    # The normalization is picked in the config.
    by_ratio = CareEthicalModel(
        inputs=inputs,
        config=CareEthicalModel.Config(
            **_case_config(ELDERLY, data), fixed_overlap=True, normalization=ratio
        ),
    )
    (with_ratio,) = _evaluate(by_ratio, by_ratio.outputs.delta_mpi)
    assert np.isfinite(with_ratio).all() and not np.allclose(with_ratio, delta)

    # What if: twice the elderly living alone in the third area, on the same normalization.
    more_alone = indicator_array(ELDERLY, data, "2023").copy()
    more_alone[2, ELDERLY.labels.index("soli_65")] *= 2
    (what_if,) = _evaluate(model, model.outputs.delta_mpi, overrides={indicators: more_alone})
    assert what_if[2] > delta[2]

    # The results of the sub-models are exposed: their indexes can be evaluated too.
    vulnerability = model.expose.vulnerability
    extra = _result(model, extra=[vulnerability])
    assert extra.labeled(vulnerability).sel(**TOTAL).values.mean() == pytest.approx(1.0)

    # Residents per zone: Σ share · residents, 1 per area; zone 8 has none.
    zone_residents = model.expose.zone_residents
    np.testing.assert_allclose(
        _result(model, extra=[zone_residents]).labeled(zone_residents).sel(**TOTAL).values,
        [1.0, 0.0, 1.0],
    )


def test_income_model_moves_with_the_ticket_cost():
    # Reference income 50 in 2023 (100 in 2022, left out): ratio 1, band 4–11 €, cost 6 inside it.
    income_columns = list(TICKET_INCOME.columns.values())
    data = _data(INCOME, {c: 50.0 for c in income_columns} | {TICKET_EXEMPT.name: 0.0})
    data.loc[data["anno"] == "2022", income_columns] = 100.0
    cost = EclIndex("cost", np.full(4, 6.0))
    model = TicketBurdenEthicalModel(
        inputs=TicketBurdenEthicalModel.Inputs(
            i_p_cost=cost,
            euro_class_split=EclIndex("split", np.full(4, 0.25)),
            indicators=yearly_indicators_index(INCOME, data, "2023"),
            i_e_mpi_weights=INCOME.mpi_weights,
            i_e_sensibility_weights=INCOME.sensibility_weights,
            i_e_k_scale=Index("k", 1.0),
        ),
        config=TicketBurdenEthicalModel.Config(**_case_config(INCOME, data)),
    )
    (delta,) = _evaluate(model, model.outputs.delta_mpi)
    (free,) = _evaluate(model, model.outputs.delta_mpi, overrides={cost: np.zeros(4)})
    assert (delta[[0, 2]] > 0).all()
    np.testing.assert_allclose(free, 0.0)


def test_typed_indexes_reject_a_wrong_broadcast():
    per_area = ConstIndex("per area", np.ones(3), axes=(AREA_AXIS,))
    with pytest.raises(ValueError):
        AreaGroupIndex("missing group axes", per_area * 2.0)


def _behavior_effect(flag=(0.0, 1.0), lost_harm=1.0, forced_harm=0.0, **shares):
    # Group 0 is outside the case and has its own numbers, which must not count. Shares per trip
    # of 50 and 100 daily trips: 40 of 100 pay, 20 shift, 10 + 10 switch, 10 are lost.
    per_group = lambda name, values: FragilityGroupIndex(name, np.asarray(values, dtype=float))  # noqa: E731
    inputs = dict(
        group_drivers=per_group("drivers", [50.0, 100.0]),
        paid_share_euro_class=Index(
            "paid", np.array([[1.0, 0.0], [0.4, 0.0]]), axes=(FRAGILITY_GROUP_AXIS, ECL_AXIS)
        ),
        # 30 of the 40 payers have no alternative
        forced_share_euro_class=Index(
            "forced", np.array([[1.0, 0.0], [0.3, 0.0]]), axes=(FRAGILITY_GROUP_AXIS, ECL_AXIS)
        ),
        time_shifted_share=per_group("time", [0.0, 0.2]),
        mode_shifted_share_zone=Index(
            "mode", np.array([[0.0, 0.0], [0.1, 0.1]]), axes=(FRAGILITY_GROUP_AXIS, ZONE_PT_AXIS)
        ),
        lost_share=per_group("lost", [0.0, 0.1]),
        exposure=ConstIndex("exposure", 1.0),
    )
    inputs.update(shares)
    return BehaviorEffectModel(
        inputs=BehaviorEffectModel.Inputs(
            **inputs,
            pt_extra_minutes=ZonePtIndex("extra", np.array([30.0, 120.0])),
            i_p_cost=EclIndex("cost", np.array([8.0, 3.0])),
            income=_area("income", [5.5, 8.25]),
            income_ref=Index("income ref", 5.5),
            i_b_p50_postponement=Index("mp", 0.5),
            i_b_p50_anticipation=Index("ma", 0.5),
            i_e_forced_harm=Index("forced harm", forced_harm),
            i_e_lost_harm=Index("lost harm", lost_harm),
            i_e_max_extra_pt_time=Index("max extra", 60.0),
        ),
        config=BehaviorEffectModel.Config(case=INCOME, flag=np.array(flag)),
    )


def test_behavior_effect_is_the_expected_harm_per_trip():
    model = _behavior_effect()
    (effect,) = _evaluate(model, model.outputs.effect)
    # 8 € fee on bands 4–11 and 6–16.5 € for 40 payers; 20 shifted 0.5h/6h; 10 + 10 mode-shifted
    # at 30/60 and 1; 10 lost at 1
    rest = 20 / 100 * 0.5 / 6 + (10 * 0.5 + 10 * 1.0) / 100 + 10 / 100
    expected = [40 / 100 * (8 - 4) / 7 + rest, 40 / 100 * (8 - 6) / 10.5 + rest]
    np.testing.assert_allclose(effect, expected)


def test_behavior_effect_is_zero_without_trips_of_the_case():
    model = _behavior_effect(flag=(0.0, 0.0))
    (effect,) = _evaluate(model, model.outputs.effect)
    np.testing.assert_allclose(effect, 0.0)


def test_behavior_effect_grows_with_the_harm_of_a_lost_trip():
    models = (_behavior_effect(lost_harm=0.0), _behavior_effect())
    low, high = (_evaluate(m, m.outputs.effect)[0] for m in models)
    np.testing.assert_allclose(high - low, 10 / 100)


def test_forced_payers_have_at_least_the_forced_harm():
    base, forced = _behavior_effect(), _behavior_effect(forced_harm=0.5)
    (low,), (high,) = (_evaluate(m, m.outputs.effect) for m in (base, forced))
    # Burden 4/7 is already above 0.5; 2/10.5 is topped up for the 30 forced payers only
    expected = np.broadcast_to([0.0, 30 / 100 * (0.5 - 2 / 10.5)], np.shape(high))
    np.testing.assert_allclose(high - low, expected, atol=1e-12)


def test_behavior_effect_per_area_weighs_groups_by_area_and_scales_by_exposure():
    # Two case groups; area 0 all group 1 (lost 0.1), area 1 half and half (group 2 lost 0.3).
    # Nothing else happens. Area 1 drives half as much into the ZOI.
    model = _behavior_effect(
        flag=(0.0, 1.0, 1.0),
        group_drivers=ConstIndex(
            "make-up", np.array([[0.5, 0.0], [0.5, 0.5], [0.0, 0.5]]), axes=(FRAGILITY_GROUP_AXIS, AREA_AXIS)
        ),
        paid_share_euro_class=ConstIndex("paid", np.zeros((3, 2)), axes=(FRAGILITY_GROUP_AXIS, ECL_AXIS)),
        forced_share_euro_class=ConstIndex(
            "forced", np.zeros((3, 2)), axes=(FRAGILITY_GROUP_AXIS, ECL_AXIS)
        ),
        time_shifted_share=FragilityGroupIndex("time", np.zeros(3)),
        mode_shifted_share_zone=ConstIndex("mode", np.zeros((3, 2)), axes=(FRAGILITY_GROUP_AXIS, ZONE_PT_AXIS)),
        lost_share=ConstIndex(
            "lost", np.array([[0.9, 0.9], [0.1, 0.1], [0.3, 0.3]]), axes=(FRAGILITY_GROUP_AXIS, AREA_AXIS)
        ),
        exposure=ConstIndex("exposure", np.array([1.0, 0.5]), axes=(AREA_AXIS,)),
    )
    (effect,) = _evaluate(model, model.outputs.effect)
    effect = np.asarray(effect)
    # Same for every gender × citizenship cell; area axis last
    np.testing.assert_allclose(effect[..., 0], 0.1)
    np.testing.assert_allclose(effect[..., 1], 0.5 * (0.1 + 0.3) / 2)

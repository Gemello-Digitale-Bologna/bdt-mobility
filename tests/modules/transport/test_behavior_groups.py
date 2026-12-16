import numpy as np
import pandas as pd
import pytest
from civic_digital_twins.dt_model import (
    ConstTimeseriesIndex,
    DistributionEnsemble,
    Evaluation,
    Index,
    NumpyBackend,
    Scenario,
)

from bdt_mobility.model.axis import (
    FRAGILITY_GROUP_AXIS,
    ZONE_PT_AXIS,
    CareWindowIndex,
    EclIndex,
    FragilityGroupIndex,
    ZonePtIndex,
)
from bdt_mobility.modules.ethics.model.groups import GROUP_LABELS, NON_FRAGILE_WEIGHTS, group_flag
from bdt_mobility.modules.transport.model import (
    ParallelBehaviorModel,
    PolicyWindowModel,
    SequentialBehaviorModel,
    ts_b_choose,
)

pytestmark = pytest.mark.unit

MODELS = (ParallelBehaviorModel, SequentialBehaviorModel)
POLICIES = ("cordon-based", "area-based")
BEHAVIORS = ("rigid", "anticipating", "postponing", "mode_shifted", "lost")
EXEMPTED = 0.15
COST = np.array([5.0 - e * 0.25 for e in range(7)])
SPLIT = np.array([0.05, 0.05, 0.1, 0.1, 0.2, 0.3, 0.2])
P50_COST = 7.5
INCOME_RATIO = 0.4
SPREAD_WEIGHTS = np.full(8, 1 / 8)
# Share of the inflow from each of the 3 PT zones
ZONES = np.array([0.5, 0.3, 0.2])
# 5-min steps: 08:00 in a care window, 19:00 outside; both in the policy window
T_CARE, T_FREE = 96, 228
G = {label: i for i, label in enumerate(GROUP_LABELS)}
# config_vars defaults of the per-case parameters
CASE_DEFAULTS = dict(
    cost_multiplier_minors=1.0,
    cost_multiplier_elderly=1.0,
    unskippable_income=0.0,
    unskippable_minors=1.0,
    unskippable_elderly=0.3,
    unmovable_income=0.0,
    unmovable_minors=1.0,
    unmovable_elderly=0.0,
)


def _build(
    cls,
    policy,
    weights=NON_FRAGILE_WEIGHTS,
    elasticity=1.0,
    unavoidable=0.3,
    cost=COST,
    care=((7.0, 12.0, 15.0), (9.0, 13.0, 16.0)),
    zone_proportions=None,
    **case,
):
    """``case`` overrides the per-case parameters of :data:`CASE_DEFAULTS` (names without ``i_b_``)."""
    case = {**CASE_DEFAULTS, "unskippable_elderly": unavoidable, **case}
    ts = ConstTimeseriesIndex(
        "time range",
        np.array(
            [
                (t - pd.Timestamp("00:00:00")).total_seconds()
                for t in pd.date_range("00:00:00", periods=288, freq="5min")
            ]
        ),
    )
    start, end = Index("start", 7.5 * 3600), Index("end", 19.5 * 3600)
    window = PolicyWindowModel(
        PolicyWindowModel.Inputs(ts=ts, i_p_start_time=start, i_p_end_time=end)
    )
    inputs = cls.Inputs(
        ts=ts,
        delta_from_start=window.outputs.delta_from_start,
        delta_to_end=window.outputs.delta_to_end,
        i_p_start_time=start,
        i_p_end_time=end,
        i_p_fraction_exempted=Index("exempted", EXEMPTED),
        i_p_cost=EclIndex("cost", np.asarray(cost, dtype=float)),
        i_b_p50_cost=Index("p50 cost", P50_COST),
        i_b_p50_anticipating=Index("p50 anticipating", 0.25),
        i_b_p50_postponing=Index("p50 postponing", 0.5),
        i_b_pt_capillarity=Index("capillarity", 4.5),
        i_b_pt_frequency=Index("frequency", -1.45),
        i_b_pt_cost=Index("pt cost", -0.3),
        i_b_pt_time=Index("pt time", 0.034),
        i_p_pt_capillarity_modification=Index("m capillarity", 0.0),
        i_p_pt_frequency_modification=Index("m frequency", 0.0),
        i_p_pt_cost_modification=Index("m cost", 0.0),
        i_p_pt_time_modification=Index("m time", 0.0),
        euro_class_split=EclIndex("split", SPLIT),
        pt_capillarity=ZonePtIndex("pt capillarity", np.array([0.1, 0.3, 0.5])),
        pt_frequency=ZonePtIndex("pt frequency", np.array([0.2, 0.4, 0.1])),
        pt_avg_cost=ZonePtIndex("pt avg cost", np.array([1.5, 2.0, 3.0])),
        pt_avg_time_diff=ZonePtIndex("pt time diff", np.array([-10.0, -20.0, -5.0])),
        group_zone_proportions=(
            ZonePtIndex("zone proportions", ZONES) if zone_proportions is None
            else Index(
                "group zone proportions", zone_proportions,
                axes=(FRAGILITY_GROUP_AXIS, ZONE_PT_AXIS),
            )
        ),
        group_weights=FragilityGroupIndex("weights", np.asarray(weights, dtype=float)),
        group_income=FragilityGroupIndex("income", group_flag("income")),
        group_minors=FragilityGroupIndex("minors", group_flag("minors")),
        group_elderly=FragilityGroupIndex("elderly", group_flag("elderly")),
        i_b_income_ratio=Index("income ratio", INCOME_RATIO),
        i_b_income_elasticity=Index("elasticity", elasticity),
        **{f"i_b_{name}": Index(name, value) for name, value in case.items()},
        i_e_care_start=CareWindowIndex("care start", np.array(care[0])),
        i_e_care_end=CareWindowIndex("care end", np.array(care[1])),
    )
    return cls(inputs=inputs, config=cls.Config(policy=policy, modal_shift_option="lpt"))


def _run(model):
    scenario = Scenario(model)
    return Evaluation(scenario).evaluate(
        ensemble=DistributionEnsemble(scenario, size=1),
        functions={"ts_b_choose": NumpyBackend.adapt(ts_b_choose)},
        backend=NumpyBackend,
    )


def _get(result, index, *dims):
    """Values of ``index`` with axes in ``dims`` order (by axis name), size-1 axes broadcast."""
    labeled = result.labeled(index)
    values = np.moveaxis(
        np.asarray(labeled.values), [labeled.dims.index(d) for d in dims], range(len(dims))
    )
    return values


def _groups(result, model, behavior):
    """(group, time) fraction of a behaviour."""
    index = getattr(model.outputs, f"fraction_{behavior}_group")
    return np.broadcast_to(_get(result, index, "fragility groups", "time"), (8, 288))


def _aggregate(result, model, behavior):
    return np.broadcast_to(
        np.asarray(result.expected_value(getattr(model.outputs, f"fraction_{behavior}"))), (288,)
    )


# Values of the model before fragility groups, at 08:00, 12:30 and 19:00
PRE_GROUPS = {
    ("ParallelBehaviorModel", "cordon-based"): {
        "rigid": [0.52876223211985, 0.5580955872311216, 0.454031798689651],
        "mode_shifted": [0.07455820118622458, 0.08140223657261325, 0.06091967334538652],
        "lost": [0.1636181252968335, 0.21048986688595964, 0.11115837588722823],
    },
    ("ParallelBehaviorModel", "area-based"): {
        "rigid": [0.5570792628217043, 0.5580955872316661, 0.45403179868965093],
        "mode_shifted": [0.08106993314319894, 0.08140223657281798, 0.06091967334538652],
        "lost": [0.2026881450219243, 0.21049001591768768, 0.11115837588722938],
    },
    ("SequentialBehaviorModel", "cordon-based"): {
        "rigid": [0.5884341094668659] * 3,
        "mode_shifted": [0.03969056321399039, 0.051060732742078965, 0.02696485207193558],
        "lost": [0.1636181252968336, 0.21048986688595966, 0.11115837588722821],
    },
    ("SequentialBehaviorModel", "area-based"): {
        "rigid": [0.5884341094668659] * 3,
        "mode_shifted": [0.04916818731497121, 0.051060768894266945, 0.02696485207193587],
        "lost": [0.20268814502192434, 0.21049001591768773, 0.11115837588722943],
    },
}


@pytest.mark.parametrize("cls", MODELS)
@pytest.mark.parametrize("policy", POLICIES)
def test_non_fragile_reproduces_the_model_before_groups(cls, policy):
    model = _build(cls, policy)
    result = _run(model)
    for behavior, expected in PRE_GROUPS[(cls.__name__, policy)].items():
        actual = _aggregate(result, model, behavior)[[T_CARE, 150, T_FREE]]
        np.testing.assert_allclose(actual, expected, rtol=1e-12, err_msg=behavior)


@pytest.mark.parametrize("cls", MODELS)
@pytest.mark.parametrize("policy", POLICIES)
def test_fractions_add_up_per_group_inside_the_policy_window(cls, policy):
    model = _build(cls, policy, weights=SPREAD_WEIGHTS)
    result = _run(model)
    total = sum(_groups(result, model, b) for b in BEHAVIORS)
    np.testing.assert_allclose(total[:, 91:234], 1 - EXEMPTED, atol=1e-9)


@pytest.mark.parametrize("cls", MODELS)
def test_aggregate_is_the_weighted_mix_of_group_fractions(cls):
    model = _build(cls, "cordon-based", weights=SPREAD_WEIGHTS)
    result = _run(model)
    for behavior in BEHAVIORS:
        mixed = (_groups(result, model, behavior) * SPREAD_WEIGHTS[:, None]).sum(axis=0)
        np.testing.assert_allclose(_aggregate(result, model, behavior), mixed, atol=1e-12)


@pytest.mark.parametrize("cls", MODELS)
def test_neutral_modifications_make_every_group_non_fragile(cls):
    # every case neutral: multipliers 1 (elasticity 0), no unskippable nor unmovable trips
    model = _build(
        cls,
        "cordon-based",
        weights=SPREAD_WEIGHTS,
        elasticity=0.0,
        unavoidable=0.0,
        unskippable_minors=0.0,
        unmovable_minors=0.0,
    )
    result = _run(model)
    for behavior in BEHAVIORS:
        groups = _groups(result, model, behavior)
        np.testing.assert_allclose(groups, np.broadcast_to(groups[0], groups.shape), atol=1e-12)


@pytest.mark.parametrize("cls", MODELS)
def test_income_fragile_are_less_rigid(cls):
    model = _build(cls, "cordon-based", weights=SPREAD_WEIGHTS)
    rigid = _groups(_run(model), model, "rigid")
    assert rigid[G["income"], T_FREE] < rigid[G["non_fragile"], T_FREE]


@pytest.mark.parametrize("cls", MODELS)
def test_elderly_rigid_share_has_a_floor(cls):
    model = _build(
        cls, "cordon-based", weights=SPREAD_WEIGHTS, cost=np.full(7, 1e6), unavoidable=0.3
    )
    result = _run(model)
    rigid, lost = _groups(result, model, "rigid"), _groups(result, model, "lost")
    assert rigid[G["non_fragile"], T_FREE] == pytest.approx(0.0, abs=1e-12)
    assert rigid[G["elderly"], T_FREE] > 0.0
    assert lost[G["elderly"], T_FREE] < lost[G["non_fragile"], T_FREE]


@pytest.mark.parametrize("cls", MODELS)
def test_forced_payers_are_the_unskippable_trips_unwilling_to_pay(cls):
    def forced(cost=COST):
        model = _build(cls, "cordon-based", weights=SPREAD_WEIGHTS, unavoidable=0.3, cost=cost)
        index = model.expose.forced_share_euro_class
        return _get(_run(model), index, "fragility groups", "euro class level", "time")

    share = forced()
    willing = 0.5 ** (COST / P50_COST)
    expected = SPLIT * 0.3 * (1 - willing) / (SPLIT * (0.3 + 0.7 * willing)).sum()
    np.testing.assert_allclose(share[G["elderly"], :, T_FREE], expected, rtol=1e-12)
    # Minors have no choice in the care windows only; nobody else is forced, nor without a fee
    np.testing.assert_allclose(share[G["minors"], :, T_CARE], SPLIT * (1 - willing), rtol=1e-12)
    np.testing.assert_allclose(share[G["minors"], :, T_FREE], 0.0, atol=1e-12)
    np.testing.assert_allclose(share[G["non_fragile"]], 0.0, atol=1e-12)
    np.testing.assert_allclose(forced(np.zeros(7)), 0.0, atol=1e-12)


def test_elderly_and_income_compose_on_the_rigid_probability():
    model = _build(
        ParallelBehaviorModel,
        "cordon-based",
        weights=SPREAD_WEIGHTS,
        elasticity=1.0,
        unavoidable=0.3,
    )
    p = _get(
        _run(model),
        model.expose.fraction_p_rigid_euro_class,
        "fragility groups",
        "euro class level",
        "time",
    )
    expected = 0.3 + 0.7 * 0.5 ** (COST / (P50_COST * INCOME_RATIO))
    np.testing.assert_allclose(p[G["income+elderly"], :, T_FREE], expected, rtol=1e-12)


@pytest.mark.parametrize("cls", MODELS)
@pytest.mark.parametrize("policy", POLICIES)
def test_minors_cannot_drop_nor_shift_in_care_windows(cls, policy):
    model = _build(cls, policy, weights=SPREAD_WEIGHTS, elasticity=0.0, unavoidable=0.0)
    result = _run(model)
    for behavior in ("anticipating", "postponing", "lost"):
        assert _groups(result, model, behavior)[G["minors"], T_CARE] == pytest.approx(
            0.0, abs=1e-12
        ), behavior
    for behavior in BEHAVIORS:
        groups = _groups(result, model, behavior)
        assert groups[G["minors"], T_FREE] == pytest.approx(
            groups[G["non_fragile"], T_FREE], abs=1e-12
        ), behavior


@pytest.mark.parametrize("cls", MODELS)
@pytest.mark.parametrize("policy", POLICIES)
def test_euro_classes_add_up_to_the_rigid_fraction(cls, policy):
    model = _build(cls, policy, weights=SPREAD_WEIGHTS)
    result = _run(model)
    by_class = _get(result, model.outputs.fraction_rigid_euro_class, "euro class level")
    np.testing.assert_allclose(
        np.broadcast_to(by_class.sum(axis=0), (288,)),
        _aggregate(result, model, "rigid"),
        atol=1e-12,
    )


def test_partial_minors_shares_apply_inside_the_care_windows_only():
    # huge fee: the fee-driven paying share is ~0, what's left is the floor
    model = _build(
        ParallelBehaviorModel,
        "cordon-based",
        weights=SPREAD_WEIGHTS,
        cost=np.full(7, 1e6),
        unskippable_minors=0.5,
        unmovable_minors=0.5,
    )
    result = _run(model)
    p_rigid = _get(result, model.expose.fraction_p_rigid, "fragility groups", "time")
    assert p_rigid[G["minors"], T_CARE] == pytest.approx(0.5, abs=1e-12)
    assert p_rigid[G["minors"], T_FREE] == pytest.approx(0.0, abs=1e-12)
    # cases combine as independent shares: 1 - (1 - 0.5)(1 - 0.3)
    assert p_rigid[G["minors+elderly"], T_CARE] == pytest.approx(0.65, abs=1e-12)
    for behavior in ("anticipating", "postponing"):
        p = _get(result, getattr(model.expose, f"fraction_p_{behavior}"), "fragility groups", "time")
        assert p[G["minors"], T_CARE] == pytest.approx(0.5 * p[G["non_fragile"], T_CARE], abs=1e-12)
        assert p[G["minors"], T_FREE] == pytest.approx(p[G["non_fragile"], T_FREE], abs=1e-12)


@pytest.mark.parametrize("cls", MODELS)
def test_a_cost_multiplier_changes_only_the_groups_with_its_flag(cls):
    base_model = _build(cls, "cordon-based", weights=SPREAD_WEIGHTS)
    base = _groups(_run(base_model), base_model, "rigid")
    model = _build(cls, "cordon-based", weights=SPREAD_WEIGHTS, cost_multiplier_elderly=0.5)
    rigid = _groups(_run(model), model, "rigid")
    elderly = group_flag("elderly").astype(bool)
    np.testing.assert_allclose(rigid[~elderly], base[~elderly], atol=1e-12)
    assert (rigid[elderly, T_FREE] < base[elderly, T_FREE]).all()


@pytest.mark.parametrize("cls", MODELS)
def test_one_origin_distribution_for_every_group_matches_the_shared_one(cls):
    shared = _run(m_shared := _build(cls, "cordon-based", weights=SPREAD_WEIGHTS))
    per_group = _run(m_per_group := _build(
        cls, "cordon-based", weights=SPREAD_WEIGHTS, zone_proportions=np.tile(ZONES, (8, 1))
    ))
    for behavior in BEHAVIORS:
        np.testing.assert_allclose(
            _aggregate(per_group, m_per_group, behavior),
            _aggregate(shared, m_shared, behavior),
            atol=1e-12,
        )


@pytest.mark.parametrize("cls", MODELS)
def test_each_group_takes_the_behavior_of_its_own_origin_zones(cls):
    # Non-fragile drivers all from zone 2, the others spread like the inflow
    proportions = np.tile(ZONES, (8, 1))
    proportions[G[GROUP_LABELS[0]]] = [0.0, 0.0, 1.0]
    model = _build(cls, "cordon-based", weights=SPREAD_WEIGHTS, zone_proportions=proportions)
    result = _run(model)
    per_zone = _get(result, model.outputs.fraction_mode_shifted_zone,
                    "fragility groups", "public transport zones", "time")
    group = _groups(result, model, "mode_shifted")
    np.testing.assert_allclose(group[0], per_zone[0, 2], atol=1e-12)
    np.testing.assert_allclose(group[1], (per_zone[1] * ZONES[:, None]).sum(axis=0), atol=1e-12)


def test_missing_crosswalk_says_how_to_fix(tmp_path, monkeypatch):
    import geopandas as gpd
    from shapely.geometry import box

    from bdt_mobility.model import fragility
    from bdt_mobility.utils.paths import PathRegistry

    aree = gpd.GeoDataFrame({"index": [0], "id_zone": [1], "type_zoi": ["inside"]},
                            geometry=[box(0, 0, 1, 1)], crs="EPSG:4326")
    monkeypatch.setattr(PathRegistry, "MAP_AS_ZONEPUMS", tmp_path / "missing.parquet")
    with pytest.raises(FileNotFoundError, match="ethics extraction step 02"):
        fragility.origin_group_weights(aree, pd.DataFrame({"index": [0], "flow": [1.0]}), [0])

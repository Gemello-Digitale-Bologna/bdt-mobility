"""Regression tests for MobilityModel.

Expected values were captured with RANDOM_SEED=42, ENSEMBLE_SIZE=20, using the
default model configuration (policy='cordon-based', decision_strategy='parallel',
time_shift_strategy='flexible', modal_shift_option='lpt') with the ethics module enabled.

The expected values depend on both the model and the extracted data. Extraction is
deterministic, so re-running it on the same inputs reproduces them; when the model logic,
the extraction code or the input dataitems change intentionally, refresh them by running:
    uv run python tests/simulation/test_model.py --capture
"""

import sys

import numpy as np
import pytest

pytestmark = pytest.mark.simulation

# Representative zones with non-zero traffic data (some zones have none, e.g. 29, 30, 31).
SPOT_CHECK_ZONES = [0, 2, 3, 4]


def _zone_values(evals, index, zone):
    values = np.asarray(evals.expected_value(index))
    return values[zone, ...]


# ---------------------------------------------------------------------------
# KPI regression (snapshot)
# ---------------------------------------------------------------------------

EXPECTED_KPIS = {
    "Base inflow [veh/day]": 178696,
    "Mode-shifted inflow [veh/day]": 11134,
    "Inflow difference [veh/day]": -36631,
    "Lost inflow [veh/day]": 25488,
    "Modified inflow [veh/day]": 142065,
    "Time-shifted inflow [veh/day]": 5870,
    "Base traffic [max veh]": 15095,
    "Modified traffic [max veh]": 13815,
    "Traffic difference [max veh]": -1280,
    "Paying inflow [veh/day]": 73234,
    "Average cost [€/day]": 3.91,
    "Collected fees [€/day]": 286583.68,
    "Base emissions [NOx gr/day]": 1072659,
    "Emissions [NOx gr/day]": 998184,
    "Emissions difference [NOx gr/day]": -74475,
}


def test_kpi_values(_model_run):
    _, _, kpis = _model_run
    for name, expected in EXPECTED_KPIS.items():
        actual = kpis[name]
        if isinstance(expected, float):
            tol = abs(expected) * 0.01
            ok = abs(actual - expected) <= tol
        else:
            ok = abs(actual - expected) <= max(1, abs(expected) // 100)
        assert ok, f"KPI '{name}': expected {expected}, got {actual}"


# ---------------------------------------------------------------------------
# Invariants: non-negativity
# ---------------------------------------------------------------------------


def test_global_timeseries_non_negative(_model_run):
    m, evals, _ = _model_run
    for name in [
        "I_traffic",
        "I_modified_traffic",
        "I_modified_inflow",
        "TS_inflow",
        "TS_starting",
    ]:
        arr = evals[getattr(m, name)]
        assert arr.min() >= -1e-6, f"{name} has negative values (min={arr.min():.4f})"


def test_zone_timeseries_non_negative(_model_run):
    m, evals, _ = _model_run
    for zone_position, zone in enumerate(m.in_zones):
        for idx, label in [
            (m.TS_inflow_zone, "TS_inflow_zone"),
            (m.I_modified_inflow_zone, "I_modified_inflow_zone"),
            (m.TS_traffic_zone, "TS_traffic_zone"),
            (m.I_modified_traffic_zone, "I_modified_traffic_zone"),
        ]:
            arr = _zone_values(evals, idx, zone_position)
            assert arr.min() >= -1e-6, (
                f"zone {zone} {label} has negative values (min={arr.min():.4f})"
            )


# ---------------------------------------------------------------------------
# Invariants: policy reduces inflow and traffic
# ---------------------------------------------------------------------------


def test_modified_inflow_le_base(_model_run):
    _, _, kpis = _model_run
    assert kpis["Modified inflow [veh/day]"] <= kpis["Base inflow [veh/day]"], (
        "Modified inflow exceeds base inflow"
    )


def test_modified_traffic_le_base(_model_run):
    _, _, kpis = _model_run
    assert kpis["Modified traffic [max veh]"] <= kpis["Base traffic [max veh]"], (
        "Modified peak traffic exceeds base peak traffic"
    )


def test_zone_modified_inflow_le_base(_model_run):
    m, evals, _ = _model_run
    for zone_position, zone in enumerate(m.in_zones):
        base = float(_zone_values(evals, m.TS_inflow_zone, zone_position).mean())
        mod = float(_zone_values(evals, m.I_modified_inflow_zone, zone_position).mean())
        assert mod <= base + 1e-6, (
            f"zone {zone}: modified mean inflow ({mod:.4f}) > base ({base:.4f})"
        )


# ---------------------------------------------------------------------------
# Invariants: timeseries shape
# ---------------------------------------------------------------------------


def test_global_timeseries_shape(_model_run):
    m, evals, _ = _model_run
    T = 288  # 5-min intervals over 24h
    for name in [
        "I_traffic",
        "I_modified_traffic",
        "I_modified_inflow",
        "TS_inflow",
        "TS_starting",
    ]:
        arr = evals[getattr(m, name)]
        assert arr.shape[-1] == T, f"{name}: expected last dim {T}, got {arr.shape}"


def test_zone_timeseries_shape(_model_run):
    m, evals, _ = _model_run
    T = 288
    for zone_position, zone in enumerate(m.in_zones):
        for idx, label in [
            (m.TS_inflow_zone, "TS_inflow_zone"),
            (m.TS_traffic_zone, "TS_traffic_zone"),
        ]:
            arr = _zone_values(evals, idx, zone_position)
            assert arr.shape[-1] == T, (
                f"zone {zone} {label}: expected last dim {T}, got {arr.shape}"
            )


# ---------------------------------------------------------------------------
# Invariants: zone inflow composition (inside + outside == total)
# ---------------------------------------------------------------------------


def test_zone_inflow_composition(_model_run):
    m, evals, _ = _model_run
    for zone_position, zone in enumerate(m.in_zones):
        inside = _zone_values(evals, m.TS_inflow_zone_from_inside, zone_position)
        outside = _zone_values(evals, m.TS_inflow_zone_from_outside, zone_position)
        total = _zone_values(evals, m.TS_inflow_zone, zone_position)
        diff = np.max(np.abs((inside + outside) - total))
        assert diff < 1e-6, f"zone {zone}: inflow composition mismatch (max_diff={diff:.2e})"


# ---------------------------------------------------------------------------
# Invariants: zone traffic peaks during daytime (6am–10pm)
# ---------------------------------------------------------------------------


def test_zone_traffic_peak_in_daytime(_model_run):
    m, evals, _ = _model_run
    step_6am = 72  # 6h * 12 steps/h
    step_10pm = 264  # 22h * 12 steps/h
    for zone_position, zone in enumerate(m.in_zones):
        ts = _zone_values(evals, m.TS_traffic_zone, zone_position)
        if ts.max() < 1e-6:
            continue  # zone has no traffic data
        peak = int(np.argmax(ts))
        assert step_6am <= peak <= step_10pm, (
            f"zone {zone}: base traffic peak at step {peak} "
            f"({peak / 12:.1f}h) is outside 6am–10pm window"
        )


# ---------------------------------------------------------------------------
# Zone-specific regression (spot checks)
# ---------------------------------------------------------------------------

# (base_inflow, mod_inflow, base_traffic, mod_traffic) — mean over ensemble
EXPECTED_ZONE = {
    0: (195.10, 188.14, 4.34, 4.09),
    2: (24.38, 23.12, 0.36, 0.34),
    3: (240.04, 216.59, 2.02, 1.91),
    4: (9.52, 8.72, 1.24, 1.15),
}


def test_zone_spot_checks(_model_run):
    m, evals, _ = _model_run
    for zone in SPOT_CHECK_ZONES:
        zone_position = list(m.in_zones).index(zone)
        expected = EXPECTED_ZONE[zone]
        actuals = (
            float(_zone_values(evals, m.TS_inflow_zone, zone_position).mean()),
            float(_zone_values(evals, m.I_modified_inflow_zone, zone_position).mean()),
            float(_zone_values(evals, m.TS_traffic_zone, zone_position).mean()),
            float(_zone_values(evals, m.I_modified_traffic_zone, zone_position).mean()),
        )
        labels = ("base_inflow", "mod_inflow", "base_traffic", "mod_traffic")
        for label, actual, exp in zip(labels, actuals, expected):
            tol = max(0.01, abs(exp) * 0.01)
            assert abs(actual - exp) <= tol, (
                f"zone {zone} {label}: expected {exp:.2f}, got {actual:.2f}"
            )


# ---------------------------------------------------------------------------
# Capture helper — run directly to refresh expected values:
#   uv run python tests/simulation/test_model.py --capture
# ---------------------------------------------------------------------------


def _capture_expected(m, evals, kpis):
    print("=== EXPECTED_KPIS ===")
    for k, v in kpis.items():
        print(f"    {k!r}: {v!r},")
    print()
    print("=== EXPECTED_ZONE ===")
    for zone in SPOT_CHECK_ZONES:
        zone_position = list(m.in_zones).index(zone)
        vals = (
            float(_zone_values(evals, m.TS_inflow_zone, zone_position).mean()),
            float(_zone_values(evals, m.I_modified_inflow_zone, zone_position).mean()),
            float(_zone_values(evals, m.TS_traffic_zone, zone_position).mean()),
            float(_zone_values(evals, m.I_modified_traffic_zone, zone_position).mean()),
        )
        print(f"    {zone}: ({vals[0]:.2f}, {vals[1]:.2f}, {vals[2]:.2f}, {vals[3]:.2f}),")


# ---------------------------------------------------------------------------
# Ethics module gating
# ---------------------------------------------------------------------------


def test_ethics_disabled_by_default():
    from bdt_mobility.model import MobilityModel
    from bdt_mobility.model.config_vars import behavioral_params, config_params, policy_params

    config = MobilityModel.default_config(config_params=config_params)
    inputs = MobilityModel.default_inputs(
        config=config,
        policy_params=policy_params,
        behavioral_params=behavioral_params,
    )
    m = MobilityModel(config=config, inputs=inputs)

    assert config.ethical_data is None
    assert m.ethical is None
    assert m.expose.ethical_delta_mpi == {}


def test_ethics_enabled(m, evals):
    from bdt_mobility.model.axis import Citizenship, Gender
    from bdt_mobility.modules.ethics.model import CASES

    assert set(m.ethical.outputs.delta_mpi) == set(m.expose.ethical_delta_mpi) == set(CASES)
    # Every case reacts to the default policy (effects from the policy parameters, whole
    # population): the old income burden was 0 for every fee up to 5 € with the 4–11 € band
    for case in CASES:
        total = evals.labeled(m.expose.ethical_delta_mpi[case]).sel(
            gender=Gender.TOTAL, citizenship=Citizenship.TOTAL
        )
        assert total.values.max() > 0, case


if __name__ == "__main__" and "--capture-behavior" not in sys.argv:
    if "--capture" not in sys.argv:
        print("Usage: uv run python tests/simulation/test_model.py --capture | --capture-behavior", file=sys.stderr)
        sys.exit(1)

    from bdt_mobility.model import MobilityModel, compute_kpis, evaluate_model
    from bdt_mobility.model.config_vars import behavioral_params, policy_params, config_params

    _RANDOM_SEED = 42
    _ENSEMBLE_SIZE = 20

    np.random.seed(_RANDOM_SEED)
    _default_config = MobilityModel.default_config(
        config_params={**config_params, "enable_ethics": True}
    )
    _default_inputs = MobilityModel.default_inputs(
        config=_default_config,
        policy_params=policy_params,
        behavioral_params=behavioral_params
    )
    _m = MobilityModel(
        config=_default_config,
        inputs=_default_inputs,
    )
    _evals = evaluate_model(_m, overrides=None, size=_ENSEMBLE_SIZE, rng=_RANDOM_SEED)
    _kpis = compute_kpis(_m, _evals)
    _capture_expected(_m, _evals, _kpis)


# ---------------------------------------------------------------------------
# Fragility group KPIs
# ---------------------------------------------------------------------------

GROUP_COUNT_KPIS = [
    "Base inflow [veh/day]",
    "Mode-shifted inflow [veh/day]",
    "Time-shifted inflow [veh/day]",
    "Lost inflow [veh/day]",
    "Modified inflow [veh/day]",
    "Paying inflow [veh/day]",
    "Paying base inflow [veh/day]",
]


@pytest.fixture(scope="module")
def _groups_run():
    from bdt_mobility.model import MobilityModel, compute_group_kpis, compute_kpis, evaluate_model
    from bdt_mobility.model.config_vars import behavioral_params, config_params, policy_params

    config = MobilityModel.default_config(config_params={**config_params, "fragility_groups": True})
    inputs = MobilityModel.default_inputs(
        config=config,
        policy_params=policy_params,
        behavioral_params=behavioral_params,
    )
    m = MobilityModel(config=config, inputs=inputs)
    evals = evaluate_model(m, overrides=None, size=20, rng=42)
    return compute_kpis(m, evals), compute_group_kpis(m, evals), compute_group_kpis(m, evals, by="case")


def test_group_kpis_without_groups_are_all_non_fragile():
    from bdt_mobility.model import MobilityModel, compute_group_kpis, compute_kpis, evaluate_model
    from bdt_mobility.model.config_vars import behavioral_params, config_params, policy_params

    config = MobilityModel.default_config(config_params={**config_params, "fragility_groups": False})
    inputs = MobilityModel.default_inputs(
        config=config,
        policy_params=policy_params,
        behavioral_params=behavioral_params,
    )
    m = MobilityModel(config=config, inputs=inputs)
    evals = evaluate_model(m, overrides=None, size=20, rng=42)
    kpis = compute_kpis(m, evals)
    by_group = compute_group_kpis(m, evals)
    non_fragile = by_group.pop("non_fragile")
    shared = non_fragile.keys() & kpis.keys()
    assert {name: non_fragile[name] for name in shared} == {name: kpis[name] for name in shared}
    assert all(value == 0 for group in by_group.values() for value in group.values())


def test_case_kpis_add_up_their_groups(_groups_run):
    _, by_group, by_case = _groups_run
    assert list(by_case) == ["non_fragile", "income", "minors", "elderly"]
    for case, row in by_case.items():
        members = [g for label, g in by_group.items() if case in label.split("+")]
        for name in GROUP_COUNT_KPIS:
            assert abs(sum(g[name] for g in members) - row[name]) <= len(members), (case, name)


def test_case_kpis_directions(_groups_run):
    _, _, by_case = _groups_run

    def lost_rate(case):
        return by_case[case]["Lost inflow [veh/day]"] / by_case[case]["Base inflow [veh/day]"]

    assert lost_rate("income") > lost_rate("non_fragile")
    assert lost_rate("elderly") < lost_rate("non_fragile")
    assert lost_rate("minors") < lost_rate("non_fragile")


@pytest.mark.parametrize("policy", ["cordon-based", "area-based"])
def test_group_outcomes_partition_the_inflow(policy):
    from bdt_mobility.model import MobilityModel, compute_group_kpis, evaluate_model
    from bdt_mobility.model.config_vars import behavioral_params, config_params, policy_params
    from bdt_mobility.simulation.view import group_outcomes, group_welfare_loss

    config = MobilityModel.default_config(
        config_params={**config_params, "fragility_groups": True, "policy": policy}
    )
    inputs = MobilityModel.default_inputs(
        config=config, policy_params=policy_params, behavioral_params=behavioral_params
    )
    m = MobilityModel(config=config, inputs=inputs)
    by_case = compute_group_kpis(m, evaluate_model(m, overrides=None, size=20, rng=42), by="case")
    for case, row in by_case.items():
        shares = group_outcomes(row)
        assert sum(shares.values()) == pytest.approx(1.0), case
        # Int truncation of the counts: allow a few vehicles of slack
        assert min(shares.values()) > -1e-3, (case, shares)
        # Every trip loses at most the fee
        assert 0 < group_welfare_loss(row) <= row["Average cost [€/day]"], case


# ---------------------------------------------------------------------------
# Low-income exemption
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("policy", ["cordon-based", "area-based"])
def test_low_income_exemption_only_with_fragility_groups(policy):
    from bdt_mobility.model import MobilityModel, evaluate_model
    from bdt_mobility.model.config_vars import (
        behavioral_params,
        config_params,
        i_p_low_income_exempted,
        policy_params,
    )
    from bdt_mobility.modules.ethics.model import group_flag

    income = group_flag("income") > 0

    def run(groups, exempted):
        config = MobilityModel.default_config(
            config_params={**config_params, "policy": policy, "fragility_groups": groups}
        )
        inputs = MobilityModel.default_inputs(
            config=config, policy_params=policy_params, behavioral_params=behavioral_params
        )
        m = MobilityModel(config=config, inputs=inputs)
        r = evaluate_model(m, overrides={i_p_low_income_exempted: exempted}, size=1, rng=42)
        keys = ("total_paid", "total_paying_group", "total_lost_group", "total_base_inflow_group")
        return {k: np.asarray(r.expected_value(getattr(m.outputs, k)), dtype=float) for k in keys}

    off, on = run(True, 0.0), run(True, 1.0)
    # Exempt income-fragile drivers neither pay nor lose trips; the others are untouched
    np.testing.assert_allclose(on["total_paying_group"].ravel()[income], 0.0, atol=1e-9)
    np.testing.assert_allclose(on["total_lost_group"].ravel()[income], 0.0, atol=1e-9)
    others = ~income
    np.testing.assert_allclose(
        on["total_paying_group"].ravel()[others], off["total_paying_group"].ravel()[others]
    )
    assert on["total_paid"] < off["total_paid"]
    # Without fragility groups it has no effect
    without = run(False, 0.0)
    for k, v in run(False, 1.0).items():
        np.testing.assert_allclose(v, without[k])


# ---------------------------------------------------------------------------
# Per-origin fragility groups
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("policy", ["cordon-based", "area-based"])
def test_group_kpis_sum_to_the_aggregate(policy):
    from bdt_mobility.model import MobilityModel, compute_group_kpis, compute_kpis, evaluate_model
    from bdt_mobility.model.config_vars import behavioral_params, config_params, policy_params

    config = MobilityModel.default_config(
        config_params={**config_params, "policy": policy, "fragility_groups": True}
    )
    inputs = MobilityModel.default_inputs(
        config=config, policy_params=policy_params, behavioral_params=behavioral_params
    )
    # Each group's origin distribution sums to 1, and averaged over groups gives the inflow's
    q = np.asarray(inputs.group_zone_proportions.concrete_default)
    np.testing.assert_allclose(q.sum(axis=1), 1.0)
    np.testing.assert_allclose(
        config.group_weights @ q, inputs.pt_zone_proportions.concrete_default, rtol=1e-9
    )
    m = MobilityModel(config=config, inputs=inputs)
    evals = evaluate_model(m, overrides=None, size=20, rng=42)
    kpis, by_group = compute_kpis(m, evals), compute_group_kpis(m, evals)
    assert len(by_group) == 8
    # Each group is truncated to int like compute_kpis: up to 1 vehicle off per group
    for name in GROUP_COUNT_KPIS:
        if name in kpis:
            assert abs(sum(g[name] for g in by_group.values()) - kpis[name]) <= len(by_group), name
    fees = sum(g["Collected fees [€/day]"] for g in by_group.values())
    assert fees == pytest.approx(kpis["Collected fees [€/day]"], rel=1e-6)


# ---------------------------------------------------------------------------
# Per-area outcomes
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("policy", ["cordon-based", "area-based"])
def test_area_outcomes_average_the_origin_zones(policy):
    from bdt_mobility.model import MobilityModel, evaluate_model
    from bdt_mobility.model.config_vars import behavioral_params, config_params, policy_params

    config = MobilityModel.default_config(
        config_params={**config_params, "policy": policy, "fragility_groups": True}
    )
    inputs = MobilityModel.default_inputs(
        config=config, policy_params=policy_params, behavioral_params=behavioral_params
    )
    m = MobilityModel(config=config, inputs=inputs)
    r = evaluate_model(m, overrides=None, size=1, rng=42)
    value = lambda index: np.asarray(r.expected_value(index), dtype=float)  # noqa: E731
    area = {k: value(v) for k, v in m.expose.area_outcomes.items()}

    # Reference in numpy (group × area): daily share per group × zone, averaged over each area's origin zones
    inflow = value(inputs.ts_inflow)
    seconds = np.arange(len(inflow)) * 300.0  # the model's 5-minute grid
    in_window = (seconds >= value(inputs.i_p_start_time)) & (seconds <= value(inputs.i_p_end_time))
    flows = config.area_origins.to_numpy()
    sent = flows.sum(axis=1)
    origin = np.divide(flows, sent[:, None], out=np.zeros_like(flows), where=sent[:, None] > 0)
    lost = value(m.behavior.expose.fraction_lost_zone)  # group × zone × time
    expected = np.einsum("az,gzt,t->ga", origin, lost, inflow * in_window) / inflow.sum()
    np.testing.assert_allclose(area["lost_share"], expected, rtol=1e-9, atol=1e-12)

    shares = sum(area[k] for k in ("paid_share", "lost_share", "time_shifted_share", "mode_shifted_share"))
    assert (shares >= -1e-12).all() and (shares <= 1 + 1e-9).all()
    assert (area["paid_share"][:, sent > 0] > 0).any()
    np.testing.assert_allclose(area["paid_share"][:, sent == 0], 0.0)
    assert area["exposure"].shape == (len(sent),)
    assert (area["exposure"] >= 0).all()
    # One fee per group, broadcast to every area
    np.testing.assert_allclose(area["fee_paid"], np.broadcast_to(area["fee_paid"][:, :1], area["fee_paid"].shape))


@pytest.mark.parametrize("policy", ["cordon-based", "area-based"])
def test_behavior_effects_per_area(policy):
    from bdt_mobility.model import MobilityModel, evaluate_model
    from bdt_mobility.model.config_vars import behavioral_params, config_params, i_e_lost_harm, policy_params
    from bdt_mobility.modules.ethics.model import CASES, GROUP_LABELS, group_flag

    config = MobilityModel.default_config(
        config_params={
            **config_params, "policy": policy, "enable_ethics": True, "fragility_groups": True,
        }
    )
    inputs = MobilityModel.default_inputs(
        config=config, policy_params=policy_params, behavioral_params=behavioral_params
    )
    m = MobilityModel(config=config, inputs=inputs)
    effects = [getattr(m.ethical.expose, case).effect for case in CASES]
    deltas = [getattr(m.ethical.expose, case).area_delta_mpi for case in CASES]
    lost_share = m.expose.area_outcomes["lost_share"]
    run = lambda harm: evaluate_model(  # noqa: E731
        m, overrides={i_e_lost_harm: harm}, size=1, rng=42, extra_indexes=effects + deltas + [lost_share]
    )
    with_lost, without = run(1.0), run(0.0)
    value = lambda r, index: np.asarray(r.expected_value(index), dtype=float)  # noqa: E731

    areas = config.areas
    sent = areas["sent_per_resident"].to_numpy()
    scale = np.minimum(1.0, sent / np.median(sent[sent > 0]))
    make_up = areas[list(GROUP_LABELS)].to_numpy().T  # group × area
    lost = value(with_lost, lost_share)  # group × area
    for case, effect, delta in zip(CASES, effects, deltas):
        assert np.isfinite(value(with_lost, delta)).all(), case
        high = value(with_lost, effect)  # gender × citizenship × area
        assert ((high >= 0) & (high <= 1)).all(), case
        np.testing.assert_allclose(high[..., sent == 0], 0.0)
        # The lost term: the case's groups weighted by the area's make-up, scaled by exposure
        w = group_flag(case)[:, None] * make_up
        expected = scale * np.divide((w * lost).sum(axis=0), w.sum(axis=0), out=np.zeros(len(sent)), where=w.sum(axis=0) > 0)
        np.testing.assert_allclose(
            high - value(without, effect), np.broadcast_to(expected, high.shape), rtol=1e-9, atol=1e-12
        )


# ---------------------------------------------------------------------------
# Behavior effects per area of origin: snapshot, direction checks
# ---------------------------------------------------------------------------

# Fragility groups with ethics, cordon, parallel, RANDOM_SEED=42, ENSEMBLE_SIZE=20.
# Refresh with: uv run python tests/simulation/test_model.py --capture-behavior
BEHAVIOR_SPOT_AREAS = (33, 51, 87)  # not reached (0), median, highest
EXPECTED_BEHAVIOR_KPIS = {
    'Base inflow [veh/day]': 178696,
    'Mode-shifted inflow [veh/day]': 12180,
    'Time-shifted inflow [veh/day]': 6162,
    'Lost inflow [veh/day]': 30693,
    'Modified inflow [veh/day]': 135813,
    'Inflow difference [veh/day]': -42883,
    'Base traffic [max veh]': 15095,
    'Modified traffic [max veh]': 13647,
    'Traffic difference [max veh]': -1448,
    'Paying inflow [veh/day]': 66691,
    'Average cost [€/day]': 3.91,
    'Collected fees [€/day]': 260834.42,
    'Base emissions [NOx gr/day]': 1072659,
    'Emissions [NOx gr/day]': 986336,
    'Emissions difference [NOx gr/day]': -86323,
}
EXPECTED_BEHAVIOR_DELTA = {
    'elderly': {'city': 0.0658298, 33: 0, 51: 0.235589, 87: 0.266465},
    'minors': {'city': 0.208448, 33: 0, 51: 1.11871, 87: 1.02195},
    'income': {'city': 0.32499, 33: 0, 51: 1.40118, 87: 1.81804},
}


def _behavior_model(**params):
    from bdt_mobility.model import MobilityModel
    from bdt_mobility.model.config_vars import behavioral_params, config_params, policy_params

    config = MobilityModel.default_config(
        config_params={
            **config_params, "enable_ethics": True, "fragility_groups": True, **params,
        }
    )
    inputs = MobilityModel.default_inputs(
        config=config, policy_params=policy_params, behavioral_params=behavioral_params
    )
    return MobilityModel(config=config, inputs=inputs)


def _behavior_snapshot(m, evals):
    """KPIs, and per case the resident-weighted city ΔMPI and the ΔMPI of the spot areas (total
    cell)."""
    from bdt_mobility.model import compute_kpis
    from bdt_mobility.modules.ethics.model import CASES

    residents = m.ethical_residents
    delta = {}
    for case in CASES:
        values = np.asarray(evals.expected_value(getattr(m.ethical.expose, case).area_delta_mpi))[0, 0]
        delta[case] = {"city": float(residents @ values / residents.sum())} | {
            area: float(values[list(m.ethical_areas).index(area)]) for area in BEHAVIOR_SPOT_AREAS
        }
    return compute_kpis(m, evals), delta


@pytest.fixture(scope="module")
def _behavior_run():
    from bdt_mobility.model import evaluate_model

    m = _behavior_model()
    return m, evaluate_model(m, overrides=None, size=20, rng=42)


def test_behavior_snapshot(_behavior_run):
    kpis, delta = _behavior_snapshot(*_behavior_run)
    for name, expected in EXPECTED_BEHAVIOR_KPIS.items():
        assert kpis[name] == pytest.approx(expected, rel=0.01, abs=1), name
    for case, values in EXPECTED_BEHAVIOR_DELTA.items():
        for key, expected in values.items():
            assert delta[case][key] == pytest.approx(expected, rel=0.01, abs=1e-6), (case, key)


def _harms(m, overrides):
    """case -> harm term -> city mean over the areas (total cell), plus the city ΔMPI."""
    from bdt_mobility.model import evaluate_model
    from bdt_mobility.modules.ethics.model import CASES

    exposes = {case: getattr(m.ethical.expose, case) for case in CASES}
    indexes = [i for e in exposes.values() for i in (*e.harms.values(), e.area_delta_mpi)]
    r = evaluate_model(m, overrides=overrides, size=5, rng=42, extra_indexes=indexes)
    residents = m.ethical_residents

    def city(index):
        values = np.asarray(r.expected_value(index), dtype=float)
        # Total cell where the term has gender × citizenship; the time, mode and lost terms don't
        values = np.broadcast_to(values[0, 0] if values.ndim == 3 else values, residents.shape)
        return float(residents @ values / residents.sum())

    return {
        case: {k: city(v) for k, v in e.harms.items()} | {"delta": city(e.area_delta_mpi)}
        for case, e in exposes.items()
    }


def test_behavior_directions():
    from bdt_mobility.model.config_vars import (
        i_b_unskippable_elderly, i_e_care_end, i_e_care_start, i_e_forced_harm, i_p_cost,
    )

    m = _behavior_model()
    base = _harms(m, None)
    # A higher fee hurts the income case more
    dearer = _harms(m, {i_p_cost: i_p_cost.concrete_default * 1.5})
    assert dearer["income"]["delta"] > base["income"]["delta"]
    # Care windows outside the policy window (night): fewer minors trips are forced to pay
    night = _harms(m, {i_e_care_start: np.array([1.0, 2.0, 3.0]), i_e_care_end: np.array([1.5, 2.5, 3.5])})
    assert night["minors"]["pay"] < base["minors"]["pay"]
    assert night["minors"]["lost"] > base["minors"]["lost"]
    # More unskippable elderly trips: more of them pay, fewer are lost
    rigid = _harms(m, {i_b_unskippable_elderly: 0.8})
    assert rigid["elderly"]["pay"] > base["elderly"]["pay"]
    assert rigid["elderly"]["lost"] < base["elderly"]["lost"]
    # Having no alternative counts only when asked, and leaves the pay term alone
    forced = _harms(m, {i_e_forced_harm: 1.0})
    assert all(base[case]["forced"] == 0 for case in base)
    assert all(forced[case]["forced"] > 0 for case in base)
    assert forced["minors"]["delta"] > base["minors"]["delta"]
    assert forced["minors"]["pay"] == pytest.approx(base["minors"]["pay"])


def test_case_delta_mpis_are_never_summed():
    # A group carries several flags, so a combined index would count its trips twice;
    # the model and the dashboard keep one ΔMPI per case.
    from bdt_mobility.modules.ethics.model import CASES

    m = _behavior_model()
    assert set(m.expose.ethical_delta_mpi) == set(CASES)
    assert not any(k in m.expose.ethical_delta_mpi for k in ("total", "combined", "all"))


def _capture_behavior():
    from bdt_mobility.model import evaluate_model

    m = _behavior_model()
    kpis, delta = _behavior_snapshot(m, evaluate_model(m, overrides=None, size=20, rng=42))
    print("EXPECTED_BEHAVIOR_KPIS = {")
    for k, v in kpis.items():
        print(f"    {k!r}: {v!r},")
    print("}\nEXPECTED_BEHAVIOR_DELTA = {")
    for case, values in delta.items():
        print(f"    {case!r}: {{" + ", ".join(f"{k!r}: {v:.6g}" for k, v in values.items()) + "},")
    print("}")


if __name__ == "__main__" and "--capture-behavior" in sys.argv:
    _capture_behavior()

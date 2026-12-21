"""MobilityBackend and the REST API on the real model.

Requires real data (same as the simulation model). Run with:
    uv run pytest -m simulation
"""

from __future__ import annotations

from itertools import product

import numpy as np
import pytest
from fastapi.testclient import TestClient

from bdt_mobility.model.axis import POPULATION
from bdt_mobility.simulation.backend.output import ethics_group

pytestmark = pytest.mark.simulation

_ENSEMBLE_SIZE = 20
_SEED = 42


@pytest.fixture(scope="module")
def backend():
    from bdt_mobility.model import config_params
    from bdt_mobility.simulation.backend import MobilityBackend

    return MobilityBackend({**config_params, "enable_ethics": True},
                           ensemble_size=_ENSEMBLE_SIZE, seed=_SEED)


@pytest.fixture(scope="module")
def default_output(backend):
    return backend.evaluate()


def _direct_kpis(backend, overrides):
    from bdt_mobility.model import compute_kpis, evaluate_model

    m = backend.model
    return compute_kpis(m, evaluate_model(m, overrides, size=_ENSEMBLE_SIZE, rng=_SEED))


def test_defaults_match_direct_evaluation(backend, default_output):
    assert default_output.kpis == _direct_kpis(backend, None)


def test_overrides_match_direct_evaluation(backend):
    from scipy import stats

    m = backend.model
    out = backend.evaluate({
        "cost per euro level[0]": 9.0,
        "start time": 8 * 3600.0,
        "cost 50% threshold": [5.0, 9.0],
    })
    expected = _direct_kpis(backend, {
        m.I_P_cost[0]: 9.0,
        m.I_P_start_time: 8 * 3600.0,
        m.I_B_p50_cost: stats.uniform(loc=5.0, scale=4.0),
    })
    assert out.kpis == expected


def test_series_match_direct_evaluation(backend, default_output):
    """The CDT evaluator path gives the same numbers as ``evaluate_model``."""
    from bdt_mobility.model import evaluate_model

    m = backend.model
    result = evaluate_model(m, None, size=_ENSEMBLE_SIZE, rng=_SEED)
    series = default_output.series
    np.testing.assert_array_equal(series["traffic"].modified,
                                  np.asarray(result.expected_value(m.I_modified_traffic)))
    np.testing.assert_array_equal(series["emissions"].modified_zone,
                                  np.asarray(result.expected_value(m.I_modified_emissions_zone)))


def test_make_scenario_folds_ticket_costs(backend):
    m = backend.model
    scenario = backend.evaluator.make_scenario({"cost per euro level[2]": 9.0, "start time": 28800})
    overrides = scenario.overrides
    assert overrides[m.I_P_start_time] == 28800.0
    assert all(cost not in overrides for cost in m.I_P_cost)
    vector = overrides[m._I_P_cost_vector]
    assert vector[2] == 9.0
    assert vector[0] == m._I_P_cost_vector.concrete_default[0]
    assert set(backend.evaluator.get_index_diffs(scenario)) == {
        m.I_P_start_time.name, m._I_P_cost_vector.name}


def test_resumable_run_round_trip(backend):
    """CDT incremental run: snapshot, save as JSON, load, resume and extend."""
    import json

    from civic_digital_twins.dt_model import EvaluationConfig

    from bdt_mobility.simulation.backend import MobilityModelOutput

    evaluator = backend.evaluator
    scenario = evaluator.make_scenario({"exempted vehicles %": 0.3})
    config = EvaluationConfig(ensemble_size=5, ensemble_seed=_SEED)
    run = evaluator.start(scenario, config, rng=np.random.default_rng(_SEED))
    saved = json.loads(json.dumps(run.snapshot(resumable=True).to_dict()))
    loaded = MobilityModelOutput.from_dict(saved)
    assert loaded.is_resumable
    resumed = evaluator.resume(scenario, loaded, config, rng=np.random.default_rng(_SEED))
    resumed.extend(5)
    out = resumed.snapshot().to_output()
    assert out.series["traffic"].modified.shape == (288,)


def test_series_shapes(backend, default_output):
    n_zones = len(backend.zones())
    for series in default_output.series.values():
        assert series.base.shape == series.modified.shape == (288,)
        assert series.base_zone.shape == series.modified_zone.shape == (n_zones, 288)
        assert np.isfinite(series.modified_zone).all()


def test_schema_defaults_match_model(backend):
    from civic_digital_twins.dt_model import DistributionIndex

    from bdt_mobility.simulation.backend.parameters import parameter_indexes

    index_map = parameter_indexes(backend.model, backend._config_params)
    for spec in backend.parameter_schema():
        index = index_map[spec.name]
        if isinstance(index, DistributionIndex):
            loc, scale = index.params["loc"], index.params["scale"]
            assert spec.default_range == (loc, loc + scale)
        else:
            assert spec.default == pytest.approx(float(index.concrete_default))


def test_schema_defaults_within_published_ranges(backend):
    """The dashboard sends every default on its first run: they must all validate."""
    defaults = {s.name: list(s.default_range) if s.kind == "distribution" else s.default
                for s in backend.parameter_schema()}
    backend.evaluate(defaults)


def test_zones(backend):
    zones = backend.zones()
    assert zones["index"].tolist() == list(range(len(zones)))
    assert zones.crs.to_epsg() == 4326


def test_ethics_maps_per_case_and_group(backend, default_output):
    zone_ids = set(backend.zones()["index"])
    metadata = backend.schema()["metadata"]
    assert set(default_output.ethics) == set(metadata["ethical_cases"]) == {"elderly", "minors", "income"}
    for case, maps in default_output.ethics.items():
        carried = metadata["ethical_cases"][case]
        groups = [g if a in carried else ["total"] for a, g in metadata["ethical_axes"].items()]
        assert set(maps) == {ethics_group(*c) for c in product(*groups)}
        for m in maps.values():
            assert m.values and set(m.values) <= zone_ids  # covered zones only


def test_ethics_data_on_the_areas_and_the_covered_zones(backend, default_output):
    areas = backend.areas()
    assert areas["index"].tolist() == list(range(len(areas))) and areas.geometry.notna().all()
    for case, data in default_output.ethics_data.items():
        assert np.all(np.diff(data.thresholds) > 0), case
        assert set(data.areas) == set(data.zones) == set(default_output.ethics[case])
        for group, delta in default_output.ethics[case].items():
            area, zone = data.areas[group], data.zones[group]
            assert all(set(m.values) == set(areas["index"]) for m in area.values())
            assert all(set(m.values) == set(delta.values) for m in zone.values())
            for z, d in delta.values.items():
                assert d == pytest.approx(zone["modified"].values[z] - zone["baseline"].values[z])


def _fragility_kpis(m, result, case_id):
    """The indicators of a case computed on the model's own indexes: the reference of the
    dashboard's :func:`case_indicators`."""
    from bdt_mobility.modules.ethics.model import CASES, group_values

    out, expose = m.ethical.outputs, getattr(m.ethical.expose, case_id)

    def mean_delta(**group):
        residents = group_values(result, out.residents[case_id], **group)
        delta = group_values(result, expose.area_delta_mpi, **group)
        return float(np.average(delta, weights=residents)) if residents.sum() else float("nan")

    baseline = group_values(result, out.baseline_levels[case_id])
    modified = group_values(result, out.modified_levels[case_id])
    raised = modified > baseline
    axes = CASES[case_id].axes
    groups = [dict(zip(axes, combo)) for combo in product(
        *([g for g in POPULATION[a] if g != g.TOTAL] for a in axes))]
    means = [mean_delta(**{a.name: g for a, g in group.items()}) for group in groups]
    top, bottom = int(np.nanargmax(means)), int(np.nanargmin(means))

    def key(group):
        return ethics_group(*(group.get(a, e.TOTAL).name.lower() for a, e in POPULATION.items()))

    delta = group_values(result, expose.area_delta_mpi)
    return dict(mean=mean_delta(), max=float(delta.max()), raised=int(raised.sum()),
                raised_residents=int(group_values(result, out.residents[case_id])[raised].sum()),
                high=(int((baseline >= 3).sum()), int((modified >= 3).sum())),
                top=(key(groups[top]), means[top]), bottom=(key(groups[bottom]), means[bottom]))


def test_ethics_indicators_match_the_model(backend, default_output):
    """The dashboard computes the indicators from the output data alone: same numbers as
    computed on the model's own indexes."""
    from bdt_mobility.model import evaluate_model
    from bdt_mobility.modules.ethics.model import CASES
    from bdt_mobility.simulation.ui.modules.ethics.indicators import case_indicators

    m = backend.model
    deltas = [getattr(m.ethical.expose, c).area_delta_mpi for c in CASES]
    result = evaluate_model(m, None, size=_ENSEMBLE_SIZE, rng=_SEED, extra_indexes=deltas)
    for case_id in CASES:
        got = case_indicators(default_output.ethics_data[case_id])
        expected = _fragility_kpis(m, result, case_id)
        assert (got.high.before, got.high.after) == expected.pop("high"), case_id
        assert {k: getattr(got, k) for k in expected} == pytest.approx(expected, rel=1e-9), case_id


def test_fragility_levels_count_the_thresholds_below_the_mpi(default_output):
    """The levels the model sends, on the real data: the number of thresholds each MPI value
    is above, for every area and covered zone, group, without and with the policy."""
    for case, data in default_output.ethics_data.items():
        for group in data.areas:
            for maps in (data.areas[group], data.zones[group]):
                for state in ("baseline", "modified"):
                    keys = sorted(maps[state].values)
                    mpi = np.array([maps[state].values[k] for k in keys])
                    levels = [maps[f"{state}_level"].values[k] for k in keys]
                    expected = (mpi[:, None] > np.array(data.thresholds)).sum(axis=1)
                    np.testing.assert_array_equal(levels, expected, err_msg=f"{case} {group}")


def _deltas(output):
    return {case: {g: np.array(list(m.values.values())) for g, m in maps.items()}
            for case, maps in output.ethics.items()}


def test_k_scale_zero_has_no_ethical_effect(backend):
    for maps in _deltas(backend.evaluate({"ethical k_scale": 0.0})).values():
        for delta in maps.values():
            np.testing.assert_allclose(delta, 0.0, atol=1e-12)


def test_a_sensibility_changes_only_its_case(backend, default_output):
    before = _deltas(default_output)
    after = _deltas(backend.evaluate({"sensibility minors care_load": 0.0}))
    for case in before:
        changed = [not np.allclose(after[case][g], before[case][g]) for g in before[case]]
        assert any(changed) == (case == "minors"), case


def test_api_end_to_end(backend, default_output, monkeypatch):
    from bdt_mobility.simulation.api import registry
    from bdt_mobility.simulation.api.main import create_app

    monkeypatch.setattr(registry, "BACKEND_REGISTRY", {"bologna": lambda: backend})
    registry.reset()
    try:
        with TestClient(create_app()) as client:
            assert client.get("/health/ready").status_code == 200
            schema = client.get("/models/bologna/schema").json()
            assert len(schema["indexes"]) == len(backend.parameter_schema())
            zones = client.get("/models/bologna/zones").json()
            assert len(zones["features"]) == len(backend.zones())
            data = client.post("/models/bologna/evaluate", json={}).json()
    finally:
        registry.reset()
    assert data["kpis"] == default_output.kpis
    np.testing.assert_allclose(data["series"]["traffic"]["modified_zone"],
                               default_output.series["traffic"].modified_zone)

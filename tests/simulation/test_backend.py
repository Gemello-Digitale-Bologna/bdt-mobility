"""MobilityBackend and the REST API on the real model.

Requires real data (same as the simulation model). Run with:
    uv run pytest -m simulation
"""

from __future__ import annotations

from itertools import product

import numpy as np
import pytest
from fastapi.testclient import TestClient

from bdt_mobility.simulation.backend.output import ethics_group

pytestmark = pytest.mark.simulation

_ENSEMBLE_SIZE = 20
_SEED = 42


@pytest.fixture(scope="module")
def backend():
    from bdt_mobility.model import config_params
    from bdt_mobility.simulation.backend import MobilityBackend

    return MobilityBackend({**config_params, "enable_ethics": True, "fragility_groups": False},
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


def test_no_fragility_group_fields_by_default(backend, default_output):
    assert backend.schema()["metadata"]["fragility_groups"] is False
    assert default_output.group_kpis is None and default_output.ethics_areas is None


@pytest.fixture(scope="module")
def groups_backend():
    from bdt_mobility.model import config_params
    from bdt_mobility.simulation.backend import MobilityBackend

    return MobilityBackend({**config_params, "enable_ethics": True, "fragility_groups": True},
                           ensemble_size=_ENSEMBLE_SIZE, seed=_SEED)


@pytest.fixture(scope="module")
def groups_output(groups_backend):
    return groups_backend.evaluate()


def test_group_kpis_match_direct_evaluation(groups_backend, groups_output):
    from bdt_mobility.model import compute_group_kpis, evaluate_model

    m = groups_backend.model
    direct = evaluate_model(m, None, size=_ENSEMBLE_SIZE, rng=_SEED)
    expected = {v: compute_group_kpis(m, direct, by=v) for v in ("group", "case")}
    assert groups_output.group_kpis == expected
    assert groups_output.income_ratio == pytest.approx(0.375)


def test_groups_off_matches_a_backend_without_groups(groups_backend, default_output):
    """``fragility_groups=False`` on a backend with the groups: the model without them."""
    out = groups_backend.evaluate(fragility_groups=False)
    assert out.kpis == default_output.kpis
    assert out.group_kpis is None and out.ethics_areas is None
    for metric, series in out.series.items():
        np.testing.assert_array_equal(series.modified_zone,
                                      default_output.series[metric].modified_zone)
    for case, maps in default_output.ethics.items():
        for group, emap in maps.items():
            np.testing.assert_equal(out.ethics[case][group].values, emap.values)


def test_groups_on_is_the_default_of_a_backend_with_groups(groups_backend, groups_output):
    out = groups_backend.evaluate(fragility_groups=True)
    assert out.kpis == groups_output.kpis and out.group_kpis == groups_output.group_kpis
    assert out.kpis != groups_backend.evaluate(fragility_groups=False).kpis


def test_groups_rejected_by_a_backend_without_groups(backend, default_output):
    from bdt_mobility.simulation.backend.errors import InvalidParameters

    with pytest.raises(InvalidParameters, match="fragility_groups"):
        backend.evaluate(fragility_groups=True)
    assert backend.evaluate(fragility_groups=False).kpis == default_output.kpis


def test_area_maps_per_case_and_group(groups_backend, groups_output):
    m = groups_backend.model
    areas = set(m.ethical_areas.tolist())
    assert set(groups_backend.areas()["code"]) >= areas
    assert set(groups_output.ethics_areas) == set(groups_output.ethics)
    for case, maps in groups_output.ethics_areas.items():
        assert set(maps) == set(groups_output.ethics[case])
        for amap in maps.values():
            assert set(amap.values) == areas
    values = np.array(list(groups_output.ethics_areas["income"]["total/total"].values.values()))
    # areas sending no drivers are blank, the others have a value
    assert np.isnan(values).any() and np.isfinite(values).sum() > len(values) / 2
    assert set(groups_output.flagged_areas) <= areas
    assert 0 < groups_output.attributed_share < 1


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
            areas = client.get("/models/bologna/areas").json()
            assert len(areas["features"]) == len(backend.areas())
            data = client.post("/models/bologna/evaluate", json={}).json()
    finally:
        registry.reset()
    assert data["kpis"] == default_output.kpis
    np.testing.assert_allclose(data["series"]["traffic"]["modified_zone"],
                               default_output.series["traffic"].modified_zone)

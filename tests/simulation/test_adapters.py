"""In-process and HTTP dashboard adapters, against a data-free fake backend."""

from __future__ import annotations

import subprocess
import sys

import httpx
import numpy as np
import pytest
from fastapi.testclient import TestClient

from bdt_mobility.simulation.adapter import AdapterError, InvalidParameters
from bdt_mobility.simulation.api import registry
from bdt_mobility.simulation.api.main import create_app
from bdt_mobility.simulation.http_adapter import HttpAdapter
from bdt_mobility.simulation.local_adapter import LocalAdapter
from tests.fakes import AREA_CODES, N_STEPS, N_ZONES, FakeBackend

pytestmark = pytest.mark.unit


@pytest.fixture(params=[False, True], ids=["no-groups", "groups"])
def backend(request, monkeypatch):
    backend = FakeBackend(groups=request.param)
    monkeypatch.setattr(registry, "BACKEND_REGISTRY", {"bologna": lambda: backend})
    registry.reset()
    yield backend
    registry.reset()


@pytest.fixture
def http_adapter(backend):
    with TestClient(create_app()) as client:
        yield HttpAdapter(client=client)


@pytest.fixture
def local_adapter(backend):
    return LocalAdapter(backend)


@pytest.fixture(params=["local", "http"])
def adapter(request, local_adapter, http_adapter):
    return local_adapter if request.param == "local" else http_adapter


def test_schema(adapter, backend):
    schema = adapter.schema("en")
    assert schema.ethics_enabled and schema.ethical_year == 2023
    assert schema.fragility_groups == backend.groups_enabled
    assert schema.ethical_cases == {"elderly": []}
    assert list(schema.ethical_axes) == ["gender", "citizenship"]
    start = schema.parameters[0]
    assert start.name == "start time" and start.is_time and start.default == 27000.0
    cost = next(p for p in schema.parameters if p.is_distribution)
    assert cost.default_range == (4.0, 11.0)
    assert schema.kpi_groups[0]["label"].startswith("Flow")


def test_both_adapters_give_the_same_schema(local_adapter, http_adapter):
    for lang in ("it", "en"):
        assert local_adapter.schema(lang) == http_adapter.schema(lang)


def test_zones(adapter):
    zones = adapter.zones()
    assert list(zones.columns) == ["index", "id_zone", "name", "geometry"]
    assert zones["index"].tolist() == list(range(N_ZONES))
    assert zones.crs.to_epsg() == 4326


def test_areas(adapter):
    areas = adapter.areas()
    assert list(areas.columns) == ["code", "name", "geometry"]
    assert areas["code"].tolist() == AREA_CODES
    assert areas.crs.to_epsg() == 4326


def test_run(adapter, backend):
    out = adapter.run({"exempted vehicles %": 0.30})
    assert backend.calls == [{"exempted vehicles %": 0.30}]
    s = out.series["inflow"]
    assert s.base.shape == (N_STEPS,) and s.modified_zone.shape == (N_ZONES, N_STEPS)
    np.testing.assert_allclose(s.modified, 2 * s.base)
    assert out.kpis["Base inflow [veh/day]"] == 178696
    values = out.ethics["elderly"]["total/total"].values
    assert values[0] == 0.1 and np.isnan(values[1])


def test_run_fragility_groups_choice(adapter, backend):
    adapter.run({})
    assert backend.group_calls == [None]  # not sent: as the backend is configured
    out = adapter.run({}, fragility_groups=False)
    assert backend.group_calls == [None, False] and out.group_kpis is None
    if backend.groups_enabled:
        assert adapter.run({}, fragility_groups=True).group_kpis is not None
    else:
        with pytest.raises(InvalidParameters, match="fragility_groups"):
            adapter.run({}, fragility_groups=True)


def test_http_run_matches_local(local_adapter, http_adapter):
    a, b = local_adapter.run({}), http_adapter.run({})
    for metric in a.series:
        for f in ("base", "modified", "base_zone", "modified_zone"):
            np.testing.assert_allclose(getattr(a.series[metric], f), getattr(b.series[metric], f))
    assert a.kpis == b.kpis
    assert a.group_kpis == b.group_kpis and a.income_ratio == b.income_ratio
    assert a.flagged_areas == b.flagged_areas and a.attributed_share == b.attributed_share
    for x, y in ((a.ethics_areas, b.ethics_areas), (a.ethics, b.ethics)):
        assert (x is None) == (y is None)
        for case in x or {}:
            for group, m in x[case].items():
                other = y[case][group].values
                np.testing.assert_array_equal(list(m.values.items()), list(other.items()))


def test_bad_overrides_raise_invalid_parameters(adapter):
    with pytest.raises(InvalidParameters, match="Unknown parameters"):
        adapter.run({"nope": 1.0})
    with pytest.raises(InvalidParameters, match="outside"):
        adapter.run({"exempted vehicles %": 5})


def test_http_service_errors_raise_adapter_error():
    def unreachable(request):
        raise httpx.ConnectError("connection refused", request=request)

    def failing(request):
        return httpx.Response(500, text="Internal Server Error")

    for handler in (unreachable, failing):
        client = httpx.Client(base_url="http://api.test", transport=httpx.MockTransport(handler))
        with HttpAdapter(client=client) as adapter, pytest.raises(AdapterError):
            adapter.run({})
        assert client.is_closed  # closed by the context manager


def test_http_dashboard_modules_do_not_import_the_model():
    """The HTTP-driven dashboard must run without the model and civic_digital_twins."""
    code = (
        "import sys\n"
        "import bdt_mobility.simulation.http_adapter, bdt_mobility.simulation.view\n"
        "import bdt_mobility.simulation.plot, bdt_mobility.simulation.adapter\n"
        "bad = sorted(m for m in sys.modules if m.startswith(\n"
        "    ('bdt_mobility.model', 'bdt_mobility.modules', 'civic_digital_twins')))\n"
        "assert not bad, bad\n"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_api_does_not_import_streamlit():
    """The API translates with the Streamlit-free tables, not the dashboard session."""
    code = (
        "import sys\n"
        "import bdt_mobility.simulation.api.main, bdt_mobility.simulation.backend.backend\n"
        "bad = sorted(m for m in sys.modules if m.startswith('streamlit'))\n"
        "assert not bad, bad[:5]\n"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr

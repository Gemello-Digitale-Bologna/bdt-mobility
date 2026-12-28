"""REST API routes against a data-free fake backend."""

from __future__ import annotations

import math

import pytest
from fastapi.testclient import TestClient

from bdt_mobility.simulation.api import registry
from bdt_mobility.simulation.api.main import create_app
from tests.fakes import N_STEPS, N_ZONES

pytestmark = pytest.mark.unit


def test_list_models(client):
    assert client.get("/models").json() == [{"key": "bologna", "title": "Bologna"}]


def test_unknown_model_is_404(client):
    assert client.get("/models/trento/schema").status_code == 404
    assert client.post("/models/trento/evaluate", json={}).status_code == 404


def test_schema_shape_and_language(client):
    it = client.get("/models/bologna/schema").json()
    en = client.get("/models/bologna/schema", params={"lang": "en"}).json()

    assert it["metadata"]["ethics_enabled"] is True
    assert it["metadata"]["ethical_year"] == 2023
    assert it["metadata"]["ethical_cases"] == {"elderly": []}
    assert it["metadata"]["ethical_axes"]["gender"][0] == "total"
    assert it["metadata"]["kpi_groups"][0]["label"].startswith("Flusso")
    assert en["metadata"]["kpi_groups"][0]["label"].startswith("Flow")

    start = it["indexes"][0]
    assert start["name"] == "start time" and start["unit"] == "time"
    cost = next(p for p in it["indexes"] if p["name"] == "cost 50% threshold")
    assert cost["kind"] == "distribution" and cost["default_range"] == [4.0, 11.0]
    assert [p["name"] for p in it["indexes"]] == [p["name"] for p in en["indexes"]]
    assert it["indexes"][3]["label"] != en["indexes"][3]["label"]


def test_schema_rejects_unknown_language(client):
    assert client.get("/models/bologna/schema", params={"lang": "de"}).status_code == 422


def test_zones_geojson(client):
    fc = client.get("/models/bologna/zones").json()
    assert fc["type"] == "FeatureCollection"
    assert [f["properties"]["index"] for f in fc["features"]] == list(range(N_ZONES))
    assert fc["features"][0]["properties"]["name"] == "Centro"
    assert fc["features"][0]["geometry"]["type"] == "Polygon"


def test_evaluate_defaults(client, fake_backend):
    data = client.post("/models/bologna/evaluate", json={}).json()
    assert fake_backend.calls == [{}]
    assert set(data["series"]) == {"inflow", "traffic", "emissions"}
    s = data["series"]["inflow"]
    assert len(s["base"]) == len(s["modified"]) == N_STEPS
    assert len(s["base_zone"]) == N_ZONES and len(s["base_zone"][0]) == N_STEPS
    # ints stay ints, floats stay floats
    assert data["kpis"]["Base inflow [veh/day]"] == 178696
    assert isinstance(data["kpis"]["Base inflow [veh/day]"], int)
    # non-finite ethics values travel as null
    assert data["ethics"]["elderly"]["total/total"]["values"] == {"0": 0.1, "1": None, "2": -0.2}


def test_evaluate_passes_overrides(client, fake_backend):
    body = {"param_overrides": {"exempted vehicles %": 0.30, "cost 50% threshold": [5, 9]}}
    data = client.post("/models/bologna/evaluate", json=body).json()
    assert fake_backend.calls == [body["param_overrides"]]
    s = data["series"]["traffic"]
    assert math.isclose(s["modified"][10], 2 * s["base"][10])


@pytest.mark.parametrize("overrides", [
    {"nope": 1.0},
    {"start time": "08:00"},
    {"cost 50% threshold": [9, 5]},
    {"exempted vehicles %": 5},
])
def test_evaluate_bad_overrides_is_422(client, overrides):
    resp = client.post("/models/bologna/evaluate", json={"param_overrides": overrides})
    assert resp.status_code == 422
    assert isinstance(resp.json()["detail"], str)


def test_model_failure_is_500_without_details(client, fake_backend, monkeypatch):
    def broken(_overrides, **_):
        raise ValueError("internal numerical detail")

    monkeypatch.setattr(fake_backend, "evaluate", broken)
    with TestClient(create_app(), raise_server_exceptions=False) as c:
        resp = c.post("/models/bologna/evaluate", json={})
    assert resp.status_code == 500
    assert "internal numerical detail" not in resp.text


def test_areas_geojson(client):
    data = client.get("/models/bologna/areas").json()
    assert data["type"] == "FeatureCollection"
    assert [f["properties"]["code"] for f in data["features"]] == [11, 12, 13]


def test_evaluate_without_fragility_groups_has_null_group_fields(client):
    data = client.post("/models/bologna/evaluate", json={}).json()
    fields = ("group_kpis", "income_ratio", "ethics_areas", "flagged_areas")
    assert all(data[k] is None for k in fields)


def test_evaluate_with_fragility_groups(monkeypatch):
    from tests.fakes import FakeBackend

    backend = FakeBackend(groups=True)
    monkeypatch.setattr(registry, "BACKEND_REGISTRY", {"bologna": lambda: backend})
    registry.reset()
    with TestClient(create_app()) as c:
        assert c.get("/models/bologna/schema").json()["metadata"]["fragility_groups"] is True
        data = c.post("/models/bologna/evaluate", json={}).json()
    registry.reset()
    assert set(data["group_kpis"]) == {"group", "case"} and data["income_ratio"] == 0.375
    # non-finite area values travel as null
    values = data["ethics_areas"]["elderly"]["total/total"]["values"]
    assert values == {"11": 0.3, "12": None, "13": 0.1}
    assert data["flagged_areas"] == [13] and data["attributed_share"] == 0.4


def test_evaluate_fragility_groups_choice(monkeypatch):
    from tests.fakes import FakeBackend

    backend = FakeBackend(groups=True)
    monkeypatch.setattr(registry, "BACKEND_REGISTRY", {"bologna": lambda: backend})
    registry.reset()
    with TestClient(create_app()) as c:
        off = c.post("/models/bologna/evaluate", json={"fragility_groups": False}).json()
        on = c.post("/models/bologna/evaluate", json={"fragility_groups": True}).json()
    registry.reset()
    assert backend.group_calls == [False, True]
    assert off["group_kpis"] is None and off["ethics_areas"] is None
    assert set(on["group_kpis"]) == {"group", "case"}


def test_evaluate_fragility_groups_not_offered_is_422(client, fake_backend):
    resp = client.post("/models/bologna/evaluate", json={"fragility_groups": True})
    assert resp.status_code == 422 and "fragility_groups" in resp.json()["detail"]
    assert client.post("/models/bologna/evaluate", json={"fragility_groups": False}).status_code == 200
    assert fake_backend.group_calls == [False]


def test_evaluate_without_ethics(monkeypatch):
    from tests.fakes import FakeBackend

    backend = FakeBackend(ethics=False)
    monkeypatch.setattr(registry, "BACKEND_REGISTRY", {"bologna": lambda: backend})
    registry.reset()
    with TestClient(create_app()) as c:
        assert c.post("/models/bologna/evaluate", json={}).json()["ethics"] is None
    registry.reset()


def test_health_probes(client):
    assert client.get("/health/live").json() == {"status": "alive"}
    ready = client.get("/health/ready")
    assert ready.status_code == 200 and ready.json() == {"status": "ready"}


def test_not_ready_before_backends_are_built(fake_backend):
    client = TestClient(create_app())  # no context manager: the lifespan does not run
    resp = client.get("/health/ready")
    assert resp.status_code == 503 and resp.json() == {"status": "not_ready"}


def test_cors_uses_configured_origins(monkeypatch, fake_backend):
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", " https://a.example,https://b.example, ")
    client = TestClient(create_app())
    ok = client.get("/health/live", headers={"Origin": "https://b.example"})
    rejected = client.get("/health/live", headers={"Origin": "https://c.example"})
    assert ok.headers["access-control-allow-origin"] == "https://b.example"
    assert "access-control-allow-origin" not in rejected.headers


def test_cors_defaults_to_wildcard(monkeypatch, fake_backend):
    monkeypatch.delenv("CORS_ALLOWED_ORIGINS", raising=False)
    client = TestClient(create_app())
    resp = client.get("/health/live", headers={"Origin": "https://a.example"})
    assert resp.headers["access-control-allow-origin"] == "https://a.example"

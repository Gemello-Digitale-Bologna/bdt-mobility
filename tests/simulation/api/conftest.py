from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from bdt_mobility.simulation.api import registry
from bdt_mobility.simulation.api.main import create_app
from tests.fakes import FakeBackend


@pytest.fixture
def fake_backend(monkeypatch):
    backend = FakeBackend()
    monkeypatch.setattr(registry, "BACKEND_REGISTRY", {"bologna": lambda: backend})
    registry.reset()
    yield backend
    registry.reset()


@pytest.fixture
def client(fake_backend):
    with TestClient(create_app()) as c:  # runs the lifespan: warms the fake backend up
        yield c

"""The dashboard in HTTP mode (``BDT_MOBILITY_API_URL``), against the API on a fake backend.

Data-free: exercises the whole dashboard -> HTTP adapter -> API -> backend chain.
"""

from __future__ import annotations

import importlib.util

import httpx
import pytest
import streamlit as st
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from bdt_mobility.simulation import http_adapter
from bdt_mobility.simulation.api import registry
from bdt_mobility.simulation.api.main import create_app
from tests.fakes import FakeBackend

pytestmark = pytest.mark.unit


def _clear_caches():
    st.cache_resource.clear()
    st.cache_data.clear()


def _serve(monkeypatch, backend):
    monkeypatch.setattr(registry, "BACKEND_REGISTRY", {"bologna": lambda: backend})
    registry.reset()
    real = http_adapter.HttpAdapter
    monkeypatch.setenv("BDT_MOBILITY_API_URL", "http://api.test")
    with TestClient(create_app(), raise_server_exceptions=False) as client:  # 500, as in prod
        monkeypatch.setattr(http_adapter, "HttpAdapter",
                            lambda base_url, model_key: real(model_key=model_key, client=client))
        _clear_caches()
        try:
            yield backend
        finally:
            _clear_caches()
            registry.reset()


@pytest.fixture
def backend(monkeypatch):
    yield from _serve(monkeypatch, FakeBackend())


@pytest.fixture
def groups_backend(monkeypatch):
    yield from _serve(monkeypatch, FakeBackend(groups=True))


@pytest.fixture
def api_down(monkeypatch):
    def refuse(request):
        raise httpx.ConnectError("connection refused", request=request)

    real = http_adapter.HttpAdapter
    client = httpx.Client(base_url="http://api.test", transport=httpx.MockTransport(refuse))
    monkeypatch.setenv("BDT_MOBILITY_API_URL", "http://api.test")
    monkeypatch.setattr(http_adapter, "HttpAdapter",
                        lambda base_url, model_key: real(model_key=model_key, client=client))
    _clear_caches()
    yield
    _clear_caches()


def _app() -> AppTest:
    spec = importlib.util.find_spec("bdt_mobility.simulation.dashboard")
    return AppTest.from_file(spec.origin, default_timeout=60)


def test_dashboard_runs_over_http(backend):
    at = _app()
    at.run()
    assert not at.exception
    assert backend.calls == [backend.calls[0]]  # one evaluation of the defaults
    assert len(at.slider) == 23
    assert any("Flusso riferimento" in md.value for md in at.markdown)
    assert not any("BDT_MOBILITY_API_URL" in md.value for md in at.markdown)  # no dev notes


def test_slider_change_reevaluates_once(backend):
    at = _app()
    at.run()
    at.slider(key="exempted vehicles %").set_value(0.30).run()
    assert not at.exception
    assert len(backend.calls) == 2
    assert backend.calls[1]["exempted vehicles %"] == pytest.approx(0.30)
    assert "modifica" in at.header[0].value
    at.run()  # an unrelated rerun does not evaluate again
    assert len(backend.calls) == 2


def test_compare_view(backend):
    at = _app()
    at.run()
    at.button[2].click().run()
    assert not at.exception
    assert at.session_state["__selected__"] == "Comparazione"


def test_slider_values_survive_language_switch_and_comparison(backend):
    """Sliders not rendered in a run lose their widget state: values must be restored."""
    at = _app()
    at.run()
    at.slider(key="exempted vehicles %").set_value(0.30).run()
    at.selectbox[0].set_value("English").run()  # language switch: st.rerun() before sliders
    assert not at.exception
    assert at.session_state["exempted vehicles %"] == pytest.approx(0.30)
    assert at.slider(key="exempted vehicles %").label.startswith("Exempted")

    at.button[2].click().run()  # to comparison (no sliders) ...
    at.button[0].click().run()  # ... and back
    assert not at.exception
    assert at.session_state["__selected__"] == "Simulazione"
    assert at.session_state["exempted vehicles %"] == pytest.approx(0.30)
    assert len(backend.calls) == 2  # no re-evaluation along the way


def test_api_down_shows_a_message_not_a_traceback(api_down):
    at = _app()
    at.run()
    assert not at.exception
    assert at.error and "servizio di simulazione" in at.error[0].value


def test_model_failure_during_session_shows_a_message(backend, monkeypatch):
    at = _app()
    at.run()

    def broken(_overrides, **_):
        raise RuntimeError("model failure")

    monkeypatch.setattr(backend, "evaluate", broken)
    at.slider(key="exempted vehicles %").set_value(0.30).run()
    assert not at.exception
    assert at.error and "servizio di simulazione" in at.error[0].value


def _map_view(at):
    return next((s for s in at.selectbox if s.label == "Mappa:"), None)


def test_no_area_map_without_fragility_groups(backend):
    at = _app()
    at.run()
    assert _map_view(at) is None


def test_area_map_over_http(groups_backend):
    at = _app()
    at.run()
    assert not at.exception
    assert _map_view(at).value == "areas"
    captions = [c.value for c in at.caption]
    assert any("Il 40%" in c for c in captions)
    assert any("(1, non coinvolte)" in c for c in captions)  # area 12 sends no drivers
    _map_view(at).set_value("zones").run()
    assert not at.exception
    assert not any("non coinvolte" in c.value for c in at.caption)


def test_groups_section_over_http(groups_backend):
    at = _app()
    at.run()
    assert not at.exception
    view = next(s for s in at.selectbox if s.label == "Vista:")
    assert view.value == "case" and any("si sovrappongono" in c.value for c in at.caption)
    view.set_value("group").run()
    assert not at.exception
    assert not any("si sovrappongono" in c.value for c in at.caption)


def test_no_groups_section_without_fragility_groups(backend):
    at = _app()
    at.run()
    assert not any(s.label == "Vista:" for s in at.selectbox)
    assert not at.toggle and backend.group_calls == [None]


def test_groups_toggle_reevaluates_without_groups(groups_backend):
    at = _app()
    at.run()
    assert at.toggle(key="fragility_groups").value is True
    assert groups_backend.group_calls == [True]
    at.toggle(key="fragility_groups").set_value(False).run()
    assert not at.exception
    assert groups_backend.group_calls == [True, False]
    assert groups_backend.calls[1] == groups_backend.calls[0]  # the switch is not a parameter
    assert not any(s.label == "Vista:" for s in at.selectbox) and _map_view(at) is None
    assert "modifica" in at.header[0].value
    at.run()
    assert len(groups_backend.calls) == 2


def test_comparison_says_whether_groups_were_on(groups_backend):
    at = _app()
    at.run()
    at.toggle(key="fragility_groups").set_value(False).run()
    at.button[2].click().run()  # compare: current scenario (off) against the saved example (on)
    assert not at.exception
    at.selectbox[2].set_value("Politica di esempio").run()
    captions = [c.value for c in at.caption]
    assert "Valutato senza i gruppi di fragilit\u00e0" in captions
    assert "Valutato con i gruppi di fragilit\u00e0" in captions
    at.button[0].click().run()  # back: the switch keeps its value, no new evaluation
    assert at.toggle(key="fragility_groups").value is False
    assert len(groups_backend.calls) == 2

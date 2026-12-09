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
from streamlit.util import calc_hash

from bdt_mobility.simulation import http_adapter
from bdt_mobility.simulation.api import registry
from bdt_mobility.simulation.api.main import create_app
from tests.fakes import FakeBackend

pytestmark = pytest.mark.unit


def _clear_caches():
    st.cache_resource.clear()
    st.cache_data.clear()


@pytest.fixture
def backend(monkeypatch):
    backend = FakeBackend()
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


def _goto(at: AppTest, url_path: str) -> AppTest:
    """Run the function page ``url_path`` (``AppTest.switch_page`` only takes script files)."""
    at._page_hash = calc_hash(url_path)
    return at.run()


PAGES = ["overview", "edit", "transport", "emissions", "ethics", "comparison"]


def test_dashboard_runs_over_http(backend):
    at = _app()
    at.run()
    assert not at.exception
    assert backend.calls == [backend.calls[0]]  # one evaluation of the defaults
    assert not at.slider  # overview first: no parameters
    assert any("Flusso riferimento" in md.value for md in at.markdown)
    assert not any("BDT_MOBILITY_API_URL" in md.value for md in at.markdown)  # no dev notes


@pytest.mark.parametrize("url_path", PAGES)
def test_every_page_renders(backend, url_path):
    at = _app()
    at.run()
    _goto(at, url_path)
    assert not at.exception
    assert at.sidebar.subheader[0].value.startswith("Digital Twin Studio")  # on every page
    assert at.header[0].value == {"overview": "Panoramica", "edit": "Modifica scenari",
                                  "transport": "Trasporti", "emissions": "Emissioni",
                                  "ethics": "Etica", "comparison": "Confronto"}[url_path]
    assert len(backend.calls) == 1


def test_focus_pages_split_the_kpis(backend):
    at = _app()
    at.run()
    transport = " ".join(md.value for md in _goto(at, "transport").markdown)
    emissions = " ".join(md.value for md in _goto(at, "emissions").markdown)
    assert "Flusso (" in transport and "Flusso (" not in emissions
    assert "Emissioni (" in emissions and "Emissioni (" not in transport


def test_slider_change_reevaluates_once_for_every_page(backend):
    at = _app()
    at.run()
    _goto(at, "edit")
    assert len(at.slider) == 23
    at.slider(key="exempted vehicles %").set_value(0.30).run()
    assert not at.exception
    assert len(backend.calls) == 2
    assert backend.calls[1]["exempted vehicles %"] == pytest.approx(0.30)
    assert "modifica" in at.sidebar.selectbox(key="active_scenario").placeholder
    at.run()  # an unrelated rerun does not evaluate again
    _goto(at, "transport")  # nor does another page: it shows the same scenario
    assert len(backend.calls) == 2
    assert at.session_state["__result__"] is not None


def test_slider_values_survive_language_switch_and_navigation(backend):
    """Sliders not rendered in a run lose their widget state: values must be restored."""
    at = _app()
    at.run()
    _goto(at, "edit")
    at.slider(key="exempted vehicles %").set_value(0.30).run()
    at.radio(key="language").set_value("EN").run()
    assert not at.exception
    assert at.session_state["exempted vehicles %"] == pytest.approx(0.30)
    assert at.slider(key="exempted vehicles %").label.startswith("Exempted")

    _goto(at, "comparison")  # no sliders ...
    _goto(at, "edit")  # ... and back
    assert not at.exception
    assert at.session_state["exempted vehicles %"] == pytest.approx(0.30)
    assert len(backend.calls) == 2  # no re-evaluation along the way


def test_sidebar_loads_a_saved_scenario_without_evaluating(backend):
    at = _app()
    at.run()
    _goto(at, "edit")
    example = at.sidebar.selectbox(key="active_scenario").value
    at.slider(key="exempted vehicles %").set_value(0.30).run()
    modified = at.session_state["__result__"]
    params = at.session_state["__evaluated_params__"]
    at.session_state["__saved_models__"]["altro"] = (modified, params)
    at.sidebar.selectbox(key="active_scenario").set_value(example).run()  # back to the example
    assert not at.exception
    assert at.session_state["exempted vehicles %"] == pytest.approx(0.15)
    assert at.session_state["__result__"] is not modified
    at.sidebar.selectbox(key="active_scenario").set_value("altro").run()
    assert at.session_state["exempted vehicles %"] == pytest.approx(0.30)
    assert at.session_state["__result__"] is modified
    assert len(backend.calls) == 2  # loading never evaluates


def test_api_down_shows_a_message_not_a_traceback(api_down):
    at = _app()
    at.run()
    assert not at.exception
    assert at.error and "servizio di simulazione" in at.error[0].value


def test_model_failure_during_session_shows_a_message(backend, monkeypatch):
    at = _app()
    at.run()

    def broken(_overrides):
        raise RuntimeError("model failure")

    monkeypatch.setattr(backend, "evaluate", broken)
    _goto(at, "edit")
    at.slider(key="exempted vehicles %").set_value(0.30).run()
    assert not at.exception
    assert at.error and "servizio di simulazione" in at.error[0].value

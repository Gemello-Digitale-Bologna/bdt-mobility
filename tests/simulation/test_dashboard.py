"""Smoke tests for the simulation dashboard.

Uses Streamlit's AppTest framework — the script only executes when at.run()
is called inside the test body, so there is no collection-time data loading.

Requires real data (same as the simulation model). Run with:
    uv run pytest -m simulation
"""
from __future__ import annotations

import importlib.util

import pytest
from streamlit.testing.v1 import AppTest

from tests.simulation.test_dashboard_http import PAGES, _goto

pytestmark = pytest.mark.simulation

_TIMEOUT = 120  # seconds — covers model init + 100-sample evaluate()


def _app() -> AppTest:
    spec = importlib.util.find_spec("bdt_mobility.simulation.dashboard")
    return AppTest.from_file(spec.origin, default_timeout=_TIMEOUT)


@pytest.fixture(scope="session")
def app():
    """Runs the dashboard once and returns the AppTest instance."""
    at = _app()
    at.run()
    return at


# ---------------------------------------------------------------------------
# Smoke
# ---------------------------------------------------------------------------

def test_dashboard_loads(app):
    assert not app.exception


# ---------------------------------------------------------------------------
# Initial state
# ---------------------------------------------------------------------------

def test_dashboard_title(app):
    assert app.sidebar.subheader[0].value.startswith("Digital Twin Studio")


def test_dashboard_starts_on_the_overview(app):
    assert app.header[0].value == "Panoramica"
    assert not app.slider


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("url_path", PAGES)
def test_every_page_renders(app, url_path):
    _goto(app, url_path)
    assert not app.exception


def test_edit_page_has_parameters_save_and_load(app):
    _goto(app, "edit")
    assert len(app.slider) > 0
    assert len(app.button) >= 2  # save, load
    assert app.sidebar.selectbox(key="active_scenario").options

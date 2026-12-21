"""The dashboard in HTTP mode (``BDT_MOBILITY_API_URL``), against the API on a fake backend.

Data-free: exercises the whole dashboard -> HTTP adapter -> API -> backend chain.
"""

from __future__ import annotations

import importlib.util
import json
import re

import httpx
import pytest
import streamlit as st
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest
from streamlit.util import calc_hash

from bdt_mobility.simulation import http_adapter
from bdt_mobility.simulation.api import registry
from bdt_mobility.simulation.api.main import create_app
from bdt_mobility.simulation.ui.i18n import texts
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
    assert at.metric  # the overview tiles
    assert not any("BDT_MOBILITY_API_URL" in md.value for md in at.markdown)  # no dev notes


def _menu(at: AppTest) -> list[str]:
    """The sidebar menu, in order: the page links and the headings, up to the divider."""
    items = []
    for el in at.sidebar:
        if el.type == "divider":
            break
        if el.type == "caption":
            items.append(el.value)
        elif el.type == "page_link":
            items.append(el.proto.label)
    return items


def test_menu_groups_the_pages_by_module(backend):
    at = _app()
    at.run()
    assert _menu(at) == ["Panoramica", "Modifica scenari", "Confronto",
                         "TRASPORTI", "Trasporti", "Emissioni", "FRAGILITÀ", "Fragilità"]


@pytest.mark.parametrize("url_path", PAGES)
def test_every_page_renders(backend, url_path):
    at = _app()
    at.run()
    _goto(at, url_path)
    assert not at.exception
    assert at.sidebar.subheader[0].value.startswith("Digital Twin Studio")  # on every page
    assert texts("it")[f"nav_{url_path}"] in at.header[0].value  # the name in the menu
    assert len(backend.calls) == 1


def test_focus_pages_split_the_kpis(backend):
    at = _app()
    at.run()
    groups = {}
    for page in ("transport", "emissions"):
        table = _goto(at, page).main.table[0].value  # the KPIs, above the charts
        groups[page] = " ".join(table["Gruppo"])
    assert "Flusso (" in groups["transport"] and "Flusso (" not in groups["emissions"]
    assert "Emissioni (" in groups["emissions"] and "Emissioni (" not in groups["transport"]


def test_each_chart_has_its_own_view(backend):
    at = _app()
    at.run()
    _goto(at, "transport")
    at.selectbox(key="view_flow_type").set_value("map").run()
    titles = [h.value for h in at.main.subheader]
    assert any(h.startswith("Veicoli in ingresso — Mappa") for h in titles)
    assert at.selectbox(key="view_traffic_type").value == "area"  # the other chart: its own
    assert at.slider(key="view_flow_time")  # the time of the map, under it
    assert not at.exception


def _tiles(at: AppTest) -> dict[str, tuple[str, str]]:
    return {m.label: (m.value, m.delta) for m in at.metric}


def test_overview_three_rows_of_the_active_scenario(backend):
    at = _app()
    at.run()
    tiles = _tiles(at)
    assert tiles["Ingressi"] == ("-21,7%", "-38.803 al giorno")
    assert tiles["Verso il trasporto pubblico"] == ("11.515 persone",
                                                    "6,4% degli ingressi al giorno")
    assert tiles["NOₓ al giorno"] == ("-7,3%", "-78,8 kg al giorno")
    assert tiles["Zone in calo"] == ("0 su 3", "nessuna zona in calo")  # fake: same zone series
    assert tiles["Picco di NOₓ"][1].startswith("alle ")
    # the fake case: one area raised from level 2 to 3 (high), with its 50 residents
    raised = next(m for m in at.metric if m.label == "Anziani: aree che peggiorano")
    assert (raised.value, raised.delta) == ("1 su 2", "+1 in livello alto (0 → 1)")
    assert "su 2" in raised.help and "Residenti nelle aree che salgono: 50" in raised.help
    assert all(m.help for m in at.metric)  # every tile explains its indicator
    labels = {m.label for m in at.metric}
    assert {"Ingressi", "NOₓ al giorno", "Anziani: aree che peggiorano"} <= labels  # 3 rows

    _goto(at, "edit")  # a new scenario: the overview follows the active one
    at.slider(key="exempted vehicles %").set_value(0.30).run()
    at.button(key="simulate").click().run()
    _goto(at, "overview")
    assert _tiles(at)["Ingressi"] != tiles["Ingressi"]


def test_comparison_of_a_scenario_against_a_reference(backend):
    at = _app()
    at.run()
    _goto(at, "comparison")  # the same scenario on both sides: no change
    table = at.main.dataframe[0].value.set_index("Indicatori")
    assert list(table.columns) == ["Dimensione", "Politica di esempio · Riferimento",
                                   "Politica di esempio · Scenario", "Variazione"]
    assert set(table["Variazione"]) == {"invariato"}

    _goto(at, "edit")  # the scenario: the example simulated again with fewer exemptions
    at.slider(key="exempted vehicles %").set_value(0.30).run()
    at.button(key="simulate").click().run()
    _goto(at, "comparison")
    at.selectbox(key="view_comparison_reference").set_value("Politica di esempio").run()
    table = at.main.dataframe[0].value.set_index("Indicatori")
    assert list(table.columns) == ["Dimensione", "Politica di esempio", "Nuovo scenario",
                                   "Variazione"]
    _goto(at, "overview")
    # the indicators of the overview; a case by its name ("Anziani: aree che peggiorano")
    assert set(table.index) == {m.label.split(":")[0] for m in at.metric}
    _goto(at, "comparison")
    assert table.loc["Ingressi", "Politica di esempio"] == "139.893 al giorno"
    assert table.loc["Ingressi", "Variazione"] == "+100,0% (+139.893 al giorno)"  # fake: x2
    assert table.loc["Anziani", "Variazione"] == "invariato"
    assert not at.main.subheader[2:] and at.info  # no pins: no charts
    assert not at.exception


def test_a_tile_opens_its_focus_page_a_fragility_one_on_its_case(backend):
    at = _app()
    at.run()
    at.button(key="open_nox_day").click().run()
    assert "Emissioni" in at.header[0].value and not at.exception
    _goto(at, "overview")
    at.session_state["view_ethics_case"] = "other"  # as if another case had been looked at
    at.button(key="open_case_elderly").click().run()
    assert "Fragilità" in at.header[0].value and not at.exception
    assert at.session_state["view_ethics_case"] == "elderly"
    assert at.button_group(key="view_ethics_case").value == "elderly"


def test_overview_without_ethics_has_two_rows(monkeypatch):
    backend = FakeBackend(ethics=False)
    monkeypatch.setattr(registry, "BACKEND_REGISTRY", {"bologna": lambda: backend})
    registry.reset()
    real = http_adapter.HttpAdapter
    monkeypatch.setenv("BDT_MOBILITY_API_URL", "http://api.test")
    with TestClient(create_app()) as client:
        monkeypatch.setattr(http_adapter, "HttpAdapter",
                            lambda base_url, model_key: real(model_key=model_key, client=client))
        _clear_caches()
        try:
            at = _app()
            at.run()
            assert not at.exception and at.metric
            assert not any(m.label.startswith("Anziani") for m in at.metric)
            assert "FRAGILITÀ" not in _menu(at)  # a module without pages: no heading
        finally:
            _clear_caches()
            registry.reset()


def test_fragility_page_levels_table_delta_and_groups(backend):
    """The fake case: area 1 (Area B, 50 residents) raised from level 2 to 3."""
    at = _app()
    at.run()
    _goto(at, "ethics")
    assert not at.exception
    # the case carries no population axis: both group filters off, on the total
    for axis in ("gender", "citizenship"):
        locked = at.button_group(key=f"ethics_{axis}_locked")
        assert locked.disabled and locked.options == ["Aggregato"]  # the total only
    cases = at.main.table[0].value.set_index("Caso")  # the indicators of every case, on top
    assert cases.loc["Anziani", "Aree che peggiorano"] == "1 su 2"
    assert cases.loc["Anziani", "Aree in livello alto, prima → dopo"] == "0 → 1"
    assert any("**1** aree salgono di livello (50 residenti)" in md.value for md in at.markdown)
    assert any("alto o molto alto: 0 → 1" in md.value for md in at.markdown)
    table = at.dataframe[0].value
    assert table["Area statistica"].tolist() == ["Area B"]  # only the raised areas
    assert table[["Senza policy", "Con policy"]].values.tolist() == [["Media", "Alta"]]
    at.toggle(key="view_ethics_raised_only").set_value(False).run()
    assert at.dataframe[0].value["Area statistica"].tolist() == ["Area B", "Area A"]
    assert any("Media della città" in c.value for c in at.caption)  # groups: city mean
    assert at.button(key="download_fragility_delta").label == "Scarica dati"  # the zone CSV
    assert at.button(key="download_fragility_levels").label == "Scarica dati"  # the area CSV


def test_the_area_picked_is_outlined_on_the_map_and_first_in_the_table(backend):
    at = _app()
    at.run()
    _goto(at, "ethics")
    assert at.dataframe[0].value["Area statistica"].tolist() == ["Area B"]  # only the raised
    at.session_state["view_ethics_area"] = 0  # Area A, as a click does: not raised ...
    at.run()
    table = at.dataframe[0].value
    assert table["Area statistica"].tolist() == ["Area A", "Area B"]  # ... still in the table
    assert any("**Area A**" in md.value for md in at.markdown)
    outline = json.loads(at.get("plotly_chart")[0].proto.spec)["data"][-1]
    assert outline["marker"]["line"]["width"] == 4 and outline["customdata"] == [[0]]
    _goto(at, "overview")  # the pick is kept with the page
    _goto(at, "ethics")
    assert at.dataframe[0].value["Area statistica"].tolist()[0] == "Area A"
    at.button(key="fragility_clear_area").click().run()
    assert at.session_state["view_ethics_area"] is None
    assert at.dataframe[0].value["Area statistica"].tolist() == ["Area B"]
    traces = json.loads(at.get("plotly_chart")[0].proto.spec)["data"]
    assert all(tr.get("marker", {}).get("line", {}).get("width") != 4 for tr in traces)


def test_focus_pages_describe_what_they_show_and_the_active_scenario(backend):
    at = _app()
    at.run()
    _goto(at, "transport")
    text = " ".join(md.value for md in at.main.markdown)
    assert "Quanti veicoli entrano nell'area della policy" in text
    assert "cambiano di **-38.803** veicoli (-21,7%): 11.515 viaggi passano" in text
    assert any("Veicoli che entrano nell'area, all'ora. Ogni 5 minuti" in c.value
               for c in at.main.caption)
    _goto(at, "emissions")
    text = " ".join(md.value for md in at.main.markdown)
    assert "cambiano di **-78,8 kg** (-7,3%)" in text
    _goto(at, "ethics")
    text = " ".join(md.value for md in at.main.markdown)
    assert "Chi è più esposto agli effetti della policy" in text
    assert "**Anziani.** La fragilità delle persone anziane" in text
    assert sum("ΔMPI" in c.value for c in at.main.caption) == 2  # groups and zones
    assert not at.exception


#: A key of the texts shown as is: a text missing in a language (``t`` returns the key).
_RAW_KEY = re.compile(r"\b(?:nav|overview|ethics|ethical|chart|focus|plot|viz|header|btn|comparison"
                      r"|dialog|sidebar|scenario|params|kpi|csv|error|spinner)_[a-z0-9_]+\b")


def _shown(at: AppTest) -> list[str]:
    """Every text of the page: contents, labels, helps."""
    texts = []
    for kind in ("markdown", "caption", "header", "subheader", "info", "warning", "error",
                 "metric", "button", "selectbox", "radio", "toggle", "checkbox", "expander",
                 "button_group", "slider", "multiselect"):
        for element in at.get(kind):
            for attribute in ("value", "label", "delta", "help", "placeholder"):
                value = getattr(element, attribute, None)
                if isinstance(value, str):
                    texts.append(value)
    return texts


def test_every_text_shown_exists_in_both_languages(backend):
    at = _app()
    at.run()
    for lang in ("EN", "IT"):
        at.radio(key="language").set_value(lang).run()
        for url_path in PAGES:
            _goto(at, url_path)
            raw = [m.group() for text in _shown(at) for m in _RAW_KEY.finditer(text)]
            assert not raw, (lang, url_path, raw)
            assert not at.exception


def test_levels_csv_has_every_area_and_group(backend):
    from bdt_mobility.simulation.ui.data import load_context
    from bdt_mobility.simulation.ui.modules.ethics.charts import levels_dataframe
    from tests.fakes import fake_output

    at = _app()
    at.run()  # a session, for the translations
    ctx = load_context()
    df = levels_dataframe(ctx, fake_output(), "elderly")
    assert df["Area statistica"].tolist() == ["Area A", "Area B"]  # one group: the total
    assert df["Codice area"].tolist() == [10, 20]
    assert df[["Senza policy", "Con policy"]].values.tolist() == [["Bassa", "Bassa"],
                                                                  ["Media", "Alta"]]


def test_chart_titles_carry_the_view(backend):
    at = _app()
    at.run()
    _goto(at, "transport")
    assert "Veicoli in ingresso — Intera Area Urbana" in [h.value for h in at.subheader]
    _goto(at, "ethics")
    titles = [h.value for h in at.subheader]
    assert "Livello di fragilità per area statistica — Anziani · Tutta la popolazione" in titles
    assert "Gruppi della popolazione — Anziani" in titles


def _draw_every_chart():
    """Every chart of the registry, drawn for the fake output, as the comparison does."""
    import streamlit as st

    from bdt_mobility.simulation.ui.data import load_context
    from bdt_mobility.simulation.ui.modules import CHARTS
    from bdt_mobility.simulation.ui.utils.timesteps import to_time
    from tests.fakes import fake_output

    ctx = load_context()
    params = {"zone": 0, "time": (to_time(0), to_time(86400)), "case": "elderly",
              "group": "total/total", "only_raised": False, "area": 1}
    for chart_id, chart in CHARTS.items():
        st.subheader(chart.title(ctx, params))
        chart.draw(ctx, fake_output(), params, key=chart_id)


def test_every_chart_draws_from_its_parameters(backend):
    at = AppTest.from_function(_draw_every_chart, default_timeout=60)
    at.run()
    assert not at.exception
    from bdt_mobility.simulation.ui.modules import CHARTS

    assert len(at.subheader) == len(CHARTS)
    assert "Gruppi della popolazione — Anziani · Area B" in [h.value for h in at.subheader]


def _pinned_titles(at: AppTest) -> list[str]:
    _goto(at, "comparison")
    pickers = ("Riferimento", "Scenario")
    return [h.value for h in at.main.subheader if h.value not in pickers]


def test_pin_the_same_chart_with_two_views_and_unpin_them(backend):
    at = _app()
    at.run()
    _goto(at, "transport")
    assert at.button(key="pin_flow").label == "Fissa"
    at.button(key="pin_flow").click().run()  # the whole area
    assert at.button(key="pin_flow").label == "Togli"  # pinned, with this view
    at.selectbox(key="view_flow_type").set_value("map").run()
    assert at.button(key="pin_flow").label == "Fissa"  # another view: not pinned yet
    at.button(key="pin_flow").click().run()
    titles = _pinned_titles(at)
    assert titles[0] == "Veicoli in ingresso — Intera Area Urbana"
    assert titles[1].startswith("Veicoli in ingresso — Mappa")
    assert len(titles) == 2 and not at.exception
    assert at.header[0].value == "Confronto"

    at.button(key=f"unpin_{at.session_state['__pinned__'][0]['id']}").click().run()
    assert _pinned_titles(at) == titles[1:]  # the other pin stays
    _goto(at, "transport")  # the focus page agrees: its view (the map, kept) is pinned ...
    assert at.button(key="pin_flow").label == "Togli"
    at.selectbox(key="view_flow_type").set_value("area").run()
    assert at.button(key="pin_flow").label == "Fissa"  # ... the whole area no more
    _goto(at, "comparison")
    at.button(key="unpin_all").click().run()
    assert not at.session_state["__pinned__"]
    assert any("Nessun grafico fissato" in i.value for i in at.info)


def test_multiple_zones_without_any_picked_show_every_zone(backend):
    at = _app()
    at.run()
    _goto(at, "transport")
    at.selectbox(key="view_flow_type").set_value("zones").run()
    at.checkbox(key="view_flow_multi_zone").check().run()
    assert not at.exception
    assert "Veicoli in ingresso — Centro, Nord, Sud" in [h.value for h in at.main.subheader]
    at.button(key="pin_flow").click().run()  # pinned with every zone
    _goto(at, "comparison")
    assert not at.exception


def test_every_view_keeps_its_settings_across_pages_and_languages(backend):
    at = _app()
    at.run()
    _goto(at, "transport")
    at.selectbox(key="view_flow_type").set_value("map").run()
    _goto(at, "ethics")
    at.toggle(key="view_ethics_raised_only").set_value(False).run()
    _goto(at, "comparison")
    at.selectbox(key="view_comparison_reference").set_value("Politica di esempio").run()
    _goto(at, "emissions")  # its own settings: the whole area
    assert at.selectbox(key="view_emissions_type").value == "area"
    _goto(at, "transport")  # the language changes here: the browser sends the label "Mappa"
    at.radio(key="language").set_value("EN").run()
    assert at.selectbox(key="view_flow_type").value == "map"
    for url_path in ("ethics", "comparison", "transport"):
        _goto(at, url_path)
        assert not at.exception
    assert "Inflow — Map 06:00" in [h.value for h in at.main.subheader]
    _goto(at, "ethics")
    assert at.toggle(key="view_ethics_raised_only").value is False
    _goto(at, "comparison")
    assert at.selectbox(key="view_comparison_reference").value == "Politica di esempio"


def test_pinned_fragility_charts_keep_their_parameters(backend):
    at = _app()
    at.run()
    _goto(at, "ethics")
    at.toggle(key="view_ethics_raised_only").set_value(False).run()
    for chart in ("fragility_levels", "fragility_groups", "fragility_delta"):
        at.button(key=f"pin_{chart}").click().run()
    pinned = at.session_state["__pinned__"]
    assert [p["chart"] for p in pinned] == ["fragility_levels", "fragility_groups",
                                            "fragility_delta"]
    assert pinned[0]["params"] == {"case": "elderly", "group": "total/total",
                                   "only_raised": False}
    titles = _pinned_titles(at)
    assert not at.exception and len(titles) == 3
    assert len(at.get("plotly_chart")) == 2 * 4  # A and B: levels, groups, delta map + histogram


def _pending(at: AppTest) -> bool:
    """The sidebar warns of parameters not simulated yet."""
    return any("non ancora simulati" in w.value for w in at.sidebar.warning)


def _unsaved(at: AppTest) -> bool:
    """The sidebar warns of a new scenario not saved."""
    return any("non salvato" in w.value for w in at.sidebar.warning)


def _new_scenario(at: AppTest) -> bool:
    """The sidebar shows a new scenario, not one of the saved ones."""
    selector = at.sidebar.selectbox(key="active_scenario")
    return selector.value is None and selector.placeholder == "Nuovo scenario"


def test_sliders_do_not_evaluate_until_simulate(backend):
    at = _app()
    at.run()
    _goto(at, "edit")
    assert len(at.slider) == 23
    assert at.button(key="simulate").disabled and not _pending(at)  # nothing to simulate
    at.slider(key="exempted vehicles %").set_value(0.30).run()
    assert not at.exception
    assert len(backend.calls) == 1  # moving a slider does not evaluate
    assert _pending(at) and not at.button(key="simulate").disabled
    assert _new_scenario(at) and _unsaved(at)
    assert not at.sidebar.button  # nothing simulated to save yet


def test_simulate_makes_the_result_active_for_every_page(backend):
    at = _app()
    at.run()
    before = at.session_state["__result__"]
    _goto(at, "edit")
    at.slider(key="exempted vehicles %").set_value(0.30).run()
    at.button(key="simulate").click().run()
    assert not at.exception
    assert len(backend.calls) == 2
    assert backend.calls[1]["exempted vehicles %"] == pytest.approx(0.30)
    assert not _pending(at) and at.button(key="simulate").disabled
    assert _new_scenario(at) and _unsaved(at)  # simulated, still not saved
    simulated = at.session_state["__result__"]
    assert simulated is not before
    for url_path in ("overview", "transport", "emissions", "ethics", "comparison"):
        _goto(at, url_path)  # every page shows the simulated scenario, none evaluates again
        assert not at.exception
        assert at.session_state["__result__"] is simulated
    assert len(backend.calls) == 2


def test_slider_values_survive_language_switch_and_navigation(backend):
    """Sliders not rendered in a run lose their widget state: changes not simulated yet must
    be restored, and stay pending."""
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
    assert not at.button(key="simulate").disabled  # still to simulate
    assert len(backend.calls) == 1  # no evaluation along the way


def test_loading_a_saved_scenario_sets_the_sliders_without_evaluating(backend):
    at = _app()
    at.run()
    _goto(at, "edit")
    example = at.sidebar.selectbox(key="active_scenario").value
    at.slider(key="exempted vehicles %").set_value(0.30).run()
    at.button(key="simulate").click().run()
    modified = at.session_state["__result__"]
    params = at.session_state["__evaluated_params__"]
    at.session_state["__saved_models__"]["altro"] = (modified, params)
    at.sidebar.selectbox(key="active_scenario").set_value(example).run()  # back to the example
    assert not at.exception
    assert at.session_state["exempted vehicles %"] == pytest.approx(0.15)
    assert at.session_state["__result__"] is not modified
    assert at.button(key="simulate").disabled  # the sliders are the loaded scenario
    at.sidebar.selectbox(key="active_scenario").set_value("altro").run()
    assert at.session_state["exempted vehicles %"] == pytest.approx(0.30)
    assert at.session_state["__result__"] is modified
    assert len(backend.calls) == 2  # loading never evaluates


def test_reselecting_the_scenario_discards_changes_not_simulated(backend):
    at = _app()
    at.run()
    _goto(at, "edit")
    example = at.sidebar.selectbox(key="active_scenario").value
    at.slider(key="exempted vehicles %").set_value(0.30).run()
    assert at.sidebar.selectbox(key="active_scenario").value is None  # a new scenario
    _goto(at, "overview")  # the warning stays visible on every page
    assert _pending(at)
    at.sidebar.selectbox(key="active_scenario").set_value(example).run()
    assert not at.exception
    assert at.session_state["exempted vehicles %"] == pytest.approx(0.15)
    assert not _pending(at)
    assert len(backend.calls) == 1


def test_the_unsaved_warning_stays_until_a_saved_scenario_is_active(backend):
    at = _app()
    at.run()
    assert not at.sidebar.warning and not _new_scenario(at)  # the example, saved
    _goto(at, "edit")
    at.slider(key="exempted vehicles %").set_value(0.30).run()
    at.button(key="simulate").click().run()
    for url_path in ("overview", "comparison"):  # on every page, with a save button
        _goto(at, url_path)
        assert _new_scenario(at) and _unsaved(at) and not _pending(at)
        assert at.sidebar.button(key="sidebar_save")
    # saving, as the save dialog does: the scenario takes its name
    at.session_state["__saved_models__"]["altro"] = (at.session_state["__result__"],
                                                     at.session_state["__evaluated_params__"])
    at.session_state["__model_name__"] = "altro"
    at.session_state["__model_changed__"] = False
    at.run()
    assert not at.sidebar.warning
    assert at.sidebar.selectbox(key="active_scenario").value == "altro"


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
    at.button(key="simulate").click().run()
    assert not at.exception
    assert at.error and "servizio di simulazione" in at.error[0].value


def test_changes_are_green_for_the_better_and_red_for_the_worse():
    from bdt_mobility.simulation.ui.utils.format import change as _change

    assert _change(100, 90, "kg", 0, better=-1) == ("-10,0% (-10 kg)", 1)  # less: better
    assert _change(100, 110, "kg", 0, better=-1)[1] == -1
    assert _change(100, 110, "kg", 0, better=1)[1] == 1  # more: better
    assert _change(1.0, 1.04, "kg", 1, better=-1) == ("invariato", 0)  # within the rounding
    assert _change(100, 90, None, 1, better=-1)[0] == "-10,0%"


def test_every_chart_of_a_module_is_in_its_charts():
    """A chart left out of CHARTS could be pinned, then the comparison could not draw it."""
    from bdt_mobility.simulation.ui.charts import Chart
    from bdt_mobility.simulation.ui.modules import ethics, transport

    for package in (transport, ethics):
        declared = {c.id for c in vars(package.charts).values() if isinstance(c, Chart)}
        assert declared == {c.id for c in package.MODULE.charts}, package.__name__

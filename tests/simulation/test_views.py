"""Dashboard figures from plain series (no model, no data)."""

from __future__ import annotations

import datetime
import json

import pytest

from bdt_mobility.simulation.ui.modules.ethics.charts import plot_ethics_map
from bdt_mobility.simulation.ui.modules.transport.plots import series_figure
from bdt_mobility.simulation.ui.utils.style import in_dimension
from tests.fakes import FakeBackend, fake_output

pytestmark = pytest.mark.unit

LABELS = dict(label="x", unit="u", map_label="x", map_unit="u")


@pytest.fixture(scope="module")
def zones():
    return FakeBackend().zones()


@pytest.fixture
def result():
    return fake_output(scale=0.5)


@pytest.mark.parametrize("metric", ["inflow", "traffic", "emissions"])
def test_total_view(metric, result, zones):
    fig = series_figure(result.series[metric], 0, None, zones, **LABELS)
    names = [trace.type for trace in fig.data]
    assert names == ["heatmap", "scatter", "scatter"]
    reference, modified = fig.data[1].y, fig.data[2].y
    assert modified[10] == pytest.approx(0.5 * reference[10])


def test_per_hour(result, zones):
    fig = series_figure(result.series["inflow"], 0, None, zones, per_hour=True, **LABELS)
    assert fig.data[2].y[0] == pytest.approx(12 * result.series["inflow"].modified[0])


def test_zone_selection_sums_rows(result, zones):
    fig = series_figure(result.series["traffic"], [0, 2], None, zones, **LABELS)
    s = result.series["traffic"]
    assert fig.data[2].y[5] == pytest.approx(s.modified_zone[0, 5] + s.modified_zone[2, 5])
    assert fig.data[1].y[5] == pytest.approx(s.base_zone[0, 5] + s.base_zone[2, 5])


@pytest.mark.parametrize("time", [
    datetime.datetime(2000, 1, 1, 6, 0),
    (datetime.datetime(2000, 1, 1, 6, 0), datetime.datetime(2000, 1, 1, 9, 0)),
])
def test_map_view(result, zones, time):
    fig = series_figure(result.series["emissions"], -1, time, zones, **LABELS)
    assert fig.data[0].type == "choroplethmap"
    assert len(fig.data[0].z) == 3


def test_a_figure_takes_the_colors_of_its_dimension(result, zones):
    def scale():
        fig = series_figure(result.series["emissions"], -1, None, zones, **LABELS)
        return fig.layout.coloraxis.colorscale

    with in_dimension("emissions"):
        greys = scale()
        band = series_figure(result.series["emissions"], 0, None, zones, **LABELS).data[0]
    assert greys != scale()  # outside: the default dimension, transport
    assert band.colorscale[2][1] == "rgba(37, 37, 37, 1.0)"  # the color of emissions, opaque


def test_ethics_map(result, zones):
    m = result.ethics["elderly"]["total/total"]
    fig = plot_ethics_map(m.values, zones, label="ΔMPI", column=m.column, year=2023,
                          year_label="anno")
    assert fig.data[0].type == "choroplethmap"


def test_ethics_map_rejects_unknown_zone(zones):
    with pytest.raises(ValueError, match="Unexpected zone keys"):
        plot_ethics_map({99: 1.0}, zones, label="x", column="c", year=2023, year_label="anno")


def test_the_csv_of_a_download_is_a_safe_javascript_string():
    import pandas as pd

    from bdt_mobility.simulation.ui.widgets import _download_js

    tricky = pd.DataFrame({"zona": ["a`b ${x} \\ ' </script>"]})
    html = _download_js("Scarica", "dati.csv", tricky)
    assert html.count("</script>") == 1  # only the closing tag of the script
    literal = html.split("new Blob([", 1)[1].split("], {type", 1)[0]
    assert json.loads(literal.replace("<\\/", "</")) == tricky.to_csv()  # the CSV, unchanged
    assert 'const name = "dati.csv";' in html

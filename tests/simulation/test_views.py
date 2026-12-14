"""Dashboard figures from plain series (no model, no data)."""

from __future__ import annotations

import datetime

import numpy as np
import pytest

from bdt_mobility.simulation.plot import plot_area_map, plot_ethics_map, set_map
from bdt_mobility.simulation.view import plot_emissions, plot_flow, plot_traffic
from tests.fakes import FakeBackend, fake_output

pytestmark = pytest.mark.unit


@pytest.fixture(scope="module", autouse=True)
def zones():
    set_map(FakeBackend().zones())


@pytest.fixture
def result():
    return fake_output(scale=0.5)


@pytest.mark.parametrize("plot", [plot_flow, plot_traffic, plot_emissions])
def test_total_view(plot, result):
    fig = plot(result, 0)
    names = [trace.type for trace in fig.data]
    assert names == ["heatmap", "scatter", "scatter"]
    reference, modified = fig.data[1].y, fig.data[2].y
    assert modified[10] == pytest.approx(0.5 * reference[10])


def test_flow_is_per_hour(result):
    fig = plot_flow(result, 0)
    assert fig.data[2].y[0] == pytest.approx(12 * result.series["inflow"].modified[0])


def test_zone_selection_sums_rows(result):
    fig = plot_traffic(result, [0, 2])
    s = result.series["traffic"]
    assert fig.data[2].y[5] == pytest.approx(s.modified_zone[0, 5] + s.modified_zone[2, 5])
    assert fig.data[1].y[5] == pytest.approx(s.base_zone[0, 5] + s.base_zone[2, 5])


@pytest.mark.parametrize("time", [
    datetime.datetime(2000, 1, 1, 6, 0),
    (datetime.datetime(2000, 1, 1, 6, 0), datetime.datetime(2000, 1, 1, 9, 0)),
])
def test_map_view(result, time):
    fig = plot_emissions(result, -1, time)
    assert fig.data[0].type == "choroplethmap"
    assert len(fig.data[0].z) == 3


def test_ethics_map(result):
    m = result.ethics["elderly"]["total/total"]
    fig = plot_ethics_map(m.values, label="ΔMPI", column=m.column, year=2023)
    assert fig.data[0].type == "choroplethmap"


def test_ethics_map_rejects_unknown_zone():
    with pytest.raises(ValueError, match="Unexpected zone keys"):
        plot_ethics_map({99: 1.0}, label="x", column="c", year=2023)


def test_area_map_marks_flagged_areas():
    out = fake_output(groups=True)
    m = out.ethics_areas["elderly"]["total/total"]
    fig = plot_area_map(FakeBackend().areas(), m.values, label="ΔMPI", column=m.column, year=2023,
                        flagged=out.flagged_areas, flagged_label="less reliable")
    assert [d.type for d in fig.data] == ["choroplethmap", "scattermap"]
    assert list(fig.data[1].hovertext) == ["C"]
    assert np.isnan(fig.data[0].z[1])  # area 12 sends no drivers: blank


def test_area_map_without_flagged_areas():
    fig = plot_area_map(FakeBackend().areas(), {11: 0.1}, label="x", column="c", year=2023)
    assert [d.type for d in fig.data] == ["choroplethmap"]


def test_area_dataframe():
    from bdt_mobility.simulation.ui.components.ethics import area_dataframe

    labels = {"gender": {"total": "Tot"}, "citizenship": {"total": "Tot"}}
    df = area_dataframe(FakeBackend().areas(), fake_output(groups=True), "elderly", labels)
    assert df.index.tolist() == ["A", "B", "C"] and df.columns[1] == "Tot / Tot"
    assert df.iloc[:, 0].tolist() == [11, 12, 13]

"""The charts of the focus pages, by id.

A chart has a title and a drawing for one scenario, both from the parameters of the view
(the zones and time of the visualization settings, the case and group of the fragility…), so that
the same chart can be drawn again, with the same parameters, for another scenario.

To add a chart to a focus page:

1. the figure in ``plot.py`` (or ``view.py``), from the data of a ``MobilityOutput``;
2. its title and drawing in the component of its dimension (``components/``), taking
   ``params``: plain values of the view;
3. an entry in :data:`CHARTS`;
4. a :func:`chart_section` in its page (``pages/focus.py``).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from typing import Any

from bdt_mobility.simulation.ui.components import ethics, transport
from bdt_mobility.simulation.ui.widgets import title_with_download


@dataclass(frozen=True)
class Chart:
    """``title(ctx, params)``, in the current language, and ``draw(ctx, result, params, key)``,
    in the current container (``key`` prefixes the keys of its elements)."""

    title: Callable[[Any, dict], str]
    draw: Callable[[Any, Any, dict, str], None]


def _transport(name):
    return Chart(title=partial(transport.chart_title, name), draw=partial(transport.draw, name))


CHARTS: dict[str, Chart] = {
    **{name: _transport(name) for name in transport.CHARTS},
    "fragility_levels": Chart(title=ethics.levels_title, draw=ethics.draw_levels),
    "fragility_groups": Chart(title=ethics.groups_title, draw=ethics.draw_groups),
    "fragility_delta": Chart(title=ethics.delta_title, draw=ethics.draw_delta),
}


def chart_section(ctx, result, chart_id, params, *, help=None, download=None, body=None):
    """Title of the chart (with its ``help``), with a download button when ``download`` (a
    callable opening the dialog) is given, then ``body()``, e.g. an interactive version, or the
    chart's own drawing. Returns what ``body`` returns."""
    chart = CHARTS[chart_id]
    if title_with_download(chart.title(ctx, params),
                           f"download_{chart_id}" if download else None, help=help):
        download()
    if body is not None:
        return body()
    chart.draw(ctx, result, params, key=chart_id)
    return None

"""The charts of the focus pages, by id.

A chart has a title and a drawing for one scenario, both from the parameters of the view
(the zones and time of the visualization settings, the case and group of the fragility…), so that
the same chart can be drawn again, with the same parameters, for another scenario.

To add a chart to a focus page:

1. the figure in ``plot.py`` (or ``view.py``), from the data of a ``MobilityOutput``;
2. its title and drawing in the component of its dimension (``components/``), taking
   ``params``: plain values of the view;
3. an entry in :data:`CHARTS`;
4. a :func:`chart_section` in its page (``pages/focus.py``): its title, download and pin
   buttons, then the chart.

Pinned with the parameters of its view, a chart is drawn again in the comparison for two
scenarios (:mod:`~bdt_mobility.simulation.ui.pins`).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from typing import Any

import streamlit as st

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui import pins
from bdt_mobility.simulation.ui.components import ethics, transport
from bdt_mobility.simulation.ui.widgets import title_with_actions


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
    """Title of the chart (with its ``help``) beside a download button, when ``download`` (a
    callable opening the dialog) is given, and the pin button of the chart with ``params``; then
    ``body()``, e.g. an interactive version, or the chart's own drawing. Returns what ``body``
    returns."""
    chart = CHARTS[chart_id]
    actions = title_with_actions(chart.title(ctx, params), chart_id, help=help)
    with actions:
        if download is not None and st.button(t("btn_download"), type="primary",
                                               key=f"download_{chart_id}"):
            download()
        pin_button(chart_id, params)
    if body is not None:
        return body()
    chart.draw(ctx, result, params, key=chart_id)
    return None


def pin_button(chart_id, params):
    """Pin the chart with ``params`` to the comparison, or unpin it."""
    pinned = pins.is_pinned(chart_id, params)
    st.button(t("btn_unpin" if pinned else "btn_pin"), key=f"pin_{chart_id}",
              icon=":material/keep_off:" if pinned else ":material/keep:",
              help=t("btn_pin_help"), on_click=pins.toggle, args=(chart_id, params))

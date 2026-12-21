"""The charts of the dashboard: what a chart is (:class:`Chart`) and how a focus page draws it
(:func:`chart_section`). Each module declares its own (``charts.py`` of
:mod:`~bdt_mobility.simulation.ui.modules`); the registry of them all, by id, is
:data:`bdt_mobility.simulation.ui.modules.CHARTS`.

To add a chart to a module:

1. a :class:`Chart` in the ``charts.py`` of the module: its figure, title, description, help and
   download, from ``params``, plain values of the view, and in its ``CHARTS``;
2. a :func:`chart_section` in a page of the module (its ``pages.py``): the title with the
   controls of its view and the download and pin buttons, the description, then the chart.

Pinned with the parameters of its view, a chart is drawn again in the comparison for two
scenarios (:mod:`~bdt_mobility.simulation.ui.state.pins`).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import streamlit as st

from bdt_mobility.simulation.ui.i18n import t
from bdt_mobility.simulation.ui.state import pins
from bdt_mobility.simulation.ui.utils.style import current_dimension
from bdt_mobility.simulation.ui.widgets import dimension, title_row

__all__ = ["Chart", "chart_section", "text"]


@dataclass(frozen=True)
class Chart:
    """A chart of a focus page, all from the parameters of its view (``params``, plain values:
    the zones and time of the settings, the case and group of the fragility…), so that it can be
    drawn again for another scenario.

    ``id``: unique among the modules (the key of its widgets and of its pins);
    ``title(ctx, params)`` and ``description(ctx, params)`` (how to read it), in the current
    language; ``help``: the key of the help of its title; ``draw(ctx, result, params, key)`` in
    the current container (``key`` prefixes the keys of its elements);
    ``download(ctx, result, params)`` opens the dialog of its CSV; ``settings(ctx, below)`` draws
    the controls of its view in a popover beside its buttons, or in ``below``, a container under
    the chart (e.g. the time of a map), and returns the parameters they set.
    """

    id: str
    title: Callable[[Any, dict], str]
    draw: Callable[[Any, Any, dict, str], None]
    description: Callable[[Any, dict], str] | None = None
    help: str | None = None
    download: Callable[[Any, Any, dict], None] | None = None
    settings: Callable[[Any, Any], dict] | None = None


def text(key):
    """A ``description`` that does not depend on the parameters: the text ``key``."""
    return lambda ctx, params: t(key)


def chart_section(ctx, result, chart, params, *, body=None):
    """Title of the ``chart`` (with its help) beside the controls of its view, its download
    button, if it has them, and the pin button of the chart with ``params`` and those of the
    controls; then its description, then ``body()``, e.g. an interactive version, or the chart's
    own drawing, and the controls under it. Returns what ``body`` returns."""
    c_title, actions = title_row(chart.id)
    content = st.container()
    below = st.container()  # drawn first, shown under the chart
    with actions:
        if chart.settings is not None:
            # the popover opens outside the page: in the dimension again, for its colors
            with (st.popover(t("viz_settings"), icon=":material/tune:"),
                  dimension(current_dimension(), chart.id)):
                params = params | chart.settings(ctx, below)
        if chart.download is not None and st.button(t("btn_download"), type="primary",
                                                     icon=":material/download:",
                                                     key=f"download_{chart.id}"):
            chart.download(ctx, result, params)
        pin_button(chart.id, params)
    c_title.subheader(chart.title(ctx, params), help=t(chart.help) if chart.help else None)
    with content:
        if chart.description is not None:
            st.caption(chart.description(ctx, params))
        if body is not None:
            return body()
        chart.draw(ctx, result, params, key=chart.id)
    return None


def pin_button(chart_id, params):
    """Pin the chart with ``params`` to the comparison, or unpin it."""
    pinned = pins.is_pinned(chart_id, params)
    st.button(t("btn_unpin" if pinned else "btn_pin"), key=f"pin_{chart_id}",
              type="secondary" if pinned else "primary",
              icon=":material/keep_off:" if pinned else ":material/keep:",
              help=t("btn_pin_help"), on_click=pins.toggle,
              args=(chart_id, params, current_dimension()))

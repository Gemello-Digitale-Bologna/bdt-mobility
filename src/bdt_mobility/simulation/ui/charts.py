"""The charts of the focus pages, by id: those declared by the components (``CHARTS`` of
:mod:`~bdt_mobility.simulation.ui.components.transport`, ``.emissions`` and ``.ethics``), each a
:class:`~bdt_mobility.simulation.ui.components.Chart` drawn from the parameters of its view, so
that the same chart can be drawn again, with the same parameters, for another scenario.

To add a chart to a focus page:

1. the figure in ``plot.py`` (or ``view.py``), from the data of a ``MobilityOutput``;
2. a ``Chart`` in ``CHARTS`` of the component of its dimension (``components/``): its title,
   drawing, description, help and download, from ``params``, plain values of the view;
3. a :func:`chart_section` in its page (``pages/focus.py``): its title with the download and pin
   buttons, its description, then the chart.

Pinned with the parameters of its view, a chart is drawn again in the comparison for two
scenarios (:mod:`~bdt_mobility.simulation.ui.pins`).
"""

from __future__ import annotations

import streamlit as st

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui.components import Chart, emissions, ethics, transport
from bdt_mobility.simulation.ui.state import pins
from bdt_mobility.simulation.ui.widgets import title_with_actions

CHARTS: dict[str, Chart] = {**transport.CHARTS, **emissions.CHARTS, **ethics.CHARTS}


def chart_section(ctx, result, chart_id, params, *, body=None):
    """Title of the chart (with its help) beside its download button, if it has one, and the
    pin button of the chart with ``params``; then its description, then ``body()``, e.g. an
    interactive version, or the chart's own drawing. Returns what ``body`` returns."""
    chart = CHARTS[chart_id]
    actions = title_with_actions(chart.title(ctx, params), chart_id,
                                 help=t(chart.help) if chart.help else None)
    with actions:
        if chart.download is not None and st.button(t("btn_download"), type="primary",
                                                     key=f"download_{chart_id}"):
            chart.download(ctx, result, params)
        pin_button(chart_id, params)
    if chart.description is not None:
        st.caption(chart.description(ctx, params))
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

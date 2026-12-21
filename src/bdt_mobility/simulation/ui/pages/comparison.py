"""Comparison: a scenario against a reference, on the indicators of the overview, then chart by
chart.

The indicators, declared by the modules (``comparison_rows``), are the values of each scenario with
its policy and the change from the reference to the scenario (the overview shows the change of
one scenario from the one without the policy). The charts are those pinned from the pages of the
modules, each with the parameters of the view it was pinned from.
"""

import pandas as pd
import streamlit as st

from bdt_mobility.simulation.ui import controls
from bdt_mobility.simulation.ui.i18n import t
from bdt_mobility.simulation.ui.modules import CHARTS, MODULES
from bdt_mobility.simulation.ui.state import pins
from bdt_mobility.simulation.ui.utils.style import in_dimension
from bdt_mobility.simulation.ui.widgets import title_with_actions


def side_by_side(ctx, results, chart_id, params, key):
    """The chart ``chart_id`` of :data:`CHARTS` with ``params``, one column per scenario."""
    for column, result, side in zip(st.columns(len(results)), results, ("a", "b")):
        with column:
            CHARTS[chart_id].draw(ctx, result, params, key=f"{key}_{side}")


def pinned_charts(ctx, results):
    """The pinned charts, each with its unpin button; a button unpins them all."""
    with st.container(horizontal=True, vertical_alignment="center"):
        st.caption(t("comparison_pinned").format(n=len(pins.pins())))
        st.button(t("comparison_unpin_all"), key="unpin_all", type="secondary",
                  icon=":material/keep_off:",
                  on_click=pins.clear)
    for pin in list(pins.pins()):
        chart, params = CHARTS[pin["chart"]], pin["params"]
        with title_with_actions(chart.title(ctx, params), f"pinned_{pin['id']}"):
            st.button(t("btn_unpin"), key=f"unpin_{pin['id']}", type="secondary",
                      icon=":material/keep_off:",
                      on_click=pins.unpin, args=(pin["id"],))
        with in_dimension(pin["page"]):  # in the colors of the page it was pinned from
            side_by_side(ctx, results, pin["chart"], params, key=f"pinned_{pin['id']}")


#: Colour of a change for the better (1) and for the worse (-1).
_TONES = {1: "color: #21c354", -1: "color: #ff4b4b", 0: ""}


def indicators(ctx, a, b):
    """The rows of the modules (``comparison_rows``) in a table; ``a`` and ``b``:
    ``(name, result)`` of the reference and of the scenario. The changes are green for the better,
    red for the worse."""
    (name_a, a), (name_b, b) = a, b
    if name_a == name_b:
        name_a, name_b = f"{name_a} · {t('scenario_a')}", f"{name_b} · {t('scenario_b')}"
    rows = [row for module in MODULES for row in module.comparison_rows(ctx, a, b)]
    columns = [t("comparison_dimension"), t("header_indicators"), name_a, name_b,
               t("comparison_change")]
    table = pd.DataFrame([(r.dimension, r.indicator, r.reference, r.scenario, r.change)
                          for r in rows], columns=columns)
    tones = [_TONES[r.tone] for r in rows]
    st.dataframe(table.style.apply(lambda _: tones, subset=[columns[-1]]), hide_index=True)
    st.caption(t("comparison_indicators_caption"))


def render(ctx):
    st.header(t("nav_comparison"))
    c1, c2 = st.columns(2)
    with c1:
        a = controls.scenario_picker(t("scenario_a"), "reference")
    with c2:
        b = controls.scenario_picker(t("scenario_b"), "scenario")
    indicators(ctx, a, b)
    if pins.pins():
        pinned_charts(ctx, (a[1], b[1]))
    else:
        st.info(t("comparison_no_pins"), icon=":material/keep:")

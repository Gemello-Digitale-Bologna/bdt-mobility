"""Comparison: two scenarios side by side, chart by chart.

The charts are those pinned from the focus pages, each with the parameters of the view it was
pinned from; with none pinned, the transport charts on the visualization settings.
"""

import streamlit as st

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui import pins, scenarios
from bdt_mobility.simulation.ui.charts import CHARTS
from bdt_mobility.simulation.ui.components import transport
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
        st.button(t("comparison_unpin_all"), key="unpin_all", icon=":material/keep_off:",
                  on_click=pins.clear)
    for pin in list(pins.pins()):
        chart, params = CHARTS[pin["chart"]], pin["params"]
        with title_with_actions(chart.title(ctx, params), f"pinned_{pin['id']}"):
            st.button(t("btn_unpin"), key=f"unpin_{pin['id']}", icon=":material/keep_off:",
                      on_click=pins.unpin, args=(pin["id"],))
        side_by_side(ctx, results, pin["chart"], params, key=f"pinned_{pin['id']}")


def render(ctx):
    if pins.pins():
        st.header(t("nav_comparison"))
    else:  # the default charts follow the visualization settings
        zone, time = transport.header_with_settings(ctx, t("nav_comparison"))
    c1, c2 = st.columns(2)
    with c1:
        result1 = scenarios.scenario_picker(t("scenario_a"))
    with c2:
        result2 = scenarios.scenario_picker(t("scenario_b"))
    with st.container(key="custom_kpis_expander"):
        with st.expander(t("header_indicators")):
            for column, result in zip(st.columns(2), (result1, result2)):
                with column:
                    transport.kpi_list(ctx.schema, result)
    if pins.pins():
        pinned_charts(ctx, (result1, result2))
        return
    st.info(t("comparison_no_pins"), icon=":material/keep:")
    for name in transport.CHARTS:
        st.subheader(CHARTS[name].title(ctx, {"zone": zone, "time": time}))
        side_by_side(ctx, (result1, result2), name, {"zone": zone, "time": time}, key=name)

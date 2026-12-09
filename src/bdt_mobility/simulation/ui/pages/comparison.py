"""Comparison: two scenarios side by side, chart by chart."""

import streamlit as st

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui import scenarios
from bdt_mobility.simulation.ui.charts import CHARTS
from bdt_mobility.simulation.ui.components import transport


def side_by_side(ctx, results, chart_id, params, key):
    """The chart ``chart_id`` of :data:`CHARTS` with ``params``, one column per scenario."""
    st.subheader(CHARTS[chart_id].title(ctx, params))
    for column, result, side in zip(st.columns(len(results)), results, ("a", "b")):
        with column:
            CHARTS[chart_id].draw(ctx, result, params, key=f"{key}_{side}")


def render(ctx):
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
    for name in transport.CHARTS:
        side_by_side(ctx, (result1, result2), name, {"zone": zone, "time": time}, key=name)

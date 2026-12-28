"""Comparison: two scenarios side by side."""

import streamlit as st

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui import scenarios
from bdt_mobility.simulation.ui.components import transport


def _groups_note(ctx, result):
    """Whether the scenario was evaluated with the fragility groups (when the model has them)."""
    if ctx.schema.fragility_groups:
        st.caption(t("scenario_groups_on" if result.group_kpis is not None
                     else "scenario_groups_off"))


def render(ctx, zone, time):
    c1, c2 = st.columns(2)
    with c1:
        result1 = scenarios.scenario_picker(t("scenario_a"))
        _groups_note(ctx, result1)
    with c2:
        result2 = scenarios.scenario_picker(t("scenario_b"))
        _groups_note(ctx, result2)
    with st.container(key="custom_kpis_expander"):
        with st.expander(t("header_indicators")):
            for column, result in zip(st.columns(2), (result1, result2)):
                with column:
                    transport.kpi_list(ctx.schema, result)
    for name in transport.CHARTS:
        transport.chart(ctx, name, [result1, result2], zone, time)

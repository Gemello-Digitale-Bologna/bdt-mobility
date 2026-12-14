"""Simulation: the current scenario, its parameters, KPIs and charts."""

import streamlit as st

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui import scenarios
from bdt_mobility.simulation.ui.components import ethics, groups, transport


def render(ctx, params, all_params, zone, time):
    header = scenarios.scenario_header()

    c_kpis, c_plot, c_form = st.columns([1, 2, 1], gap="medium")
    with c_form:
        scenarios.params_panel(params)
    with c_plot:
        result = scenarios.current_result(all_params, header)
        for name in transport.CHARTS:
            transport.chart(ctx, name, [result], zone, time, download=True)
        if ctx.schema.ethics_enabled and result.ethics is not None:
            ethics.section(ctx, result, download=True)
        if ctx.schema.fragility_groups and result.group_kpis is not None:
            groups.section(ctx, result)
    with c_kpis:
        st.subheader(t("header_indicators"))
        transport.kpi_list(ctx.schema, result)

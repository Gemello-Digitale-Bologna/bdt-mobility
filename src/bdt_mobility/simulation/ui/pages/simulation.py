"""Simulation: the current scenario, its parameters, KPIs and charts."""

from functools import partial

import streamlit as st

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui import scenarios
from bdt_mobility.simulation.ui.components import ethics, transport
from bdt_mobility.simulation.ui.widgets import download_dialog
from bdt_mobility.simulation.view import plot_emissions, plot_flow, plot_traffic


def render(ctx, params, all_params, zone, time):
    header = scenarios.scenario_header()

    # Create a row layout
    c_kpis, c_plot, c_form = st.columns([1, 2, 0.75])

    # Parameters
    with c_form:
        scenarios.params_panel(params)

    with c_plot:
        result = scenarios.current_result(all_params, header)

        c1, c2 = st.columns([3,1])
        with c1:
            st.subheader(t("header_inflow"))
        with c2:
            download_button = st.button(t("btn_download"), type="primary", key="download_inflow")
            if download_button:
                download_dialog(t("header_inflow"), "inflow.csv",
                                partial(transport.prepare_dataframe, ctx, result, "inflow"))

        fig = plot_flow(result, zone, time)
        st.plotly_chart(fig, width='content')

        c1, c2 = st.columns([3,1])
        with c1:
            st.subheader(t("header_traffic"))
        with c2:
            download_button = st.button(t("btn_download"), type="primary", key="download_traffic")
            if download_button:
                download_dialog(t("header_traffic"), "traffic.csv",
                                partial(transport.prepare_dataframe, ctx, result, "traffic"))
        fig = plot_traffic(result, zone, time)
        st.plotly_chart(fig, width='content')

        c1, c2 = st.columns([3,1])
        with c1:
            st.subheader(t("header_emissions"))
        with c2:
            download_button = st.button(t("btn_download"), type="primary", key="download_emissions")
            if download_button:
                download_dialog(t("header_emissions"), "emissions.csv",
                                partial(transport.prepare_dataframe, ctx, result, "emissions"))
        fig = plot_emissions(result, zone, time)
        st.plotly_chart(fig, width='content')

        if ctx.schema.ethics_enabled and result.ethics is not None:
            ethics.section(ctx.schema, result)

    with c_kpis:
        st.subheader(t("header_indicators"))
        transport.kpi_list(ctx.schema, result)

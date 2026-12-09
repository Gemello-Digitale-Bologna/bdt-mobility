"""Comparison: two scenarios side by side."""

import streamlit as st

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui import scenarios
from bdt_mobility.simulation.ui.components import transport
from bdt_mobility.simulation.view import plot_emissions, plot_flow, plot_traffic


def render(ctx, zone, time):
    c1, c2 = st.columns(2)
    with c1:
        result1 = scenarios.scenario_picker(t("scenario_a"))
    with c2:
        result2 = scenarios.scenario_picker(t("scenario_b"))
    with st.container(key="custom_kpis_expander"):
        with st.expander(t("header_indicators")):
            c1, c2 = st.columns(2)
            with c1:
                transport.kpi_list(ctx.schema, result1)
            with c2:
                transport.kpi_list(ctx.schema, result2)
    st.subheader(t("header_inflow"))
    c1, c2 = st.columns(2)
    with c1:
        fig = plot_flow(result1, zone, time)
        st.plotly_chart(fig, width='content', key="flow_left")
    with (c2):
        fig = plot_flow(result2, zone, time)
        st.plotly_chart(fig, width='content', key="flow_right")
    st.subheader(t("header_traffic"))
    c1, c2 = st.columns(2)
    with c1:
        fig = plot_traffic(result1, zone, time)
        st.plotly_chart(fig, width='content', key="traffic_left")
    with (c2):
        fig = plot_traffic(result2, zone, time)
        st.plotly_chart(fig, width='content', key="traffic_right")
    st.subheader(t("header_emissions"))
    c1, c2 = st.columns(2)
    with c1:
        fig = plot_emissions(result1, zone, time)
        st.plotly_chart(fig, width='content', key="emissions_left")
    with (c2):
        fig = plot_emissions(result2, zone, time)
        st.plotly_chart(fig, width='content', key="emissions_right")

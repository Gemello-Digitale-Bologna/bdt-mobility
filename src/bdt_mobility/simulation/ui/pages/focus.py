"""Focus pages: one dimension of the active scenario in depth."""

import streamlit as st

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui import scenarios
from bdt_mobility.simulation.ui.components import ethics, transport


def _charts(ctx, title, dimension, charts):
    zone, time = transport.header_with_settings(ctx, t(title))
    result = scenarios.active_result()
    c_kpis, c_plot = st.columns([1, 3], gap="medium")
    with c_kpis:
        st.subheader(t("header_indicators"))
        transport.kpi_list(ctx.schema, result, dimension)
    with c_plot:
        for name in charts:
            transport.chart(ctx, name, [result], zone, time, download=True)


def transport_page(ctx):
    _charts(ctx, "nav_transport", "transport", ("flow", "traffic"))


def emissions_page(ctx):
    _charts(ctx, "nav_emissions", "emissions", ("emissions",))


def ethics_page(ctx):
    st.header(t("nav_ethics"))
    ethics.section(ctx, scenarios.active_result(), download=True)

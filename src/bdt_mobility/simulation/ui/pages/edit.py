"""Edit scenarios: the parameters of the active scenario, save and load."""

import streamlit as st

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui import scenarios
from bdt_mobility.simulation.ui.components import transport


def render(ctx, params, all_params):
    st.header(t("nav_edit"))
    with st.container(horizontal=True):
        if st.button(t("btn_save"), type="primary"):
            scenarios.save_dialog()
        if st.button(t("btn_load"), type="primary"):
            scenarios.load_dialog(all_params)
    c_params, c_kpis = st.columns([2, 1], gap="medium")
    with c_params:
        scenarios.params_panel(params)
    with c_kpis:
        st.subheader(t("header_indicators"))
        transport.kpi_list(ctx.schema, scenarios.active_result())

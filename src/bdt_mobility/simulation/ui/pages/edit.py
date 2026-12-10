"""Edit scenarios: tune the parameters, simulate them, save and load scenarios."""

import streamlit as st

from bdt_mobility.simulation.ui import controls
from bdt_mobility.simulation.ui.i18n import t
from bdt_mobility.simulation.ui.state import scenarios
from bdt_mobility.simulation.ui.widgets import kpi_list

#: The id of the page (its ``url_path``).
EDIT = "edit"


def render(ctx, params, all_params):
    st.header(t("nav_edit"))
    pending = scenarios.pending(all_params)
    with st.container(horizontal=True):
        if st.button(t("btn_simulate"), type="primary", icon=":material/play_arrow:",
                     disabled=not pending, key="simulate"):
            with st.spinner(t("spinner_evaluating")):
                scenarios.simulate(all_params)
            st.rerun()  # the sidebar, drawn before, shows the new active scenario
        if st.button(t("btn_save"), type="primary", icon=":material/save:", key="save"):
            controls.save_dialog()
        if st.button(t("btn_load"), type="primary", icon=":material/folder_open:", key="load"):
            controls.load_dialog(all_params)
    c_params, c_kpis = st.columns([2, 1], gap="medium")
    with c_params:
        controls.params_panel(params)
    with c_kpis:
        st.subheader(t("header_indicators"))
        kpi_list(ctx.schema, scenarios.active_result())

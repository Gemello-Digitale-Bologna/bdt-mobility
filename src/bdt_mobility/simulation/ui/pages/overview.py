"""Overview: the main indicators of the active scenario."""

import streamlit as st

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui import scenarios
from bdt_mobility.simulation.ui.components import transport


def render(ctx):
    st.header(t("nav_overview"))
    transport.kpi_list(ctx.schema, scenarios.active_result())

"""Fragility groups: how each group's trips react, their welfare loss and their KPIs."""

import streamlit as st

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.view import group_kpi_table, plot_group_behavior, plot_group_welfare


def section(ctx, result):
    st.subheader(t("group_header"))
    view = st.selectbox(t("group_select_view"), ["case", "group"],
                        format_func=lambda k: t(f"group_view_{k}"))
    group_kpis = result.group_kpis[view]
    if view == "case":
        st.caption(t("group_case_note"))
    st.markdown(f'**{t("group_behavior_header")}**')
    st.plotly_chart(plot_group_behavior(group_kpis), width='stretch')
    st.markdown(f'**{t("group_welfare_header")}**')
    st.caption(t("group_welfare_note").format(ratio=result.income_ratio))
    st.plotly_chart(plot_group_welfare(group_kpis, result.income_ratio), width='stretch')
    with st.expander(t("group_table")):
        kpi_labels = {k: label for g in ctx.schema.kpi_groups for k, label in g["kpis"].items()}
        st.dataframe(group_kpi_table(group_kpis, kpi_labels))

"""Focus pages: one dimension of the active scenario in depth.

The same frame on every page: the header (with the visualization settings where they apply), the
filters, then sections of charts (:func:`~bdt_mobility.simulation.ui.charts.chart_section`),
each from the parameters of the view. To add a chart, see :mod:`~bdt_mobility.simulation.ui.charts`.
"""

import streamlit as st

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui import scenarios
from bdt_mobility.simulation.ui.charts import chart_section
from bdt_mobility.simulation.ui.components import ethics, transport
from bdt_mobility.simulation.ui.widgets import view_key


def _transport_dimension(ctx, title, dimension, charts):
    """KPIs of the dimension beside its charts, on the zones and time of the settings."""
    zone, time = transport.header_with_settings(ctx, t(title), dimension)
    result = scenarios.active_result()
    params = {"zone": zone, "time": time}
    c_kpis, c_plot = st.columns([1, 3], gap="medium")
    with c_kpis:
        st.subheader(t("header_indicators"))
        transport.kpi_list(ctx.schema, result, dimension)
    with c_plot:
        for name in charts:
            chart_section(ctx, result, name, params,
                          download=lambda name=name: transport.open_download(name, ctx, result))


def transport_page(ctx):
    _transport_dimension(ctx, "nav_transport", "transport", ("flow", "traffic"))


def emissions_page(ctx):
    _transport_dimension(ctx, "nav_emissions", "emissions", ("emissions",))


def ethics_page(ctx):
    """Fragility of the population, by case and group: where it changes (statistical areas), for
    which groups (the city, or the area clicked on the map), then the delta MPI by zone."""
    st.header(t("nav_ethics"))
    st.caption(t("ethics_reference").format(areas=len(ctx.areas), year=ctx.schema.ethical_year))
    result = scenarios.active_result()
    case, group = ethics.filters(ctx.schema)

    levels = {"case": case, "group": group,
              "only_raised": st.session_state[view_key("ethics", "raised_only", True)]}
    area = chart_section(
        ctx, result, "fragility_levels", levels, help=t("ethics_where_help"),
        download=lambda: ethics.open_levels_download(ctx, result, levels),
        body=lambda: ethics.where(ctx, result, levels))
    st.space("medium")

    def groups_body():
        st.markdown(t("ethics_groups_city") if area is None else t("ethics_groups_area"))
        ethics.draw_groups(ctx, result, {"case": case, "area": area}, key="fragility_groups")
        st.caption(t("ethics_groups_caption"))

    chart_section(ctx, result, "fragility_groups", {"case": case, "area": area},
                  help=t("ethics_groups_help"), body=groups_body)
    st.space("medium")
    delta = {"case": case, "group": group}
    chart_section(ctx, result, "fragility_delta", delta,
                  download=lambda: ethics.open_delta_download(ctx, result, delta),
                  body=lambda: ethics.delta(ctx, result, delta))

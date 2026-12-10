"""Focus pages: one dimension of the active scenario in depth.

The same frame on every page: the header (with the visualization settings where they apply), what
the page shows, the filters, then the sections of the charts of its component (``CHARTS``, drawn
by :func:`~bdt_mobility.simulation.ui.charts.chart_section`), each from the parameters of the
view. To add a chart, see :mod:`~bdt_mobility.simulation.ui.charts`.
"""

import streamlit as st

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui.charts import chart_section
from bdt_mobility.simulation.ui.components import emissions, ethics, transport
from bdt_mobility.simulation.ui.emissions_indicators import emission_effects
from bdt_mobility.simulation.ui.state import scenarios
from bdt_mobility.simulation.ui.state.views import view_key
from bdt_mobility.simulation.ui.utils.format import fmt


def _change(diff, base):
    return f"{fmt(100 * diff / base if base else 0.0, 1, sign=True)}%"


def _transport_now(result):
    """The changes of the active scenario, in words."""
    k = result.kpis
    return t("focus_transport_now").format(
        inflow=fmt(k["Inflow difference [veh/day]"], sign=True),
        pct=_change(k["Inflow difference [veh/day]"], k["Base inflow [veh/day]"]),
        mode=fmt(k["Mode-shifted inflow [veh/day]"]), lost=fmt(k["Lost inflow [veh/day]"]),
        time=fmt(k["Time-shifted inflow [veh/day]"]),
        traffic=fmt(k["Traffic difference [max veh]"], sign=True))


def _emissions_now(result):
    k = result.kpis
    e = emission_effects(result.series["traffic"], result.series["emissions"])
    return t("focus_emissions_now").format(
        total=fmt(k["Emissions difference [NOx gr/day]"] / 1000, 1, sign=True),
        pct=_change(k["Emissions difference [NOx gr/day]"], k["Base emissions [NOx gr/day]"]),
        traffic=fmt(e["traffic"] / 1000, 1, sign=True), fleet=fmt(e["fleet"] / 1000, 1, sign=True))


def _transport_dimension(ctx, title, dimension, charts, now):
    """What the page shows and the changes of the active scenario (``now``), then the KPIs of
    the dimension beside its charts, on the zones and time of the settings."""
    zone, time = transport.header_with_settings(ctx, t(title), dimension)
    result = scenarios.active_result()
    st.markdown(t(f"focus_{dimension}_intro"))
    st.markdown(now(result))
    params = {"zone": zone, "time": time}
    c_kpis, c_plot = st.columns([1, 3], gap="medium")
    with c_kpis:
        st.subheader(t("header_indicators"))
        transport.kpi_list(ctx.schema, result, dimension)
    with c_plot:
        for chart_id in charts:
            chart_section(ctx, result, chart_id, params)


def transport_page(ctx):
    _transport_dimension(ctx, "nav_transport", "transport", transport.CHARTS, _transport_now)


def emissions_page(ctx):
    _transport_dimension(ctx, "nav_emissions", "emissions", emissions.CHARTS, _emissions_now)


def ethics_page(ctx):
    """Fragility of the population, by case and group: where it changes (statistical areas), for
    which groups (the city, or the area clicked on the map), then the delta MPI by zone."""
    st.header(t("nav_ethics"))
    st.markdown(t("focus_ethics_intro"))
    st.caption(t("ethics_reference").format(areas=len(ctx.areas), year=ctx.schema.ethical_year))
    result = scenarios.active_result()
    case, group = ethics.filters(ctx.schema)
    st.markdown(t(f"ethics_case_description_{case}"))

    levels = {"case": case, "group": group,
              "only_raised": st.session_state[view_key("ethics", "raised_only", True)]}
    area = chart_section(ctx, result, "fragility_levels", levels,
                         body=lambda: ethics.where(ctx, result, levels))
    st.space("medium")

    def groups_body():
        st.markdown(t("ethics_groups_city") if area is None else t("ethics_groups_area"))
        ethics.draw_groups(ctx, result, {"case": case, "area": area}, key="fragility_groups")
        st.caption(t("ethics_groups_caption"))

    chart_section(ctx, result, "fragility_groups", {"case": case, "area": area},
                  body=groups_body)
    st.space("medium")
    delta = {"case": case, "group": group}
    chart_section(ctx, result, "fragility_delta", delta,
                  body=lambda: ethics.delta(ctx, result, delta))

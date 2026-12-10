"""The pages of the transport module, Transport and Emissions: what the page shows and the
changes of the active scenario in words, the KPIs of the dimension beside its charts, on the
zones and time of the visualization settings of the page."""

import streamlit as st

from bdt_mobility.simulation.ui.charts import chart_section
from bdt_mobility.simulation.ui.i18n import t
from bdt_mobility.simulation.ui.modules.transport import charts, series
from bdt_mobility.simulation.ui.modules.transport.indicators import zone_drops
from bdt_mobility.simulation.ui.state import scenarios
from bdt_mobility.simulation.ui.utils.format import fmt, percent_change
from bdt_mobility.simulation.ui.widgets import kpi_list

#: The ids of the pages (their ``url_path``).
TRANSPORT, EMISSIONS = "transport", "emissions"


def _transport_now(result):
    """The changes of the active scenario, in words."""
    k = result.kpis
    return t("focus_transport_now").format(
        inflow=fmt(k["Inflow difference [veh/day]"], sign=True),
        pct=percent_change(k["Base inflow [veh/day]"], k["Modified inflow [veh/day]"]),
        mode=fmt(k["Mode-shifted inflow [veh/day]"]), lost=fmt(k["Lost inflow [veh/day]"]),
        time=fmt(k["Time-shifted inflow [veh/day]"]),
        traffic=fmt(k["Traffic difference [max veh]"], sign=True))


def _emissions_now(result):
    k = result.kpis
    drops = zone_drops(result.series["emissions"])
    return t("focus_emissions_now").format(
        total=fmt(k["Emissions difference [NOx gr/day]"] / 1000, 1, sign=True),
        pct=percent_change(k["Base emissions [NOx gr/day]"], k["Emissions [NOx gr/day]"]),
        down=drops["down"], zones=drops["zones"])


def _transport_dimension(ctx, title, dimension, charts, now):
    """What the page shows and the changes of the active scenario (``now``), then the KPIs of
    the dimension beside its charts, on the zones and time of the settings."""
    zone, time = series.header_with_settings(ctx, t(title), dimension)
    result = scenarios.active_result()
    st.markdown(t(f"focus_{dimension}_intro"))
    st.markdown(now(result))
    params = {"zone": zone, "time": time}
    c_kpis, c_plot = st.columns([1, 3], gap="medium")
    with c_kpis:
        st.subheader(t("header_indicators"))
        kpi_list(ctx.schema, result, lambda group: series.kpi_dimension(group) == dimension)
    with c_plot:
        for chart in charts:
            chart_section(ctx, result, chart, params)


def transport_page(ctx):
    _transport_dimension(ctx, "nav_transport", "transport", (charts.FLOW, charts.TRAFFIC),
                         _transport_now)


def emissions_page(ctx):
    _transport_dimension(ctx, "nav_emissions", "emissions", (charts.EMISSIONS,), _emissions_now)


def pages(ctx):
    """The pages of the module, for the navigation (``url_path``: the id of the page)."""
    return [
        st.Page(lambda: transport_page(ctx), title=t("nav_transport"),
                icon=":material/directions_car:", url_path=TRANSPORT),
        st.Page(lambda: emissions_page(ctx), title=t("nav_emissions"),
                icon=":material/co2:", url_path=EMISSIONS),
    ]

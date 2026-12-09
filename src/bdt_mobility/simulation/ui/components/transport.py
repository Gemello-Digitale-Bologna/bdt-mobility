"""Transport: KPIs, visualization settings, inflow/traffic/emissions charts and their CSV."""

from datetime import timedelta
from functools import partial

import pandas as pd
import streamlit as st

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui.widgets import download_dialog
from bdt_mobility.simulation.utils import to_time
from bdt_mobility.simulation.view import plot_emissions, plot_flow, plot_traffic

# One entry per chart: title, plot, metric of the result (and of the CSV).
CHARTS = {
    "flow": dict(title="header_inflow", plot=plot_flow, metric="inflow"),
    "traffic": dict(title="header_traffic", plot=plot_traffic, metric="traffic"),
    "emissions": dict(title="header_emissions", plot=plot_emissions, metric="emissions"),
}

time_index = [f"{h:02d}:{m:02d}" for h in range(24) for m in range(0, 60, 5)]


def prepare_dataframe(ctx, result, metric, include_ref, include_mod, include_zones):
    series = result.series[metric]
    df = pd.DataFrame(index=pd.Index(time_index, name=t("plot_time")))
    if include_ref:
        df["TOTALE (rif)"] = series.base
        if include_zones:
            for z in ctx.in_zones:
                df[f"{ctx.zones_to_names[z]} (rif)"] = series.base_zone[z]
    if include_mod:
        df["TOTALE (mod)"] = series.modified
        if include_zones:
            for z in ctx.in_zones:
                df[f"{ctx.zones_to_names[z]} (mod)"] = series.modified_zone[z]
    return df


def kpi_dimension(group):
    """``"emissions"`` or ``"transport"``: the focus page of a KPI group."""
    return "emissions" if any("emissions" in name for name in group["kpis"]) else "transport"


def kpi_list(schema, result, dimension=None):
    """KPIs of the result by group; only the groups of ``dimension`` when given."""
    kpis = result.kpis
    for c in schema.kpi_groups:
        if dimension and kpi_dimension(c) != dimension:
            continue
        st.markdown(f'**{c["label"]}**')
        for p, l in c['kpis'].items():
            if p in kpis.keys():
                st.write(f'- {l}: {kpis[p]:_}'.replace('_', '$\\,$'))


def viz_settings(ctx):
    """Settings popover; returns the zone argument of the plots (0 whole area, -1 map, else
    zone ids) and the time window."""
    ZONE = 0
    TIME = (to_time(0), to_time(3600 * 24))
    names_in_to_zones = ctx.names_in_to_zones
    with st.container(horizontal_alignment="right"):
        with st.popover(t("viz_settings"), icon=":material/tune:"):
            viewtype = st.selectbox(t("viz_type"), [t("viz_full_area"), t("viz_zone_selection"), t("viz_map")])
            if viewtype == t("viz_zone_selection"):
                multi_zone = st.checkbox(t("viz_multi_zone"))
                if multi_zone:
                    zone = st.multiselect(t("viz_zones"), sorted(names_in_to_zones), placeholder=t("viz_zones_placeholder"))
                else:
                    zone = st.selectbox(t("viz_zone"), sorted(names_in_to_zones))
            if viewtype == t("viz_map"):
                time_interval = st.checkbox(t("viz_time_interval"))
                if time_interval:
                    time = st.slider(t("viz_time"), value=TIME,
                                     min_value=to_time(0), max_value=to_time(3600 * 24), step=timedelta(seconds=900),
                                     format="HH:mm")
                else:
                    time = st.slider(t("viz_time"), value=to_time(3600 * 6),
                                     min_value=to_time(0), max_value=to_time(3600 * 24), step=timedelta(seconds=900),
                                     format="HH:mm")
            match viewtype:
                case view if view == t("viz_full_area"):
                    ZONE = 0
                case view if view == t("viz_zone_selection"):
                    if not zone:
                        ZONE = ctx.in_zones
                    elif type(zone) is list:
                        ZONE = [names_in_to_zones[z] for z in zone]
                    else:
                        ZONE = [names_in_to_zones[zone]]
                case view if view == t("viz_map"):
                    ZONE = -1
                    TIME = time
                case _:
                    ZONE = 0
    return ZONE, TIME


def header_with_settings(ctx, title):
    """Page header with the visualization settings on its right; returns them (see
    :func:`viz_settings`)."""
    c_title, c_settings = st.columns([3, 1], vertical_alignment="center")
    with c_title:
        st.header(title)
    with c_settings:
        return viz_settings(ctx)


def describe_view(ctx, zone, time):
    """The visualization settings in words, for the titles: the whole area, the zones, or the
    map at a time (or over a time window)."""
    if zone == 0:
        return t("viz_full_area")
    if zone == -1:
        times = time if isinstance(time, tuple) else (time,)
        return f"{t('viz_map')} {'–'.join(x.strftime('%H:%M') for x in times)}"
    names = [ctx.zones_to_names[z] for z in zone]
    return ", ".join(names) if len(names) <= 3 else f"{len(names)} {t('viz_zones').lower()}"


def chart_title(name, ctx, params):
    """Title of the chart ``name`` of :data:`CHARTS` with the view of ``params``."""
    return f"{t(CHARTS[name]['title'])} — {describe_view(ctx, params['zone'], params['time'])}"


def draw(name, ctx, result, params, key):
    """The chart ``name`` of :data:`CHARTS` for one scenario; ``params``: ``zone`` and ``time``
    of :func:`viz_settings`."""
    fig = CHARTS[name]["plot"](result, params["zone"], params["time"])
    st.plotly_chart(fig, width="stretch", key=key)


def open_download(name, ctx, result):
    """The CSV dialog of the series of the chart ``name``."""
    spec = CHARTS[name]
    download_dialog(t(spec["title"]), f"{spec['metric']}.csv",
                    partial(prepare_dataframe, ctx, result, spec["metric"]),
                    options=[(t("dialog_download_include_ref"), True),
                             (t("dialog_download_include_mod"), True),
                             (t("dialog_download_include_zones"), False)])

"""Transport: KPIs, visualization settings, inflow/traffic/emissions charts and their CSV."""

from datetime import timedelta
from functools import partial

import pandas as pd
import streamlit as st

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui.widgets import download_dialog, view_key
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


#: The types of view of the settings, by code (their labels follow the language).
VIEW_TYPES = {"area": "viz_full_area", "zones": "viz_zone_selection", "map": "viz_map"}


def viz_settings(ctx, page):
    """Settings popover of ``page`` (kept while visiting the other pages); returns the zone
    argument of the plots (0 whole area, -1 map, else zone ids) and the time window."""
    day = (to_time(0), to_time(3600 * 24))
    names = sorted(ctx.names_in_to_zones)
    time_slider = dict(min_value=day[0], max_value=day[1], step=timedelta(seconds=900),
                       format="HH:mm")
    with st.container(horizontal_alignment="right"):
        with st.popover(t("viz_settings"), icon=":material/tune:"):
            labels = {v: t(label) for v, label in VIEW_TYPES.items()}
            view = st.selectbox(t("viz_type"), list(labels), format_func=labels.get,
                                key=view_key(page, "type", "area"))
            if view == "zones":
                if st.checkbox(t("viz_multi_zone"), key=view_key(page, "multi_zone", False)):
                    zones = st.multiselect(t("viz_zones"), names,
                                           placeholder=t("viz_zones_placeholder"),
                                           key=view_key(page, "zones", []))
                else:
                    zones = [st.selectbox(t("viz_zone"), names,
                                          key=view_key(page, "zone", names[0]))]
                ids = [ctx.names_in_to_zones[z] for z in zones] if zones else ctx.in_zones
                return [int(z) for z in ids], day  # none picked: every zone
            if view == "map":
                if st.checkbox(t("viz_time_interval"), key=view_key(page, "interval", False)):
                    time = st.slider(t("viz_time"), key=view_key(page, "window", day),
                                     **time_slider)
                else:
                    time = st.slider(t("viz_time"), key=view_key(page, "time", to_time(6 * 3600)),
                                     **time_slider)
                return -1, time
    return 0, day


def header_with_settings(ctx, title, page):
    """Page header with the visualization settings of ``page`` on its right; returns them (see
    :func:`viz_settings`)."""
    c_title, c_settings = st.columns([3, 1], vertical_alignment="center")
    with c_title:
        st.header(title)
    with c_settings:
        return viz_settings(ctx, page)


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

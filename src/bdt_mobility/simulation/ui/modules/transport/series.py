"""What the series of the transport model (inflow, traffic, emissions) share in the dashboard:
the visualization settings of the pages, the KPIs, the CSV, and :func:`series_chart`, which
makes the chart of a series from its figure (:mod:`.plots`)."""

from datetime import timedelta
from functools import partial

import pandas as pd
import streamlit as st

from bdt_mobility.simulation.ui.charts import Chart
from bdt_mobility.simulation.ui.i18n import t
from bdt_mobility.simulation.ui.modules.transport.plots import series_figure
from bdt_mobility.simulation.ui.state.views import view_key
from bdt_mobility.simulation.ui.utils.format import fmt
from bdt_mobility.simulation.ui.utils.timesteps import LABELS, to_time
from bdt_mobility.simulation.ui.widgets import download_dialog


def prepare_dataframe(ctx, result, metric, include_ref, include_mod, include_zones):
    series = result.series[metric]
    df = pd.DataFrame(index=pd.Index(LABELS, name=t("plot_time")))
    for include, values, by_zone, suffix in ((include_ref, series.base, series.base_zone,
                                              t("csv_reference")),
                                             (include_mod, series.modified, series.modified_zone,
                                              t("csv_modified"))):
        if include:
            df[f"{t('csv_total')} ({suffix})"] = values
            if include_zones:
                for z in ctx.in_zones:
                    df[f"{ctx.zones_to_names[z]} ({suffix})"] = by_zone[z]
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
        for name, label in c["kpis"].items():
            if name in kpis:
                value = kpis[name]
                st.markdown(f"- {label}: {fmt(value, 0 if float(value).is_integer() else 2)}")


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


def series_chart(chart_id, metric, title, **figure):
    """The chart ``chart_id`` of the series ``metric`` of the output, with the ``title`` key,
    drawn by :func:`series_figure` on the view of ``params`` (``zone`` and ``time`` of
    :func:`viz_settings`); ``figure``: the keys of its ``label``, ``unit``, ``map_label`` and
    ``map_unit``, and its other arguments. Its CSV has the series without and with the policy,
    by zone."""
    texts = ("label", "unit", "map_label", "map_unit")

    def chart_title(ctx, params):
        return f"{t(title)} — {describe_view(ctx, params['zone'], params['time'])}"

    def draw(ctx, result, params, key):
        args = {k: t(v) if k in texts else v for k, v in figure.items()}
        fig = series_figure(result.series[metric], params["zone"], params["time"], ctx.zones,
                            **args)
        st.plotly_chart(fig, width="stretch", key=key)

    def description(ctx, params):
        reading = "chart_map_reading" if params["zone"] == -1 else "chart_series_reading"
        return f"{t(f'chart_{metric}_description')} {t(reading)}"

    def download(ctx, result, params):
        download_dialog(t(title), f"{metric}.csv",
                        partial(prepare_dataframe, ctx, result, metric),
                        options=[(t("dialog_download_include_ref"), True),
                                 (t("dialog_download_include_mod"), True),
                                 (t("dialog_download_include_zones"), False)])

    return Chart(id=chart_id, title=chart_title, draw=draw, description=description,
                 download=download)

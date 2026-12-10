"""The series of the transport model (inflow, traffic, emissions), shared by the charts of the
module: their figures over the day and on the map of the zones, the visualization settings of
the pages, the KPIs, the CSV, and :func:`series_chart`, which makes the chart of a series."""

import itertools
import math
from datetime import timedelta
from functools import partial

import geopandas as gpd
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from plotly import graph_objects as go
from scipy import stats

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui.charts import Chart
from bdt_mobility.simulation.ui.state.views import view_key
from bdt_mobility.simulation.ui.utils.style import ink, map_style
from bdt_mobility.simulation.ui.utils.timesteps import LABELS, STEP_MINUTES, to_number, to_time
from bdt_mobility.simulation.ui.utils.timesteps import SECONDS as TS
from bdt_mobility.simulation.ui.widgets import download_dialog

# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------

def roundup(val):
    v = val * 1.4
    l = math.floor(math.log10(v)) if val > 0 else 0.0
    res = math.ceil(v / 10 ** l) * 10 ** l
    return res

def distribution(field, size=10000, num=100):
    field = np.asarray(field)
    if field.ndim == 1:
        field = field[np.newaxis, :]
    else:
        field = np.squeeze(field)
        if field.ndim == 1:
            field = field[np.newaxis, :]
    xx, yy = np.meshgrid(np.linspace(0, size, num + 1), range(field.shape[1]))
    zz = stats.poisson(mu=np.expand_dims(field, axis=2)).cdf(np.expand_dims(xx, axis=0))
    return zz.mean(axis=0)

field_color = ['rgba(255,255,255,0.0)',
               'rgba(195,95,100,0.8)',
               'rgba(165,15,21,1.0)',
               'rgba(195,95,100,0.8)',
               'rgba(255,255,255,0.0)']

def plot_field_graph(field,
                     horizontal_label,
                     vertical_label,
                     *,
                     vertical_unit=None,
                     vertical_size=None,
                     vertical_transformer=None,
                     reference_line=None):
    field = np.asarray(field).squeeze()
    if field.ndim == 0:
        field = np.full(TS.shape, field, dtype=float)
    if field.ndim == 1:
        field = field[np.newaxis, :]
    if field.ndim != 2 or field.shape[-1] != TS.size:
        raise ValueError(f"Expected field shape (samples, {TS.size}), got {field.shape}")

    if vertical_size is None:
        vertical_size = roundup(np.max(field))
    if vertical_unit is None:
        vertical_unit = ""
    if vertical_transformer is None:
        def vertical_transformer(x):
            return x

    dist = distribution(field, vertical_size, 100)

    fig = go.Figure()
    fig.add_heatmap(
        z=dist.T,
        x=pd.date_range(start='00:00:00', periods=12 * 24 +1, freq='5min'),
        y=np.linspace(0, vertical_transformer(vertical_size), 100 + 1),
        hoverinfo='skip',
        colorscale=field_color,
        autocolorscale=False,
        colorbar=dict(
            tickmode='array',
            tickvals=[0.0,0.25,0.5,0.75,1.0],
            ticktext=['0%','25%','50%','75%','100%'],
        ),
    )
    if reference_line is not None:
        fig.add_trace(go.Scatter(x=pd.date_range(start='00:00:00', periods=12 * 24, freq='5min'),
                                 y=vertical_transformer(reference_line),
                                 mode='lines',
                                 line=dict(color=ink(), width=1, dash='dash'),
                                 name=t("plot_reference"),
                                 hovertemplate='<br>%{y:.0f} '+vertical_unit))
    fig.add_trace(go.Scatter(x=pd.date_range(start='00:00:00', periods=12 * 24, freq='5min'),
                             y=vertical_transformer(field.mean(axis=0)),
                             mode='lines',
                             line=dict(color=ink(), width=2),
                             name=t("plot_modified"),
                             hovertemplate='<br>%{y:.0f} '+vertical_unit))
    fig.update_layout(
        height=500,
        margin=dict(l=20, r=20, t=40, b=20),
        hovermode="x unified",
        hoverlabel=dict(bordercolor='gray'),
        legend=dict(
            yanchor="top",
            y=0.99,
            xanchor="right",
            x=0.99,
            bordercolor='gray',
            borderwidth=1,
        ),
        xaxis=dict(
            title=dict(text=horizontal_label),
            tickformat='%H:%M:%S',
            ticks='outside',
            tickson='labels',
            tickangle=45,
            linewidth=1,
            mirror=True,
            showgrid=True,
        ),
        yaxis=dict(
            title=dict(
                text=(f"{vertical_label} [{vertical_unit}]" if vertical_unit
                      else vertical_label),
            ),
            ticks='outside',
            tickson='labels',
            linewidth=1,
            mirror=True,
            showgrid=True,
        ),
    )
    return fig

def plot_multifield_graph(values, zones,
                          horizontal_label,
                          vertical_label,
                          *,
                          vertical_unit=None,
                          vertical_size=None,
                          vertical_transformer=None,
                          reference_values=None):
    """Plot the sum over *zones* (rows of the per-zone series *values*, shape (Z, T))."""
    rows = list(zones)
    field = np.asarray(values)[rows].sum(axis=0)
    reference_line = None
    if reference_values is not None:
        reference_line = np.asarray(reference_values)[rows].sum(axis=0)
    return plot_field_graph(field, horizontal_label, vertical_label,
                            vertical_unit=vertical_unit,
                            vertical_size=vertical_size,
                            vertical_transformer=vertical_transformer,
                            reference_line=reference_line)

def plot_map_graph(values, zones, label, *, unit=None, time=None, range=None, function=sum):
    """Choropleth of the per-zone series *values* (shape (Z, T), rows as in ``zones``, the zone
    shapes of the context)."""
    zone_ids = zones["index"].to_numpy()
    values = dict(zip(zone_ids, np.asarray(values)))
    if time is None:
        df_zones = pd.DataFrame.from_dict(
            {k: v if np.asarray(v).ndim == 0 else function(v) for k, v in values.items()},
            orient='index')
    else:
        if type(time) is tuple:
            (start,end) = time
        else:
            (start,end) = (time, time+pd.Timedelta(seconds=15*60))
        df_zones = pd.DataFrame.from_dict(
            {k: function(itertools.compress(v,
                                            (to_number(start) <= TS) &
                                            (TS < to_number(end)))) for k, v in values.items()},
            orient='index')

    df_zones.index.name = 'index'
    df_zones.rename(columns={0: 'value'}, inplace=True)
    df_zones = df_zones.merge(zones, on='index', how='left')
    df_zones.set_index("index", inplace=True)
    gdf_zones = gpd.GeoDataFrame(df_zones, geometry='geometry')
    gdf_zones.set_crs(epsg=4326, inplace=True, allow_override=True)
    # TODO: Manage range
    fig = px.choropleth_map(
        gdf_zones,
        geojson=gdf_zones.geometry,
        locations=gdf_zones.index,
        color="value",
        hover_name="name",
        hover_data={"value": ":d"},
        labels={'id_zone': t("plot_zone_code"),
                'value': f'{label} ({unit})' if unit is not None else label},
        center={"lat": 44.492, "lon": 11.341},
        map_style=map_style(),
        zoom=11.5,
        opacity=0.5,
        color_continuous_scale='Reds',
    )
    fig.update_layout(
        height=500,
        margin=dict(l=20, r=20, t=40, b=20),
        hoverlabel=dict(bordercolor='gray'),
        coloraxis_colorbar_title_text=None,
    )
    return fig


#: Steps of a series in an hour: its values per step become values per hour.
_PER_HOUR = 60 // STEP_MINUTES


def series_figure(series, zone, time, zones, *, label, unit, map_label, map_unit,
                  per_hour=False, map_function=sum):
    """The figure of a series of the output (a ``MetricSeries``) on a view of the settings:
    ``zone`` ``0`` the total over the area, ``-1`` the map of ``zones`` (``time`` an instant or a
    ``(start, end)`` interval), otherwise a list of zone rows whose series are summed;
    ``per_hour`` turns the values of a 5-minute step into values per hour."""
    transformer = (lambda x: x * _PER_HOUR) if per_hour else None
    if isinstance(zone, int) and zone == 0:
        return plot_field_graph(series.modified, horizontal_label=t("plot_time"),
                                vertical_label=label, vertical_unit=unit,
                                vertical_transformer=transformer, reference_line=series.base)
    if isinstance(zone, int) and zone == -1:
        return plot_map_graph(series.modified_zone, zones, time=time, label=map_label,
                              unit=map_unit, function=map_function)
    return plot_multifield_graph(series.modified_zone, zone, horizontal_label=t("plot_time"),
                                 vertical_label=label, vertical_unit=unit,
                                 vertical_transformer=transformer,
                                 reference_values=series.base_zone)


# ---------------------------------------------------------------------------
# KPIs, settings, CSV, charts
# ---------------------------------------------------------------------------


def prepare_dataframe(ctx, result, metric, include_ref, include_mod, include_zones):
    series = result.series[metric]
    df = pd.DataFrame(index=pd.Index(LABELS, name=t("plot_time")))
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

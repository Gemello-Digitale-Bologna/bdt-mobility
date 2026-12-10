import itertools
import json
import math
import numpy as np
import pandas as pd
from scipy import stats

import plotly.express as px
from plotly import graph_objects as go
import geopandas as gpd
import streamlit as st

from bdt_mobility.simulation.utils import to_number
from bdt_mobility.simulation.session_lang import t

TS = np.array([(t - pd.Timestamp('00:00:00')).total_seconds()
               for t in pd.date_range(start='00:00:00', periods=12 * 24, freq='5min')])

AREAS = None

def set_map(areas):
    global AREAS
    AREAS = areas


def _dark():
    """Whether the app is on the dark theme (kept by ``ui.page.watch_theme``)."""
    return st.session_state.get("__theme_type__") == "dark"


def _map_style():
    return "carto-darkmatter" if _dark() else "carto-positron"


def _ink():
    """Line color of the time series: black on the light theme, white on the dark one."""
    return 'white' if _dark() else 'black'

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
        vertical_transformer = lambda x: x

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
                                 line=dict(color=_ink(), width=1, dash='dash'),
                                 name=t("plot_reference"),
                                 hovertemplate='<br>%{y:.0f} '+vertical_unit))
    fig.add_trace(go.Scatter(x=pd.date_range(start='00:00:00', periods=12 * 24, freq='5min'),
                             y=vertical_transformer(field.mean(axis=0)),
                             mode='lines',
                             line=dict(color=_ink(), width=2),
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
                text=vertical_label + " [" + vertical_unit + "]" if vertical_unit else vertical_label,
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

def plot_map_graph(values, label, *, unit=None, time=None, range=None, function=sum):
    """Choropleth of the per-zone series *values* (shape (Z, T), rows as in the map zones)."""
    zone_ids = AREAS["index"].to_numpy()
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
    df_zones = df_zones.merge(AREAS, on='index', how='left')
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
        labels={'id_zone': t("plot_zone_code"), 'value': f'{label} ({unit})' if unit is not None else label},
        center={"lat": 44.492, "lon": 11.341},
        map_style=_map_style(),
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


def plot_ethics_map(values_by_zone, *, label, column, year, year_label="anno"):
    """Choropleth of per-zone ethics values (zone index -> value) over the map zones."""
    gdf = AREAS.copy().set_index("index")
    unknown = sorted(int(z) for z in values_by_zone if int(z) not in gdf.index)
    if unknown:
        raise ValueError(f"Unexpected zone keys: {unknown[:10]}")
    gdf[column] = gdf.index.map(values_by_zone)
    gdf[year_label] = year
    fig = px.choropleth_map(
        gdf,
        geojson=gdf.geometry,
        locations=gdf.index,
        color=column,
        hover_name="name",
        hover_data={"id_zone": True, year_label: True, column: True},
        labels={column: label},
        center={"lat": 44.4949, "lon": 11.3426},
        map_style=_map_style(),
        zoom=11.3,
        opacity=0.55,
        color_continuous_scale="Reds",
    )
    fig.update_layout(
        height=600,
        margin=dict(l=20, r=20, t=40, b=20),
        hoverlabel=dict(bordercolor="gray"),
        coloraxis_colorbar_title_text=None,
    )
    return fig


# ---------------------------------------------------------------------------
# Fragility: levels of the statistical areas, delta MPI, groups
# ---------------------------------------------------------------------------

POLICY_COLOR = {"light": "#a50f15", "dark": "#ef3b2c"}
# Very low to very high: grey, then from yellow to red.
_LEVEL_STEPS = ("#ffd92f", "#fd9b2c", "#f4592a", "#e0101a")
LEVEL_COLORS = {"light": ("#d9d9d4", *_LEVEL_STEPS), "dark": ("#55554f", *_LEVEL_STEPS)}
# Statistical areas keeping their level, behind the ones changing it.
UNCHANGED_COLORS = {"light": "#efefea", "dark": "#3c3c37"}
_TOP_LEGEND = dict(title_text=None, orientation="h", yanchor="bottom", y=1.0, x=0)


def _theme():
    return "dark" if _dark() else "light"


def level_colors():
    """Color of each fragility level, very low to very high."""
    return LEVEL_COLORS[_theme()]


def unchanged_color():
    return UNCHANGED_COLORS[_theme()]


def plot_area_map(gdf, *, color, hover, labels, discrete=None, height=520, name="name",
                  zoom=10.6, scale="Reds"):
    """Areas colored by the ``color`` column: the categories of ``discrete`` (name -> color),
    else ``scale`` from 0 to the maximum. ``name`` is the title of the hover; the ``key`` column
    locates the areas and comes back as customdata, for the selection."""
    west, south, east, north = gdf.total_bounds
    colors = (dict(color_discrete_map=discrete, category_orders={color: list(discrete)})
              if discrete else
              dict(color_continuous_scale=scale, range_color=(0, gdf[color].max() or 1)))
    fig = px.choropleth_map(
        gdf, geojson=gdf.set_index("key").geometry, locations="key", color=color,
        hover_name=name, hover_data={"key": False} | hover, custom_data=["key"],
        labels=labels, center={"lat": (south + north) / 2, "lon": (west + east) / 2},
        map_style=_map_style(), zoom=zoom, opacity=0.75, **colors,
    )
    fig.update_layout(height=height, margin=dict(l=0, r=0, t=40 if discrete else 0, b=0),
                      legend=_TOP_LEGEND, coloraxis_colorbar_title_text=None,
                      hoverlabel=dict(bordercolor="gray"))
    return fig


#: Outline of the area picked on a map, against the light or the dark map.
HIGHLIGHT_COLOR = {"light": "#000000", "dark": "#ffffff"}


def highlight_area(fig, gdf, key):
    """Outline of the area ``key`` of ``gdf`` on a map of :func:`plot_area_map`; a click on it
    selects it again, with its ``key`` as customdata."""
    area = gdf.loc[[key]]
    fig.add_trace(go.Choroplethmap(
        geojson=json.loads(area.set_index("key").geometry.to_json()), locations=area["key"],
        z=[0], colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]], showscale=False,
        marker_line_width=4, marker_line_color=HIGHLIGHT_COLOR[_theme()],
        customdata=[[key]], hoverinfo="skip", showlegend=False,
    ))
    return fig


def plot_delta_histogram(values, *, label, count_label, height=600):
    """Distribution of delta MPI values, e.g. those of a map."""
    fig = px.histogram(x=list(values), labels={"x": label},
                       color_discrete_sequence=[POLICY_COLOR[_theme()]], opacity=0.8)
    fig.update_layout(height=height, margin=dict(l=20, r=20, t=40, b=20),
                      yaxis_title_text=count_label, bargap=0.05)
    return fig


def plot_group_bars(values, *, names):
    """Mean delta MPI per group, one horizontal bar each."""
    fig = go.Figure(go.Bar(
        x=values, y=names, orientation="h", texttemplate="%{x:.3f}", textposition="outside",
        cliponaxis=False, marker_color=POLICY_COLOR[_theme()],
        hovertemplate="%{y}: %{x:.3f}<extra></extra>",
    ))
    high = max(values, default=0)
    fig.update_layout(height=40 + 45 * len(names), margin=dict(l=20, r=50, t=10, b=10),
                      font=dict(size=15), bargap=0.3,
                      xaxis=dict(range=[min([0, *values]), high or 1], visible=False),
                      yaxis=dict(autorange="reversed", automargin=True))
    return fig

"""The figures of the series of the transport model (inflow, traffic, emissions), as in the
first dashboard (``plot.py``, ``view.py``): over the day, as the distribution of the simulations
with the reference line, summed over zones, or on the map of the zones; :func:`series_figure`
picks one for a view of the settings. Plotly only, nothing drawn."""

import itertools
import math

import geopandas as gpd
import numpy as np
import pandas as pd
import plotly.express as px
from plotly import graph_objects as go
from scipy import stats

from bdt_mobility.simulation.ui.i18n import t
from bdt_mobility.simulation.ui.utils.style import (
    color_scale,
    dimension_color,
    ink,
    map_style,
    tint,
)
from bdt_mobility.simulation.ui.utils.timesteps import SECONDS as TS
from bdt_mobility.simulation.ui.utils.timesteps import STEP_MINUTES, to_number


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

def field_color():
    """The band of the distribution in the color of its dimension, clear at the edges."""
    return [tint(alpha) for alpha in (0.0, 0.6, 1.0, 0.6, 0.0)]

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
        colorscale=field_color(),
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
                             line=dict(color=dimension_color(), width=2),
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
        color_continuous_scale=color_scale(),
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

"""Fragility: filters of case and group, the levels of the statistical areas beside their table,
the delta MPI of the population groups, the delta MPI by zone (map and histogram).

Each chart has a figure, a title and a drawing from the parameters of the view (``*_title``,
``draw_*``, declared in :data:`CHARTS`); the page draws the levels in their interactive version
(:func:`where`).

The levels and the values come from the model (``MobilityOutput.ethics_data``); what to show is
chosen in :mod:`.indicators`.
"""

import json
from functools import partial

import pandas as pd
import plotly.express as px
import streamlit as st
from plotly import graph_objects as go

from bdt_mobility.simulation.backend.output import ethics_group
from bdt_mobility.simulation.ui.charts import Chart, text
from bdt_mobility.simulation.ui.i18n import t
from bdt_mobility.simulation.ui.modules.ethics.indicators import (
    area_levels,
    case_indicators,
    group_deltas,
)
from bdt_mobility.simulation.ui.state.views import view, view_key
from bdt_mobility.simulation.ui.utils.format import fmt
from bdt_mobility.simulation.ui.utils.style import (
    TOP_LEGEND,
    color_scale,
    dimension_color,
    highlight_color,
    map_style,
    theme,
    tint,
)
from bdt_mobility.simulation.ui.widgets import download_dialog

# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------

# The lowest fragility level, grey: the higher ones take the color of the page.
VERY_LOW_COLORS = {"light": "#d9d9d4", "dark": "#55554f"}
# Statistical areas keeping their level, behind the ones changing it.
UNCHANGED_COLORS = {"light": "#efefea", "dark": "#3c3c37"}


def level_colors():
    """Color of each fragility level, very low to very high: grey, then the color of the page
    ever less transparent."""
    return (VERY_LOW_COLORS[theme()], *(tint(alpha) for alpha in (0.35, 0.6, 0.8, 1.0)))


def unchanged_color():
    return UNCHANGED_COLORS[theme()]


def plot_area_map(gdf, *, color, hover, labels, discrete=None, height=520, name="name",
                  zoom=10.6):
    """Areas colored by the ``color`` column: the categories of ``discrete`` (name -> color),
    else the scale of the page from 0 to the maximum. ``name`` is the title of the hover; the
    ``key`` column locates the areas and comes back as customdata, for the selection."""
    west, south, east, north = gdf.total_bounds
    colors = (dict(color_discrete_map=discrete, category_orders={color: list(discrete)})
              if discrete else
              dict(color_continuous_scale=color_scale(), range_color=(0, gdf[color].max() or 1)))
    fig = px.choropleth_map(
        gdf, geojson=gdf.set_index("key").geometry, locations="key", color=color,
        hover_name=name, hover_data={"key": False} | hover, custom_data=["key"],
        labels=labels, center={"lat": (south + north) / 2, "lon": (west + east) / 2},
        map_style=map_style(), zoom=zoom, opacity=0.75, **colors,
    )
    fig.update_layout(height=height, margin=dict(l=0, r=0, t=40 if discrete else 0, b=0),
                      legend=TOP_LEGEND, coloraxis_colorbar_title_text=None,
                      hoverlabel=dict(bordercolor="gray"))
    return fig


def highlight_area(fig, gdf, key):
    """Outline of the area ``key`` of ``gdf`` on a map of :func:`plot_area_map`; a click on it
    selects it again, with its ``key`` as customdata."""
    area = gdf.loc[[key]]
    fig.add_trace(go.Choroplethmap(
        geojson=json.loads(area.set_index("key").geometry.to_json()), locations=area["key"],
        z=[0], colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]], showscale=False,
        marker_line_width=4, marker_line_color=highlight_color(),
        customdata=[[key]], hoverinfo="skip", showlegend=False,
    ))
    return fig


def plot_delta_histogram(values, *, label, count_label, height=600):
    """Distribution of delta MPI values, e.g. those of a map."""
    fig = px.histogram(x=list(values), labels={"x": label},
                       color_discrete_sequence=[dimension_color()], opacity=0.8)
    fig.update_layout(height=height, margin=dict(l=20, r=20, t=40, b=20),
                      yaxis_title_text=count_label, bargap=0.05)
    return fig


def plot_group_bars(values, *, names):
    """Mean delta MPI per group, one horizontal bar each."""
    fig = go.Figure(go.Bar(
        x=values, y=names, orientation="h", texttemplate="%{x:.3f}", textposition="outside",
        cliponaxis=False, marker_color=dimension_color(),
        hovertemplate="%{y}: %{x:.3f}<extra></extra>",
    ))
    high = max(values, default=0)
    fig.update_layout(height=40 + 45 * len(names), margin=dict(l=20, r=50, t=10, b=10),
                      font=dict(size=15), bargap=0.3,
                      xaxis=dict(range=[min([0, *values]), high or 1], visible=False),
                      yaxis=dict(autorange="reversed", automargin=True))
    return fig


def plot_ethics_map(values_by_zone, zones, *, label, column, year, year_label):
    """Choropleth of per-zone ethics values (zone index -> value) over ``zones``, the zone shapes
    of the context."""
    gdf = zones.copy().set_index("index")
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
        map_style=map_style(),
        zoom=11.3,
        opacity=0.55,
        color_continuous_scale=color_scale(),
    )
    fig.update_layout(
        height=600,
        margin=dict(l=20, r=20, t=40, b=20),
        hoverlabel=dict(bordercolor="gray"),
        coloraxis_colorbar_title_text=None,
    )
    return fig


# ---------------------------------------------------------------------------
# Behavior
# ---------------------------------------------------------------------------


def case_labels(schema):
    return {case: t(f"ethical_case_{case}") for case in schema.ethical_cases}


def axis_labels(schema):
    """``{axis: {group: label}}``; ``total`` is the whole population."""
    return {axis: {g: t(f"ethical_{axis}_{g}") for g in groups}
            for axis, groups in schema.ethical_axes.items()}


def level_names(n):
    """Names of the ``n`` fragility levels, very low to very high."""
    return [t(f"ethical_fragility_level_{level}") for level in range(n)]


def group_name(schema, group):
    """``female/italiani`` -> "Femminile · Italiani"; the totals left out."""
    labels = axis_labels(schema)
    parts = [labels[a][g] for a, g in zip(labels, group.split("/")) if g != "total"]
    return " · ".join(parts) or t("ethics_group_all")


def delta_dataframe(ctx, result, case, axis_labels):
    """Delta MPI of the case per zone, one column per group of the axes the case carries."""
    columns = {
        " / ".join(axis_labels[a][g] for a, g in zip(axis_labels, group.split("/"))): m.values
        for group, m in result.ethics[case].items()
    }
    df = pd.DataFrame(columns).sort_index()
    id_zone = dict(zip(ctx.zones["index"], ctx.zones["id_zone"]))
    df.insert(0, t("plot_zone_code"), [id_zone[z] for z in df.index])
    df.index = pd.Index([ctx.zones_to_names[z] for z in df.index], name=t("viz_zone"))
    return df


def levels_dataframe(ctx, result, case):
    """The statistical areas of the case, one row per area and group: levels without and with
    the policy, delta MPI and residents."""
    data = result.ethics_data[case]
    names = level_names(len(data.thresholds) + 1)
    areas = ctx.areas.set_index("index")
    frames = []
    for group in data.areas:
        levels = area_levels(data, group)
        frames.append(pd.DataFrame({
            t("ethics_col_area_code"): areas.loc[levels.area, "code"].to_numpy(),
            t("ethics_col_area"): areas.loc[levels.area, "name"].to_numpy(),
            t("ethics_col_group"): group_name(ctx.schema, group),
            t("ethics_col_before"): [names[lv] for lv in levels.level.before],
            t("ethics_col_after"): [names[lv] for lv in levels.level.after],
            t("ethics_col_delta"): levels.delta_mpi,
            t("ethics_col_residents"): levels.residents.round().astype(int),
        }))
    return pd.concat(frames, ignore_index=True)


def area_frame(ctx, data, group):
    """The statistical areas with their levels before and after the policy, by name, the
    transition, delta MPI and residents of the ``group``; ``key`` is the area key."""
    levels = area_levels(data, group)
    names = level_names(len(data.thresholds) + 1)
    gdf = ctx.areas.set_index("index").loc[levels.area].reset_index(drop=True)
    gdf = gdf.assign(key=levels.area, before=levels.level.before, after=levels.level.after,
                     delta=levels.delta_mpi, residents=levels.residents)
    gdf["before_name"] = [names[lv] for lv in gdf["before"]]
    gdf["after_name"] = [names[lv] for lv in gdf["after"]]
    gdf["transition"] = [f"{b} → {a}" for b, a in zip(gdf["before_name"], gdf["after_name"])]
    gdf["raised"] = gdf["after"] > gdf["before"]
    return gdf.set_index("key", drop=False)

# ---------------------------------------------------------------------------
# Sections
# ---------------------------------------------------------------------------


def filters(schema):
    """Case and one group per population axis (disabled on the axes the case does not carry);
    returns ``(case, group key)``."""
    cases = case_labels(schema)
    labels = axis_labels(schema)
    columns = st.columns([2] + [1] * len(labels))
    with columns[0]:
        case = st.segmented_control(t("ethics_case"), list(cases), format_func=cases.get,
                                    required=True,
                                    key=view_key("ethics", "case", next(iter(cases))))
    groups = []
    for column, (axis, members) in zip(columns[1:], labels.items()):
        with column:
            if axis in schema.ethical_cases[case]:
                value = st.segmented_control(
                    t(f"ethics_axis_{axis}"), list(members), format_func=members.get,
                    required=True, key=view_key("ethics", axis, "total"))
            else:  # locked on the total; the choice is kept for the cases that carry the axis
                value = st.segmented_control(
                    t(f"ethics_axis_{axis}"), ["total"], format_func=members.get,
                    required=True, default="total", disabled=True, key=f"ethics_{axis}_locked",
                    help=t(f"ethics_not_carried_{axis}"))
        groups.append(value)
    return case, ethics_group(*groups)


def _case_group(ctx, params):
    """"Famiglie con minori · Femminile" of the ``case`` and ``group`` of ``params``."""
    return f"{case_labels(ctx.schema)[params['case']]} · {group_name(ctx.schema, params['group'])}"


def levels_title(ctx, params):
    return f"{t('ethics_where')} — {_case_group(ctx, params)}"


def levels_figure(ctx, gdf, high, only_raised):
    """Map of the statistical areas of :func:`area_frame` by level with the policy: the level
    reached by the raised ones and grey for the others, or every level."""
    unchanged = t("ethics_unchanged")
    gdf = gdf.assign(color=gdf["after_name"].where(gdf["raised"] | (not only_raised), unchanged))
    discrete = dict(zip(level_names(high + 2), level_colors())) | {unchanged: unchanged_color()}
    labels = {"transition": t("ethics_col_transition"), "delta": t("ethics_col_delta"),
              "residents": t("ethics_col_residents"),
              "color": t("ethics_level_reached" if only_raised else "ethics_level_after")}
    hover = {"transition": True, "delta": ":.3f", "residents": ":,.0f", "color": False}
    return plot_area_map(gdf, color="color", hover=hover, labels=labels, discrete=discrete)


def _counts(data, group):
    k = case_indicators(data, group)
    st.markdown(t("ethics_counts").format(raised=k.raised, residents=fmt(k.raised_residents),
                                          before=k.high.before, after=k.high.after))


def draw_levels(ctx, result, params, key):
    """Counts and level map of the statistical areas; ``params``: ``case``, ``group``,
    ``only_raised``."""
    data = result.ethics_data[params["case"]]
    gdf = area_frame(ctx, data, params["group"])
    _counts(data, params["group"])
    st.plotly_chart(levels_figure(ctx, gdf, len(data.thresholds) - 1, params["only_raised"]),
                    width="stretch", key=key, config={"scrollZoom": False})


#: The statistical area picked on the map or in the table (its key), kept for the page.
AREA = view("ethics", "area")
#: Whether the map and the table show only the areas raised a level (the toggle of :func:`where`).
RAISED_ONLY = view("ethics", "raised_only")
#: Versions of the map and of the table: a widget is drawn anew (a new key, without a selection
#: of its own) only when an area is picked in the other one, or the pick is cleared.
_VERSIONS = "__fragility_versions__"
#: Where the area was picked: ``"map"`` puts its row first in the table.
_FROM = "__fragility_from__"


def raised_only():
    """The value of :data:`RAISED_ONLY`, at first ``True``."""
    return st.session_state.setdefault(RAISED_ONLY, True)


def _version(widget):
    return st.session_state.setdefault(_VERSIONS, {"map": 0, "table": 0})[widget]


def _pick(key, source, other):
    """Pick the area ``key`` (none if ``None``) in ``source``; ``other`` is drawn anew."""
    st.session_state[AREA], st.session_state[_FROM] = key, source
    if other:
        st.session_state[_VERSIONS][other] += 1


def _pick_on_map(widget):
    points = st.session_state[widget].selection.points  # none: a double click cleared it
    _pick(points[0]["customdata"][0] if points else None, "map", "table")


def _pick_in_table(widget, keys):
    cells = st.session_state[widget].selection.cells
    _pick(keys[cells[0][0]] if cells else None, "table", "map")


def _clear():
    _pick(None, None, "map")
    st.session_state[_VERSIONS]["table"] += 1


def where(ctx, result, params):
    """Counts, the level map of the statistical areas beside their table; an area clicked on
    the map, or a cell of its row in the table, is marked on both: outlined on the map, its row
    highlighted (first, also when the filter leaves it out, if picked on the map). Returns the
    key of the area picked, if any."""
    data = result.ethics_data[params["case"]]
    gdf = area_frame(ctx, data, params["group"])
    _counts(data, params["group"])
    only_raised = st.toggle(t("ethics_raised_only"), key=RAISED_ONLY)
    selected = st.session_state.get(AREA)
    if selected not in gdf.index:
        selected = None
    fig = levels_figure(ctx, gdf, len(data.thresholds) - 1, only_raised)
    fig.update_traces(unselected={"marker": {"opacity": 1}})  # the outline marks the pick
    if selected is not None:
        highlight_area(fig, gdf, selected)
    map_key, table_key = f"fragility_map_{_version('map')}", f"fragility_table_{_version('table')}"
    c_map, c_table = st.columns([5, 4])
    with c_map:
        st.plotly_chart(fig, width="stretch", key=map_key, on_select=partial(_pick_on_map, map_key),
                        selection_mode="points", config={"scrollZoom": False})
    with c_table:
        if selected is not None:
            a = gdf.loc[selected]
            with st.container(horizontal=True, vertical_alignment="center"):
                st.markdown(t("ethics_selected").format(
                    area=a["name"], transition=a["transition"], delta=fmt(a["delta"], 3),
                    residents=fmt(a["residents"])))
                st.button(t("ethics_clear_area"), icon=":material/close:", type="secondary",
                          key="fragility_clear_area", on_click=_clear)
        rows = gdf[gdf["raised"]] if only_raised else gdf
        if rows.empty and selected is None:
            st.info(t("ethics_no_raised"))
            return selected
        rows = rows.assign(gained=rows["after"] - rows["before"]).sort_values(
            ["gained", "delta"], ascending=False)
        if selected is not None and (selected not in rows.index
                                     or st.session_state.get(_FROM) == "map"):
            rows = pd.concat([gdf.loc[[selected]], rows.drop(selected, errors="ignore")])
        table = pd.DataFrame({
            t("ethics_col_area"): rows["name"],
            t("ethics_col_before"): rows["before_name"],
            t("ethics_col_after"): rows["after_name"],
            t("ethics_col_delta"): rows["delta"],
            t("ethics_col_residents"): rows["residents"].round().astype(int),
        }, index=rows.index)
        selected_row = f"background-color: {tint(0.2)}"  # the area picked
        styled = table.style.format({t("ethics_col_delta"): "{:.3f}",
                                     t("ethics_col_residents"): fmt}).apply(
            lambda r: [selected_row if r.name == selected else ""] * len(r), axis=1)
        st.dataframe(styled, hide_index=True, height=min(470, 38 + 35 * len(table)),
                     key=table_key, selection_mode="single-cell",
                     on_select=partial(_pick_in_table, table_key, list(rows.index)))
    return selected


def open_levels_download(ctx, result, params):
    download_dialog(t("ethics_where"), f"fragility_levels_{params['case']}.csv",
                    lambda: levels_dataframe(ctx, result, params["case"]))


def groups_title(ctx, params):
    title = f"{t('ethics_groups')} — {case_labels(ctx.schema)[params['case']]}"
    if params["area"] is None:
        return title
    return f"{title} · {ctx.areas.set_index('index').loc[params['area'], 'name']}"


def draw_groups(ctx, result, params, key):
    """Delta MPI of every group of the case, with its residents: the city mean, or the
    statistical ``area`` (its key); ``params``: ``case``, ``area``."""
    rows = group_deltas(result.ethics_data[params["case"]], params["area"])
    st.plotly_chart(plot_group_bars(
        [row.delta for row in rows],
        names=[f"{group_name(ctx.schema, row.group)} ({fmt(row.residents)})" for row in rows]),
        width="stretch", key=key)


def delta_title(ctx, params):
    return t("ethical_delta_mpi_header").format(
        case=case_labels(ctx.schema)[params["case"]], slice=group_name(ctx.schema, params["group"]),
        year=ctx.schema.ethical_year)


def delta_figures(ctx, result, params, height=300):
    """Map and histogram of the delta MPI of the group by zone; ``params``: ``case``,
    ``group``."""
    label = t("ethical_delta_mpi_label").format(case=case_labels(ctx.schema)[params["case"]])
    values = result.ethics[params["case"]][params["group"]]
    return (plot_ethics_map(values.values, ctx.zones, label=label, column=values.column,
                            year=ctx.schema.ethical_year, year_label=t("plot_year")),
            plot_delta_histogram(values.values.values(), label=label,
                                 count_label=t("ethics_zones_count"), height=height))


def draw_delta(ctx, result, params, key):
    """The map above the histogram."""
    fig_map, fig_histogram = delta_figures(ctx, result, params)
    st.plotly_chart(fig_map, width="stretch", key=f"{key}_map")
    st.plotly_chart(fig_histogram, width="stretch", key=f"{key}_histogram")


def open_delta_download(ctx, result, params):
    label = t("ethical_delta_mpi_label").format(case=case_labels(ctx.schema)[params["case"]])
    download_dialog(label, f"delta_mpi_{params['case']}.csv",
                    lambda: delta_dataframe(ctx, result, params["case"], axis_labels(ctx.schema)))


LEVELS = Chart(
    id="fragility_levels", title=levels_title, draw=draw_levels, help="ethics_where_help",
    description=text("chart_fragility_levels_description"), download=open_levels_download)
def _groups_description(ctx, params):
    """What the bars show, for the city or for the area picked, and why the groups differ."""
    where = "ethics_groups_city" if params["area"] is None else "ethics_groups_area"
    return " ".join(t(key) for key in ("chart_fragility_groups_description", where,
                                       "ethics_groups_caption"))


GROUPS = Chart(
    id="fragility_groups", title=groups_title, draw=draw_groups, help="ethics_groups_help",
    description=_groups_description)
DELTA = Chart(
    id="fragility_delta", title=delta_title, draw=draw_delta,
    description=text("chart_fragility_delta_description"), download=open_delta_download)

CHARTS = (LEVELS, GROUPS, DELTA)

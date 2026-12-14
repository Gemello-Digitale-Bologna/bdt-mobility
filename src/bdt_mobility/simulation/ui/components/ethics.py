"""Ethics: case and group selectors, delta MPI map (per zone or per area) and its CSV."""

import numpy as np
import pandas as pd
import streamlit as st

from bdt_mobility.simulation.backend.output import ethics_group
from bdt_mobility.simulation.plot import plot_area_map, plot_ethics_map
from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui.data import get_adapter, guarded
from bdt_mobility.simulation.ui.widgets import download_dialog, title_with_download


def _columns(maps, axis_labels):
    """One column per group of the axes the case carries."""
    return {
        " / ".join(axis_labels[a][g] for a, g in zip(axis_labels, group.split("/"))): m.values
        for group, m in maps.items()
    }


def delta_dataframe(ctx, result, case, axis_labels):
    """Delta MPI of the case per zone, one column per group of the axes the case carries."""
    df = pd.DataFrame(_columns(result.ethics[case], axis_labels)).sort_index()
    id_zone = dict(zip(ctx.zones["index"], ctx.zones["id_zone"]))
    df.insert(0, t("plot_zone_code"), [id_zone[z] for z in df.index])
    df.index = pd.Index([ctx.zones_to_names[z] for z in df.index], name=t("viz_zone"))
    return df


def area_dataframe(areas, result, case, axis_labels):
    """Delta MPI of the case per statistical area, one column per group (as per zone)."""
    df = pd.DataFrame(_columns(result.ethics_areas[case], axis_labels)).sort_index()
    names = dict(zip(areas["code"], areas["name"]))
    df.insert(0, t("ethical_area_code"), df.index)
    df.index = pd.Index([names.get(a, a) for a in df.index], name=t("ethical_area"))
    return df


def section(ctx, result, *, download=False):
    """Case and group selectors and the delta MPI map of the selection; with ``download`` a button
    beside the header opens the CSV of every group of the case."""
    schema = ctx.schema
    # selection to navigate the cases
    ETHICAL_CASE_LABELS = {case: t(f"ethical_case_{case}") for case in schema.ethical_cases}
    # One selector per axis; "total" is the whole population.
    ETHICAL_AXIS_LABELS = {
        axis: {g: t(f"ethical_{axis}_{g}") for g in groups}
        for axis, groups in schema.ethical_axes.items()
    }
    ethical_columns = st.columns(1 + len(ETHICAL_AXIS_LABELS))
    with ethical_columns[0]:
        ethical_case = st.selectbox(
            t("ethical_select_case"),
            list(ETHICAL_CASE_LABELS.keys()),
            format_func=lambda k: ETHICAL_CASE_LABELS[k],
        )
    ethical_selection = {}
    for column, (axis, labels) in zip(ethical_columns[1:], ETHICAL_AXIS_LABELS.items()):
        with column:
            ethical_selection[axis] = st.selectbox(
                t(f"ethical_select_{axis}"),
                list(labels.keys()),
                format_func=lambda k, labels=labels: labels[k],
            )

    # Axes the case does not carry show the total.
    ethical_groups = {
        axis: group if axis in schema.ethical_cases[ethical_case] else "total"
        for axis, group in ethical_selection.items()
    }
    group_key = ethics_group(*ethical_groups.values())
    by_area = schema.fragility_groups and result.ethics_areas is not None
    view = "zones"
    if by_area:
        view = st.selectbox(t("ethical_map_view"), ["areas", "zones"],
                            format_func=lambda k: t(f"ethical_map_{k}"))
    maps = result.ethics_areas if view == "areas" else result.ethics
    delta_map = maps[ethical_case][group_key]

    # plot the delta map
    title = t("ethical_delta_mpi_header").format(
        case=ETHICAL_CASE_LABELS[ethical_case],
        slice=" / ".join(ETHICAL_AXIS_LABELS[a][g] for a, g in ethical_groups.items()),
        year=schema.ethical_year,
    )
    label = t("ethical_delta_mpi_label").format(case=ETHICAL_CASE_LABELS[ethical_case])
    areas = guarded(get_adapter().areas) if view == "areas" else None
    axis_labels = ETHICAL_AXIS_LABELS
    if title_with_download(title, "download_ethics" if download else None):
        if view == "areas":
            download_dialog(label, f"delta_mpi_{ethical_case}_areas.csv",
                            lambda: area_dataframe(areas, result, ethical_case, axis_labels))
        else:
            download_dialog(label, f"delta_mpi_{ethical_case}.csv",
                            lambda: delta_dataframe(ctx, result, ethical_case, axis_labels))
    if view == "areas":
        fig = plot_area_map(areas, delta_map.values, label=label, column=delta_map.column,
                            year=schema.ethical_year, flagged=result.flagged_areas,
                            flagged_label=t("ethical_flagged"))
    else:
        fig = plot_ethics_map(delta_map.values, label=label, column=delta_map.column,
                              year=schema.ethical_year)
    st.plotly_chart(fig, width='stretch')
    if by_area:
        st.caption(t("ethical_mode_behavior") + " " + t("ethical_relative_note"))
        st.caption(t("ethical_attributed").format(share=result.attributed_share))
        if view == "areas":
            not_exposed = int(np.isnan(list(delta_map.values.values())).sum())
            st.caption(t("ethical_not_exposed").format(n=not_exposed))

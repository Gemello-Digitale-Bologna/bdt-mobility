"""Ethics: case and group selectors, delta MPI map."""

import streamlit as st

from bdt_mobility.simulation.backend.output import ethics_group
from bdt_mobility.simulation.plot import plot_ethics_map
from bdt_mobility.simulation.session_lang import t


def section(schema, result):
    """Case and group selectors and the delta MPI map of the selection."""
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
    delta_map = result.ethics[ethical_case][ethics_group(*ethical_groups.values())]

    # plot the delta map
    st.subheader(t("ethical_delta_mpi_header").format(
        case=ETHICAL_CASE_LABELS[ethical_case],
        slice=" / ".join(ETHICAL_AXIS_LABELS[a][g] for a, g in ethical_groups.items()),
        year=schema.ethical_year,
    ))
    fig = plot_ethics_map(
        delta_map.values,
        label=t("ethical_delta_mpi_label").format(case=ETHICAL_CASE_LABELS[ethical_case]),
        column=delta_map.column,
        year=schema.ethical_year,
    )
    st.plotly_chart(fig, width='stretch')

"""The page of the fragility module: what it shows and the case, its filters, then where the
fragility changes (statistical areas), for which groups (the city, or the area picked), and the
delta MPI by zone."""

import streamlit as st

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui.charts import chart_section
from bdt_mobility.simulation.ui.modules.ethics import charts
from bdt_mobility.simulation.ui.state import scenarios
from bdt_mobility.simulation.ui.state.views import view_key


def ethics_page(ctx):
    """Fragility of the population, by case and group: where it changes (statistical areas), for
    which groups (the city, or the area clicked on the map), then the delta MPI by zone."""
    st.header(t("nav_ethics"))
    st.markdown(t("focus_ethics_intro"))
    st.caption(t("ethics_reference").format(areas=len(ctx.areas), year=ctx.schema.ethical_year))
    result = scenarios.active_result()
    case, group = charts.filters(ctx.schema)
    st.markdown(t(f"ethics_case_description_{case}"))

    levels = {"case": case, "group": group,
              "only_raised": st.session_state[view_key("ethics", "raised_only", True)]}
    area = chart_section(ctx, result, charts.LEVELS, levels,
                         body=lambda: charts.where(ctx, result, levels))
    st.space("medium")

    def groups_body():
        st.markdown(t("ethics_groups_city") if area is None else t("ethics_groups_area"))
        charts.draw_groups(ctx, result, {"case": case, "area": area}, key="fragility_groups")
        st.caption(t("ethics_groups_caption"))

    chart_section(ctx, result, charts.GROUPS, {"case": case, "area": area},
                  body=groups_body)
    st.space("medium")
    delta = {"case": case, "group": group}
    chart_section(ctx, result, charts.DELTA, delta,
                  body=lambda: charts.delta(ctx, result, delta))


def pages(ctx):
    """The page of the module, if the model computes the fragility."""
    if not ctx.schema.ethics_enabled:
        return []
    return [st.Page(lambda: ethics_page(ctx), title=t("nav_ethics"),
                    icon=":material/diversity_3:", url_path="ethics")]

"""The page of the fragility module: what it shows, the indicators of every case, the case and
its filters, then where the fragility changes (statistical areas), for which groups (the city,
or the area picked), and the delta MPI by zone."""

import streamlit as st

from bdt_mobility.simulation.ui.charts import chart_section
from bdt_mobility.simulation.ui.i18n import t
from bdt_mobility.simulation.ui.modules.ethics import charts
from bdt_mobility.simulation.ui.modules.ethics.indicators import case_indicators
from bdt_mobility.simulation.ui.state import scenarios
from bdt_mobility.simulation.ui.utils.format import fmt
from bdt_mobility.simulation.ui.widgets import dimension_title, table

#: The id of the page (its ``url_path``).
ETHICS = "ethics"


def _indicators(ctx, result):
    """A row per case: the areas raised a level out of all and their residents, the areas at a
    high level without → with the policy, the mean delta MPI, the group most affected."""
    rows = []
    for case in ctx.schema.ethical_cases:
        k = case_indicators(result.ethics_data[case])
        rows.append((t(f"ethical_case_{case}"), t("overview_of").format(n=k.raised, total=k.areas),
                     fmt(k.raised_residents), f"{k.high.before} \u2192 {k.high.after}",
                     fmt(k.mean, 3), charts.group_name(ctx.schema, k.top[0])))
    table(rows, [t(f"ethics_table_{c}") for c in
                 ("case", "worse", "residents", "high", "mean", "top")])


def ethics_page(ctx):
    """Fragility of the population, by case and group: where it changes (statistical areas), for
    which groups (the city, or the area picked), then the delta MPI by zone. Only the levels have
    an interactive version (the map and the table of :func:`~.charts.where`)."""
    dimension_title(t("nav_ethics"))
    st.markdown(t("focus_ethics_intro"))
    st.caption(t("ethics_reference").format(areas=len(ctx.areas),
                                            year=ctx.schema.ethical_year))
    result = scenarios.active_result()
    st.subheader(t("header_indicators"))
    _indicators(ctx, result)
    case, group = charts.filters(ctx.schema)
    st.markdown(t(f"ethics_case_description_{case}"))

    levels = {"case": case, "group": group,
              "only_raised": charts.raised_only()}
    area = chart_section(ctx, result, charts.LEVELS, levels,
                         body=lambda: charts.where(ctx, result, levels))
    st.space("medium")
    chart_section(ctx, result, charts.GROUPS, {"case": case, "area": area})
    st.space("medium")
    chart_section(ctx, result, charts.DELTA, {"case": case, "group": group})


def pages(ctx):
    """The page of the module, if the model computes the fragility."""
    if not ctx.schema.ethics_enabled:
        return []
    return [st.Page(lambda: ethics_page(ctx), title=t("nav_ethics"),
                    icon=":material/diversity_3:", url_path=ETHICS)]

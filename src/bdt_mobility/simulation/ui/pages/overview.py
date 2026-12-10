"""Overview: three indicators of the active scenario for each dimension, against the scenario
without the policy; each tile explains its indicator (its help) and links to the focus page that
details it (a fragility tile opens it on its case)."""

import streamlit as st

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui.modules.ethics.indicators import case_indicators
from bdt_mobility.simulation.ui.modules.transport.indicators import emission_effects, peak
from bdt_mobility.simulation.ui.state import scenarios
from bdt_mobility.simulation.ui.state.views import VIEW
from bdt_mobility.simulation.ui.utils.format import fmt
from bdt_mobility.simulation.ui.utils.timesteps import step_time


def _percent(part, whole):
    return 100 * part / whole if whole else 0.0


def _change(base, modified):
    """Change in percent, signed, with the separators of the language."""
    return f"{fmt(_percent(modified - base, base), 1, sign=True)}%"


def _row(title, caption):
    """Header of a row and what its tiles show; returns the columns of its three tiles."""
    st.subheader(title)
    st.caption(caption)
    return st.columns(3)


def _open(state):
    st.session_state.update(state)


def _tile(column, page, key, state=None, **metric):
    """``st.metric`` of ``metric`` with a link to ``page``, opened with the session ``state``
    (e.g. the case of the fragility page)."""
    with column.container(border=True):
        st.metric(**metric)
        with st.container(horizontal_alignment="right"):
            if st.button(t("overview_open"), key=f"open_{key}", icon=":material/arrow_forward:",
                         type="tertiary", help=page.title, on_click=_open, args=(state or {},)):
                st.switch_page(page)


def transport_row(result, page):
    k = result.kpis
    inflow, traffic, mode_shift = _row(t("overview_transport"), t("overview_change_caption"))
    shifted = k["Mode-shifted inflow [veh/day]"]
    _tile(inflow, page, "inflow",
          label=t("overview_inflow"),
          value=_change(k["Base inflow [veh/day]"], k["Modified inflow [veh/day]"]),
          delta=f"{fmt(k['Inflow difference [veh/day]'], sign=True)} "
                f"{t('overview_unit_vehicles_day')}",
          delta_color="inverse",
          help=t("overview_inflow_help").format(
              mode=fmt(shifted), lost=fmt(k["Lost inflow [veh/day]"]),
              time=fmt(k["Time-shifted inflow [veh/day]"])))
    _tile(traffic, page, "traffic",
          label=t("overview_traffic"),
          value=_change(k["Base traffic [max veh]"], k["Modified traffic [max veh]"]),
          delta=f"{fmt(k['Traffic difference [max veh]'], sign=True)} "
                f"{t('overview_unit_vehicles')}",
          delta_color="inverse", help=t("overview_traffic_help"))
    _tile(mode_shift, page, "mode_shift",
          label=t("overview_mode_shift"), value=fmt(shifted),
          delta=t("overview_share_of_inflow").format(
              share=fmt(_percent(shifted, k["Base inflow [veh/day]"]), 1)),
          delta_color="off", delta_arrow="off", help=t("overview_mode_shift_help"))


def emissions_row(result, page):
    """Emissions of the day, their peak, and the part of the change due to the fleet (a trial,
    see :mod:`~bdt_mobility.simulation.ui.modules.transport.indicators`)."""
    k, series = result.kpis, result.series["emissions"]
    day, highest, fleet = _row(t("overview_emissions"), t("overview_change_caption"))
    zone_change = series.modified_zone.sum(axis=1) - series.base_zone.sum(axis=1)
    _tile(day, page, "nox_day",
          label=t("overview_nox_day"),
          value=_change(k["Base emissions [NOx gr/day]"], k["Emissions [NOx gr/day]"]),
          delta=f"{fmt(k['Emissions difference [NOx gr/day]'] / 1000, 1, sign=True)} "
                f"{t('overview_unit_kg_day')}",
          delta_color="inverse",
          help=t("overview_nox_day_help").format(down=int((zone_change < 0).sum()),
                                                 zones=len(zone_change)))
    p = peak(series)
    _tile(highest, page, "nox_peak",
          label=t("overview_nox_peak"), value=_change(p["before"], p["after"]),
          delta=t("overview_nox_peak_at").format(after=step_time(p["after_step"]),
                                                 before=step_time(p["before_step"])),
          delta_color="off", delta_arrow="off", help=t("overview_nox_peak_help"))
    e = emission_effects(result.series["traffic"], series)
    window = (t("overview_fleet_window").format(start=step_time(e["steps"][0]),
                                                end=step_time(e["steps"][1]))
              if e["steps"] else "")
    _tile(fleet, page, "fleet",
          label=t("overview_fleet"),
          value=f"{fmt(e['fleet'] / 1000, 1, sign=True)} {t('overview_unit_kg_day')}",
          delta=t("overview_fleet_share").format(share=fmt(_percent(e["fleet"], e["total"]))),
          delta_color="off", delta_arrow="off",
          help=t("overview_fleet_help").format(
              traffic=fmt(e["traffic"] / 1000, 1, sign=True),
              fleet=fmt(e["fleet"] / 1000, 1, sign=True),
              factor=fmt(_percent(e["factor"][1] - e["factor"][0], e["factor"][0]), 1,
                         sign=True),
              window=window))


def ethics_row(ctx, result, page):
    """One tile per case: the statistical areas raised a fragility level, the change of the areas
    in the two highest levels, the residents of the raised areas."""
    cases = list(ctx.schema.ethical_cases)
    for column, case in zip(_row(t("overview_ethics"), t("overview_ethics_caption")), cases):
        k = case_indicators(result.ethics_data[case])
        before, after = k["high"]
        net = after - before
        raised = k["raised"]
        _tile(column, page, f"case_{case}", state={f"{VIEW}ethics_case": case},
              label=t(f"ethical_case_{case}"),
              value=f"{raised} {t('overview_area' if raised == 1 else 'overview_areas')}",
              delta=t("overview_high").format(net=f"{net:+d}" if net else "0", before=before,
                                              after=after),
              delta_color="inverse" if net else "off", delta_arrow="auto" if net else "off",
              help=t("overview_case_help").format(residents=fmt(k["raised_residents"])))


def render(ctx, pages):
    """``pages``: ``{url_path: page}`` of the navigation, for the links of the tiles."""
    st.header(t("nav_overview"))
    result = scenarios.active_result()
    transport_row(result, pages["transport"])
    emissions_row(result, pages["emissions"])
    if ctx.schema.ethics_enabled and result.ethics_data:
        ethics_row(ctx, result, pages["ethics"])

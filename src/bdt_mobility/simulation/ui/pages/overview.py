"""Overview: three indicators of the active scenario for each dimension, against the scenario
without the policy, each row with a link to its focus page."""

import streamlit as st

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui import scenarios
from bdt_mobility.simulation.ui.emissions_indicators import emission_effects, peak, step_time
from bdt_mobility.simulation.ui.ethics_thresholds import case_indicators
from bdt_mobility.simulation.ui.widgets import fmt


def _percent(part, whole):
    return 100 * part / whole if whole else 0.0


def _change(base, modified):
    """Change in percent, signed, with the separators of the language."""
    return f"{fmt(_percent(modified - base, base), 1, sign=True)}%"


def _row(title, caption, page):
    """Header of a row, what its tiles show and the link to its focus page; returns the columns
    of its three tiles."""
    c_title, c_link = st.columns([2, 1], vertical_alignment="bottom")
    c_title.subheader(title)
    c_title.caption(caption)
    with c_link.container(horizontal_alignment="right"):
        st.page_link(page, label=t("overview_open"), icon=":material/arrow_forward:",
                     help=page.title)
    return st.columns(3)


def transport_row(result, page):
    k = result.kpis
    inflow, traffic, mode_shift = _row(t("overview_transport"), t("overview_change_caption"),
                                       page)
    inflow.metric(
        t("overview_inflow"),
        _change(k["Base inflow [veh/day]"], k["Modified inflow [veh/day]"]),
        f"{fmt(k['Inflow difference [veh/day]'], sign=True)} {t('overview_unit_vehicles_day')}",
        delta_color="inverse", border=True)
    traffic.metric(
        t("overview_traffic"),
        _change(k["Base traffic [max veh]"], k["Modified traffic [max veh]"]),
        f"{fmt(k['Traffic difference [max veh]'], sign=True)} {t('overview_unit_vehicles')}",
        delta_color="inverse", border=True)
    shifted = k["Mode-shifted inflow [veh/day]"]
    mode_shift.metric(
        t("overview_mode_shift"), fmt(shifted),
        t("overview_share_of_inflow").format(
            share=fmt(_percent(shifted, k["Base inflow [veh/day]"]), 1)),
        delta_color="off", delta_arrow="off", border=True)


def emissions_row(result, page):
    """Emissions of the day, their peak, and the part of the change due to the fleet (a trial,
    see :mod:`~bdt_mobility.simulation.ui.emissions_indicators`)."""
    k, series = result.kpis, result.series["emissions"]
    day, highest, fleet = _row(t("overview_emissions"), t("overview_change_caption"), page)
    zone_change = series.modified_zone.sum(axis=1) - series.base_zone.sum(axis=1)
    day.metric(
        t("overview_nox_day"),
        _change(k["Base emissions [NOx gr/day]"], k["Emissions [NOx gr/day]"]),
        f"{fmt(k['Emissions difference [NOx gr/day]'] / 1000, 1, sign=True)} "
        f"{t('overview_unit_kg_day')}",
        delta_color="inverse", border=True,
        help=t("overview_nox_day_help").format(down=int((zone_change < 0).sum()),
                                               zones=len(zone_change)))
    p = peak(series)
    highest.metric(
        t("overview_nox_peak"), _change(p["before"], p["after"]),
        t("overview_nox_peak_at").format(after=step_time(p["after_step"]),
                                         before=step_time(p["before_step"])),
        delta_color="off", delta_arrow="off", border=True, help=t("overview_nox_peak_help"))
    e = emission_effects(result.series["traffic"], series)
    window = (t("overview_fleet_window").format(start=step_time(e["steps"][0]),
                                                end=step_time(e["steps"][1]))
              if e["steps"] else "")
    fleet.metric(
        t("overview_fleet"),
        f"{fmt(e['fleet'] / 1000, 1, sign=True)} {t('overview_unit_kg_day')}",
        t("overview_fleet_share").format(share=fmt(_percent(e["fleet"], e["total"]))),
        delta_color="off", delta_arrow="off", border=True,
        help=t("overview_fleet_help").format(
            traffic=fmt(e["traffic"] / 1000, 1, sign=True),
            fleet=fmt(e["fleet"] / 1000, 1, sign=True),
            factor=fmt(_percent(e["factor"][1] - e["factor"][0], e["factor"][0]), 1, sign=True),
            window=window))


def ethics_row(ctx, result, page):
    """One tile per case: the statistical areas raised a fragility level, the change of the areas
    in the two highest levels, the residents of the raised areas."""
    cases = list(ctx.schema.ethical_cases)
    for column, case in zip(_row(t("overview_ethics"), t("overview_ethics_caption"), page),
                            cases):
        k = case_indicators(result.ethics_data[case])
        before, after = k["high"]
        net = after - before
        column.metric(
            t(f"ethical_case_{case}"), str(k["raised"]),
            t("overview_high").format(net=f"{net:+d}" if net else "0", before=before, after=after),
            delta_color="inverse" if net else "off", delta_arrow="auto" if net else "off",
            help=t("overview_case_help").format(residents=fmt(k["raised_residents"])),
            border=True)


def render(ctx, pages):
    """``pages``: ``{url_path: page}`` of the navigation, for the links of the rows."""
    st.header(t("nav_overview"))
    result = scenarios.active_result()
    transport_row(result, pages["transport"])
    emissions_row(result, pages["emissions"])
    if ctx.schema.ethics_enabled and result.ethics_data:
        ethics_row(ctx, result, pages["ethics"])

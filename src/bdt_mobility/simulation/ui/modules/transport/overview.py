"""What the transport module shows of a scenario in the overview (its rows of tiles) and in the
comparison (its rows of the table), from the KPIs and the series of the output."""

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui.modules.transport.indicators import emission_effects, peak
from bdt_mobility.simulation.ui.utils.format import change, fmt, percent, percent_change
from bdt_mobility.simulation.ui.utils.timesteps import step_time


def _transport_row(result):
    k = result.kpis
    shifted = k["Mode-shifted inflow [veh/day]"]
    return dict(title=t("overview_transport"), caption=t("overview_change_caption"),
                page="transport", tiles=[
        dict(key="inflow", label=t("overview_inflow"),
             value=percent_change(k["Base inflow [veh/day]"], k["Modified inflow [veh/day]"]),
             delta=f"{fmt(k['Inflow difference [veh/day]'], sign=True)} "
                   f"{t('overview_unit_vehicles_day')}",
             delta_color="inverse",
             help=t("overview_inflow_help").format(
                 mode=fmt(shifted), lost=fmt(k["Lost inflow [veh/day]"]),
                 time=fmt(k["Time-shifted inflow [veh/day]"]))),
        dict(key="traffic", label=t("overview_traffic"),
             value=percent_change(k["Base traffic [max veh]"], k["Modified traffic [max veh]"]),
             delta=f"{fmt(k['Traffic difference [max veh]'], sign=True)} "
                   f"{t('overview_unit_vehicles')}",
             delta_color="inverse", help=t("overview_traffic_help")),
        dict(key="mode_shift", label=t("overview_mode_shift"), value=fmt(shifted),
             delta=t("overview_share_of_inflow").format(
                 share=fmt(percent(shifted, k["Base inflow [veh/day]"]), 1)),
             delta_color="off", delta_arrow="off", help=t("overview_mode_shift_help")),
    ])


def _emissions_row(result):
    """Emissions of the day, their peak, and the part of the change due to the fleet (a trial,
    see :mod:`.indicators`)."""
    k, series = result.kpis, result.series["emissions"]
    zone_change = series.modified_zone.sum(axis=1) - series.base_zone.sum(axis=1)
    p = peak(series)
    e = emission_effects(result.series["traffic"], series)
    window = (t("overview_fleet_window").format(start=step_time(e["steps"][0]),
                                                end=step_time(e["steps"][1]))
              if e["steps"] else "")
    return dict(title=t("overview_emissions"), caption=t("overview_change_caption"),
                page="emissions", tiles=[
        dict(key="nox_day", label=t("overview_nox_day"),
             value=percent_change(k["Base emissions [NOx gr/day]"], k["Emissions [NOx gr/day]"]),
             delta=f"{fmt(k['Emissions difference [NOx gr/day]'] / 1000, 1, sign=True)} "
                   f"{t('overview_unit_kg_day')}",
             delta_color="inverse",
             help=t("overview_nox_day_help").format(down=int((zone_change < 0).sum()),
                                                    zones=len(zone_change))),
        dict(key="nox_peak", label=t("overview_nox_peak"),
             value=percent_change(p["before"], p["after"]),
             delta=t("overview_nox_peak_at").format(after=step_time(p["after_step"]),
                                                    before=step_time(p["before_step"])),
             delta_color="off", delta_arrow="off", help=t("overview_nox_peak_help")),
        dict(key="fleet", label=t("overview_fleet"),
             value=f"{fmt(e['fleet'] / 1000, 1, sign=True)} {t('overview_unit_kg_day')}",
             delta=t("overview_fleet_share").format(share=fmt(percent(e["fleet"], e["total"]))),
             delta_color="off", delta_arrow="off",
             help=t("overview_fleet_help").format(
                 traffic=fmt(e["traffic"] / 1000, 1, sign=True),
                 fleet=fmt(e["fleet"] / 1000, 1, sign=True),
                 factor=fmt(percent(e["factor"][1] - e["factor"][0], e["factor"][0]), 1,
                            sign=True),
                 window=window)),
    ])


def overview_rows(ctx, result):
    return [_transport_row(result), _emissions_row(result)]


def comparison_rows(ctx, a, b):
    """The indicators of the overview, each scenario with its policy (see
    :func:`~bdt_mobility.simulation.ui.utils.format.change`)."""
    day, kg = t("overview_unit_vehicles_day"), t("overview_unit_kg_day")
    rows = []
    for dimension, label, kpi, unit, scale, decimals, better in (
            ("overview_transport", "overview_inflow", "Modified inflow [veh/day]", day, 1, 0, -1),
            ("overview_transport", "overview_traffic", "Modified traffic [max veh]",
             t("overview_unit_vehicles"), 1, 0, -1),
            ("overview_transport", "overview_mode_shift", "Mode-shifted inflow [veh/day]", day,
             1, 0, 1),
            ("overview_emissions", "overview_nox_day", "Emissions [NOx gr/day]", kg, 1000, 1,
             -1)):
        va, vb = a.kpis[kpi] / scale, b.kpis[kpi] / scale
        rows.append((t(dimension), t(label), f"{fmt(va, decimals)} {unit}",
                     f"{fmt(vb, decimals)} {unit}", *change(va, vb, unit, decimals, better)))
    emissions = t("overview_emissions")
    pa, pb = peak(a.series["emissions"]), peak(b.series["emissions"])
    rows.append((emissions, t("overview_nox_peak"),
                 t("comparison_at").format(time=step_time(pa["after_step"])),
                 t("comparison_at").format(time=step_time(pb["after_step"])),
                 *change(pa["after"], pb["after"], None, 1, -1)))
    fa, fb = (emission_effects(r.series["traffic"], r.series["emissions"])["fleet"] / 1000
              for r in (a, b))
    rows.append((emissions, t("overview_fleet"), f"{fmt(fa, 1, sign=True)} {kg}",
                 f"{fmt(fb, 1, sign=True)} {kg}", *change(fa, fb, kg, 1, -1, in_percent=False)))
    return rows

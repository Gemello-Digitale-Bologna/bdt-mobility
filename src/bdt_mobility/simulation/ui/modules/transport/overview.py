"""What the transport module shows of a scenario in the overview (its rows of tiles) and in the
comparison (its rows of the table), from the KPIs and the series of the output."""

from bdt_mobility.simulation.ui.i18n import t
from bdt_mobility.simulation.ui.modules.transport.indicators import peak, zone_drops
from bdt_mobility.simulation.ui.modules.transport.pages import EMISSIONS, TRANSPORT
from bdt_mobility.simulation.ui.utils.format import (
    ComparisonRow,
    change,
    fmt,
    percent,
    percent_change,
)
from bdt_mobility.simulation.ui.utils.timesteps import step_time


def _transport_row(result):
    k = result.kpis
    shifted = k["Mode-shifted inflow [veh/day]"]
    return dict(title=t("overview_transport"), caption=t("overview_change_caption"),
                page=TRANSPORT, tiles=[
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
        dict(key="mode_shift", label=t("overview_mode_shift"),
             value=f"{fmt(shifted)} {t('overview_unit_people')}",
             delta=t("overview_share_of_inflow").format(
                 share=fmt(percent(shifted, k["Base inflow [veh/day]"]), 1)),
             delta_color="off", delta_arrow="off", help=t("overview_mode_shift_help")),
    ])


def _emissions_row(ctx, result):
    """Emissions of the day, their peak, and the zones where they drop."""
    k, series = result.kpis, result.series["emissions"]
    p = peak(series)
    drops = zone_drops(series)
    if drops.largest is None:
        largest = dict(delta=t("overview_zones_none"), delta_color="off", delta_arrow="off")
    else:
        row, pct = drops.largest
        largest = dict(delta=t("overview_zones_largest").format(
            pct=fmt(pct, 1, sign=True), zone=ctx.zones["name"].iloc[row]), delta_color="inverse")
    return dict(title=t("overview_emissions"), caption=t("overview_change_caption"),
                page=EMISSIONS, tiles=[
        dict(key="nox_day", label=t("overview_nox_day"),
             value=percent_change(k["Base emissions [NOx gr/day]"], k["Emissions [NOx gr/day]"]),
             delta=f"{fmt(k['Emissions difference [NOx gr/day]'] / 1000, 1, sign=True)} "
                   f"{t('overview_unit_kg_day')}",
             delta_color="inverse", help=t("overview_nox_day_help")),
        dict(key="nox_peak", label=t("overview_nox_peak"),
             value=percent_change(p.value.before, p.value.after),
             delta=t("overview_nox_peak_at").format(after=step_time(p.step.after),
                                                    before=step_time(p.step.before)),
             delta_color="off", delta_arrow="off", help=t("overview_nox_peak_help")),
        dict(key="zones_down", label=t("overview_zones_down"),
             value=t("overview_zones_of").format(down=drops.down, zones=drops.zones),
             help=t("overview_zones_down_help"), **largest),
    ])


def overview_rows(ctx, result):
    return [_transport_row(result), _emissions_row(ctx, result)]


def comparison_rows(ctx, a, b):
    """The indicators of the overview, each scenario with its policy (see
    :func:`~bdt_mobility.simulation.ui.utils.format.change`)."""
    day, kg = t("overview_unit_vehicles_day"), t("overview_unit_kg_day")
    rows = []
    for dimension, label, kpi, unit, scale, decimals, better in (
            ("overview_transport", "overview_inflow", "Modified inflow [veh/day]", day, 1, 0, -1),
            ("overview_transport", "overview_traffic", "Modified traffic [max veh]",
             t("overview_unit_vehicles"), 1, 0, -1),
            ("overview_transport", "overview_mode_shift", "Mode-shifted inflow [veh/day]",
             f"{t('overview_unit_people')} {day}", 1, 0, 1),
            ("overview_emissions", "overview_nox_day", "Emissions [NOx gr/day]", kg, 1000, 1,
             -1)):
        va, vb = a.kpis[kpi] / scale, b.kpis[kpi] / scale
        rows.append(ComparisonRow(t(dimension), t(label), f"{fmt(va, decimals)} {unit}",
                     f"{fmt(vb, decimals)} {unit}", *change(va, vb, unit, decimals, better)))
    emissions = t("overview_emissions")
    pa, pb = peak(a.series["emissions"]), peak(b.series["emissions"])
    rows.append(ComparisonRow(emissions, t("overview_nox_peak"),
                 t("comparison_at").format(time=step_time(pa.step.after)),
                 t("comparison_at").format(time=step_time(pb.step.after)),
                 *change(pa.value.after, pb.value.after, None, 1, -1)))
    da, db = (zone_drops(r.series["emissions"]) for r in (a, b))
    rows.append(ComparisonRow(emissions, t("overview_zones_down"),
                 t("overview_zones_of").format(down=da.down, zones=da.zones),
                 t("overview_zones_of").format(down=db.down, zones=db.zones),
                 *change(da.down, db.down, t("overview_unit_zones"), 0, 1,
                         in_percent=False)))
    return rows

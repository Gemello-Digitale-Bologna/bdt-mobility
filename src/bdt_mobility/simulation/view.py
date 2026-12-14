"""Figures of the dashboard, built from the plain series of a ``MobilityOutput``.

``zone`` selects the view: ``0`` the total over the zone of interest, ``-1``
the map (``time`` an instant or a ``(start, end)`` interval), otherwise a list
of zone rows whose series are summed.
"""

import pandas as pd
import plotly.express as px

from bdt_mobility.simulation.plot import (
    plot_bar_graph,
    plot_field_graph,
    plot_map_graph,
    plot_multifield_graph,
    set_map,
)
from bdt_mobility.simulation.session_lang import t

__all__ = [
    "group_kpi_table",
    "group_outcomes",
    "group_welfare_loss",
    "plot_emissions",
    "plot_flow",
    "plot_group_behavior",
    "plot_group_welfare",
    "plot_traffic",
    "set_map",
]


def _plot_metric(series, zone, time, *, label, unit, map_label, map_unit,
                 transformer=None, map_function=sum):
    if isinstance(zone, int) and zone == 0:
        return plot_field_graph(series.modified,
                                horizontal_label=t("plot_time"),
                                vertical_label=label,
                                vertical_unit=unit,
                                vertical_transformer=transformer,
                                reference_line=series.base)
    if isinstance(zone, int) and zone == -1:
        return plot_map_graph(series.modified_zone, time=time,
                              label=map_label, unit=map_unit, function=map_function)
    return plot_multifield_graph(series.modified_zone, zone,
                                 horizontal_label=t("plot_time"),
                                 vertical_label=label,
                                 vertical_unit=unit,
                                 vertical_transformer=transformer,
                                 reference_values=series.base_zone)


def _per_hour(x):
    return x * 12  # 5-minute steps -> per hour


def plot_flow(result, zone=0, time=None):
    return _plot_metric(result.series["inflow"], zone, time,
                        label=t("plot_flow_label"), unit=t("plot_flow_unit"),
                        map_label=t("plot_flow_map_label"), map_unit=t("plot_flow_unit"),
                        transformer=_per_hour)


def plot_traffic(result, zone=0, time=None):
    return _plot_metric(result.series["traffic"], zone, time,
                        label=t("plot_traffic_label"), unit=t("plot_traffic_unit"),
                        map_label=t("plot_traffic_label"), map_unit=t("plot_traffic_map_unit"),
                        map_function=max)


def plot_emissions(result, zone=0, time=None):
    return _plot_metric(result.series["emissions"], zone, time,
                        label=t("plot_emissions_label"), unit=t("plot_emissions_unit"),
                        map_label=t("plot_emissions_label"), map_unit=t("plot_emissions_map_unit"),
                        transformer=_per_hour)


# KPI of each outcome -> its i18n key; the rest of the base inflow is unaffected
GROUP_OUTCOMES = {
    "Paying base inflow [veh/day]": "group_paid",
    "Time-shifted inflow [veh/day]": "group_time_shifted",
    "Mode-shifted inflow [veh/day]": "group_mode_shifted",
    "Lost inflow [veh/day]": "group_lost",
}


def group_label(key):
    """Translated label of a fragility group or case key, e.g. ``"income+minors"``."""
    if key == "non_fragile":
        return t("group_non_fragile")
    return " + ".join(t(f"ethical_case_{case}") for case in key.split("+"))


def group_outcomes(row):
    """Shares of a row's base inflow by outcome, plus the unaffected rest (exempt or off-hours)."""
    base = row["Base inflow [veh/day]"]
    shares = {key: row[kpi] / base if base else 0.0 for kpi, key in GROUP_OUTCOMES.items()}
    shares["group_unaffected"] = (1.0 - sum(shares.values())) if base else 0.0
    return shares


def group_welfare_loss(row):
    """Loss per intended trip: fees paid plus half the fee per changed trip (rule of half)."""
    base = row["Base inflow [veh/day]"]
    changed = sum(row[kpi] for kpi in GROUP_OUTCOMES if kpi != "Paying base inflow [veh/day]")
    paid = row["Paying base inflow [veh/day]"]
    return row["Average cost [€/day]"] * (paid + changed / 2) / base if base else 0.0


def plot_group_behavior(group_kpis):
    """100% stacked bars of each row's base inflow by outcome."""
    outcomes = [group_outcomes(row) for row in group_kpis.values()]
    colors = px.colors.sequential.Reds[::-1][1::2] + ["lightgray"]
    return plot_bar_graph([group_label(k) for k in group_kpis],
                          {t(key): [100 * o[key] for o in outcomes] for key in outcomes[0]},
                          unit="%", stack=True, colors=colors)


def plot_group_welfare(group_kpis, income_ratio):
    """Welfare loss per intended trip, in € and relative to income (income-fragile rows)."""
    loss = {k: group_welfare_loss(row) for k, row in group_kpis.items()}
    income = {k: income_ratio if "income" in k.split("+") else 1.0 for k in group_kpis}
    return plot_bar_graph([group_label(k) for k in group_kpis],
                          {t("group_welfare"): list(loss.values()),
                           t("group_welfare_income"): [loss[k] / income[k] for k in group_kpis]},
                          unit="€")


def group_kpi_table(group_kpis, kpi_labels):
    """KPI rows as a table with translated row and column labels."""
    table = pd.DataFrame.from_dict(group_kpis, orient="index")
    table = table.drop(columns="Paying base inflow [veh/day]")
    return table.rename(index=group_label, columns=kpi_labels)

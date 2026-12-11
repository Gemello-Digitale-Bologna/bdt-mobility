"""Figures of the dashboard, built from the plain series of a ``MobilityOutput``.

``zone`` selects the view: ``0`` the total over the zone of interest, ``-1``
the map (``time`` an instant or a ``(start, end)`` interval), otherwise a list
of zone rows whose series are summed.
"""

from bdt_mobility.simulation.plot import (
    plot_field_graph,
    plot_map_graph,
    plot_multifield_graph,
    set_map,
)
from bdt_mobility.simulation.session_lang import t

__all__ = ["plot_emissions", "plot_flow", "plot_traffic", "set_map"]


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

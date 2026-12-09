"""Presentation metadata of the mobility model: KPI grouping and display names."""

from __future__ import annotations

from bdt_mobility.simulation.i18n import translate

__all__ = ["KPI_GROUPS", "kpi_groups"]

#: ``(category label key, {KPI name: label key})``, in display order. KPI names
#: are the keys of ``compute_kpis()``; KPIs not listed here are not displayed.
KPI_GROUPS: list[tuple[str, dict[str, str]]] = [
    ("kpi_flow_category", {
        "Base inflow [veh/day]": "kpi_flow_base",
        "Modified inflow [veh/day]": "kpi_flow_modified",
        "Inflow difference [veh/day]": "kpi_flow_difference",
        "Time-shifted inflow [veh/day]": "kpi_flow_shifted",
    }),
    ("kpi_traffic_category", {
        "Base traffic [max veh]": "kpi_traffic_base",
        "Modified traffic [max veh]": "kpi_traffic_modified",
        "Traffic difference [max veh]": "kpi_traffic_difference",
    }),
    ("kpi_modal_category", {
        "Mode-shifted inflow [veh/day]": "kpi_modal_shifted",
    }),
    ("kpi_emissions_category", {
        "Base emissions [NOx gr/day]": "kpi_emissions_base",
        "Emissions [NOx gr/day]": "kpi_emissions_modified",
        "Emissions difference [NOx gr/day]": "kpi_emissions_difference",
    }),
    ("kpi_revenue_category", {
        "Paying inflow [veh/day]": "kpi_revenue_paying",
        "Average cost [€/day]": "kpi_revenue_avg_cost",
        "Collected fees [€/day]": "kpi_revenue_collected",
    }),
]


def kpi_groups(lang: str = "it") -> list[dict]:
    """Return ``[{"label": ..., "kpis": {KPI name: label}}, ...]`` in *lang*."""
    return [
        {
            "label": translate(category, lang),
            "kpis": {name: translate(key, lang) for name, key in kpis.items()},
        }
        for category, kpis in KPI_GROUPS
    ]

"""Emissions: the NOₓ emissions of the circulating vehicles, series of the transport model drawn
on the same visualization settings and KPIs as the transport (:mod:`.transport`)."""

from bdt_mobility.simulation.ui.components.transport import series_chart
from bdt_mobility.simulation.view import plot_emissions

CHARTS = {
    "emissions": series_chart("emissions", "header_emissions", plot_emissions),
}

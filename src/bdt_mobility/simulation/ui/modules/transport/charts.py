"""The charts of the transport module: the inflow and the traffic of the transport pages, the
emissions of the emissions page; series of the output drawn by :mod:`.series`."""

from bdt_mobility.simulation.ui.modules.transport.series import series_chart

FLOW = series_chart("flow", "inflow", "header_inflow", label="plot_flow_label",
                    unit="plot_flow_unit", map_label="plot_flow_map_label",
                    map_unit="plot_flow_unit", per_hour=True)
TRAFFIC = series_chart("traffic", "traffic", "header_traffic", label="plot_traffic_label",
                       unit="plot_traffic_unit", map_label="plot_traffic_label",
                       map_unit="plot_traffic_map_unit", map_function=max)
EMISSIONS = series_chart("emissions", "emissions", "header_emissions",
                         label="plot_emissions_label", unit="plot_emissions_unit",
                         map_label="plot_emissions_label", map_unit="plot_emissions_map_unit",
                         per_hour=True)

CHARTS = (FLOW, TRAFFIC, EMISSIONS)

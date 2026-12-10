"""Texts of the transport module in English: Transport and Emissions pages, visualization
settings, charts, tiles."""

comparison_at = "at {time}"
nav_transport = "Transport"
nav_emissions = "Emissions"
overview_inflow_help = (
    "Vehicles entering the policy area each day, with the policy against without. The trips "
    "moving to public transport ({mode}) and those given up ({lost}) drop; those moving their "
    "time ({time}) still enter."
)
overview_traffic_help = (
    "Highest number of vehicles circulating at the same time in the area during the day, with "
    "the policy against without."
)
overview_mode_shift_help = (
    "Trips a day moving from the car to public transport with the policy; below, their share of "
    "the inflow without the policy."
)
overview_change_caption = "Change from the scenario without the policy, over the whole day."
overview_transport = "Transport"
overview_inflow = "Inflow"
overview_traffic = "Traffic peak"
overview_mode_shift = "To public transport"
overview_share_of_inflow = "{share}% of the daily inflow"
overview_unit_vehicles_day = "per day"
overview_unit_vehicles = "vehicles"
overview_emissions = "Emissions"
overview_nox_day = "NO\u2093 per day"
overview_nox_day_help = (
    "NO\u2093 emissions of the vehicles circulating in the area over the whole day, with the "
    "policy against without. Zones with lower emissions: {down} of {zones}."
)
overview_nox_peak_at = "at {after} (before {before})"
overview_fleet = "Fleet effect"
overview_fleet_share = "{share}% of the change"
overview_fleet_help = (
    "How much of the change of the emissions comes from a cleaner fleet, not from less traffic. "
    "The emissions are traffic \u00d7 mean factor of the circulating fleet (from its euro "
    "classes, which the policy changes): the change splits into fewer vehicles ({traffic} kg) "
    "and a cleaner fleet ({fleet} kg); the mean factor changes by {factor}%{window}. A trial, to "
    "validate with the transport group."
)
overview_fleet_window = " from {start} to {end}"
overview_nox_peak_help = (
    "Highest 5-minute emissions of the day and their time, with and without the policy."
)
overview_nox_peak = "NO\u2093 peak"
overview_unit_kg_day = "kg per day"
header_inflow = "Inflow"
header_traffic = "Traffic"
header_emissions = "Emissions"
viz_settings = "Visualization settings"
viz_type = "Visualization type"
viz_full_area = "Full Urban Area"
viz_zone_selection = "Zone Selection"
viz_map = "Map"
viz_multi_zone = "Multiple zones"
viz_zones = "Zones"
viz_zones_placeholder = "All zones"
viz_time_interval = "Time interval"
viz_time = "Time"
dialog_download_include_ref = "Include reference data"
dialog_download_include_mod = "Include modified data"
dialog_download_include_zones = "Include zone details"
focus_transport_intro = (
    "How many vehicles enter the policy area and how many circulate in it during the day, "
    "without and with the policy. The visualization settings pick the whole area, some zones, or "
    "a map of the zones at a time or over a time window."
)
focus_transport_now = (
    "With the active scenario the inflow of the day changes by **{inflow}** vehicles ({pct}): "
    "{mode} trips move to public transport, {lost} are given up and {time} change their time but "
    "still enter. The traffic peak changes by **{traffic}** vehicles."
)
focus_emissions_intro = (
    "The NO\u2093 emissions of the circulating vehicles, from the traffic and the mean emission "
    "factor of the fleet, which depends on its euro classes. The policy changes both: how many "
    "vehicles circulate and which ones."
)
focus_emissions_now = (
    "With the active scenario the emissions of the day change by **{total} kg** ({pct}): "
    "{traffic} kg from the change of the traffic and {fleet} kg from the change of the fleet (an "
    "estimate to validate with the transport group)."
)
chart_inflow_description = "Vehicles entering the area, per hour."
chart_traffic_description = "Vehicles circulating in the area at the same time."
chart_emissions_description = "NO\u2093 emissions of the circulating vehicles, in grams per hour."
chart_series_reading = (
    "Every 5 minutes: the reference line is without the policy, the modified one with the policy "
    "(median of the simulations)."
)
chart_map_reading = (
    "On the map, the value of each zone with the policy, at the time or over the time window "
    "picked."
)
plot_time = "Time"
plot_flow_label = "Inflow"
plot_flow_unit = "veh/h"
plot_flow_map_label = "Flow"
plot_traffic_label = "Traffic"
plot_traffic_unit = "vehicles"
plot_traffic_map_unit = "max vehicles"
plot_emissions_label = "Emissions"
plot_emissions_unit = "NOx gr/h"
plot_emissions_map_unit = "NOx gr/day"
plot_reference = "Reference"
plot_modified = "Modified (median)"

"""English translations."""

# ===========================================================================
# Dashboard
# ===========================================================================
dashboard_title = "Digital Twin Studio - Bologna Mobility"
scenario_current = "CURRENT SCENARIO"
scenario_example = "Sample policy"
scenario_new = "New scenario"

# ===========================================================================
# Model loading and errors
# ===========================================================================
spinner_loading_model = "Loading the model…"
spinner_evaluating = "Computing the scenario…"
error_invalid_parameters = "Invalid parameters: {}"
error_service = (
    "The simulation service is unavailable or returned an error. "
    "Please try again shortly."
)

# ===========================================================================
# Buttons
# ===========================================================================
btn_simulate = "Simulate"
btn_save = "Save scenario"
btn_load = "Load scenario"
btn_download = "Download data"
btn_confirm = "Confirm"
btn_pin = "Pin"
btn_unpin = "Unpin"
btn_pin_help = (
    "Pin the chart, with the filters of this view, to the Comparison: the same chart with other "
    "filters is pinned apart."
)
comparison_pinned = "Pinned charts: {n}, each with the filters of the view it was pinned from."
comparison_unpin_all = "Unpin all"
comparison_change = "Change"
comparison_unchanged = "unchanged"
comparison_at = "at {time}"
comparison_high = "{n} at a high level"
comparison_levels = "{net} at a high level; {up} areas up, {down} down"
comparison_indicators_caption = (
    "Values of each scenario with its policy; the change is from the reference to the "
    "scenario: green for the better, red for the worse."
)
comparison_dimension = "Dimension"
comparison_no_pins = (
    "No pinned charts: use **Pin** beside the charts of the focus pages to compare them here, "
    "with their filters."
)

nav_overview = "Overview"
nav_edit = "Edit scenarios"
nav_transport = "Transport"
nav_emissions = "Emissions"
nav_ethics = "Fragility"
nav_comparison = "Comparison"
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
overview_area = "area"
overview_areas = "areas"
overview_open = "Details"
overview_change_caption = "Change from the scenario without the policy, over the whole day."
overview_ethics_caption = "Statistical areas raised a fragility level by the policy."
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
overview_ethics = "Fragility"
overview_high = "{net} at a high level ({before} \u2192 {after})"
overview_case_help = (
    "Statistical areas where the fragility of the population of the case (MPI) rises by at least "
    "one level with the policy; below, the areas at a high or very high level before \u2192 "
    "after. Residents of the areas raised: {residents}."
)
sidebar_scenario = "Active scenario"
sidebar_unsaved = "New scenario **not saved**."
sidebar_unsimulated = (
    "Parameters **not simulated yet**: press **Simulate** to apply them to every page."
)
sidebar_go_edit = "Go to Edit scenarios"

# ===========================================================================
# Parameter groups
# ===========================================================================
params_policy = "General policy parameters"
params_ticket = "Ticket cost"
params_behavior = "Behavioral parameters"
params_tpm = "LPT interventions"
params_tpm_behavior = "Behavioral parameters on LPT"
params_ethics = "Fragility parameters"

# ===========================================================================
# Parameter labels
# ===========================================================================
params_start_time = "Policy start time (in hh:mm)"
params_end_time = "Policy end time (in hh:mm)"
params_exempted = "Exempted vehicles (% of total)"
params_ticket_cost = "Ticket cost Euro {} (in \u20ac)"
params_acceptable_cost = "Acceptable cost threshold (in \u20ac, median)"
params_propensity_forward = "Propensity to anticipate the trip (in hours, median)"
params_propensity_postpone = "Propensity to postpone the trip (in hours, median)"
params_median_forward = "Median time of anticipating (in hours)"
params_median_postpone = "Median time of postponing (in hours)"
params_pt_frequency = "Frequency variation of LPT (in %)"
params_pt_capillarity = "Capillarity variation of LPT (in %)"
params_pt_cost = "Cost variation of LPT (in %)"
params_pt_time = "Drive-LPT time penalty variation (in %)"
params_behavior_capillarity = "Importance of capillarity of LPT"
params_behavior_frequency = "Importance of frequency of LPT"
params_behavior_cost = "Importance of cost of LPT"
params_behavior_time = "Importance of drive-LPT time penalty"
params_k_scale = "Strength of the policy effect (k)"
params_sensibility = "Sensibility {case}: {indicator}"

# ===========================================================================
# Section headers
# ===========================================================================
header_parameters = "Parameters"
header_inflow = "Inflow"
header_traffic = "Traffic"
header_emissions = "Emissions"
header_indicators = "Indicators"

# ===========================================================================
# Visualization settings
# ===========================================================================
viz_settings = "Visualization settings"
viz_type = "Visualization type"
viz_full_area = "Full Urban Area"
viz_zone_selection = "Zone Selection"
viz_map = "Map"
viz_multi_zone = "Multiple zones"
viz_zones = "Zones"
viz_zones_placeholder = "All zones"
viz_zone = "Zone"
viz_time_interval = "Time interval"
viz_time = "Time"

# ===========================================================================
# Comparison view
# ===========================================================================
scenario_a = "Reference"
scenario_b = "Scenario"

# ===========================================================================
# Download dialog
# ===========================================================================
dialog_download_title = "Download data"
dialog_download_progress = "Downloading {}..."
dialog_download_include_ref = "Include reference data"
dialog_download_include_mod = "Include modified data"
dialog_download_include_zones = "Include zone details"

# ===========================================================================
# Save dialog
# ===========================================================================
dialog_save_title = "Save scenario"
dialog_save_name = "Scenario name"
dialog_save_error_empty = "**Error:** Please select a name for saving."
dialog_save_error_reserved = "**Error:** The name is reserved: choose another name!"
dialog_save_error_exists = "**Error:** The name is already used: choose another name!"
dialog_load_title = "Load scenario"
dialog_load_warning = "**Warning!** Any parameter changes will be lost."
dialog_load_name = "Scenario name"
dialog_load_placeholder = "No scenario available"

# ===========================================================================
# Load dialog
# ===========================================================================

# ===========================================================================
# KPI categories
# ===========================================================================
kpi_flow_category = "Flow (vehicles/day entering the ZOI)"
kpi_traffic_category = "Traffic (max vehicles circulating)"
kpi_modal_category = "Modal shift (vehicles/day)"
kpi_emissions_category = "Emissions (Nox gr/day)"
kpi_revenue_category = "Revenue"

# ===========================================================================
# KPI labels
# ===========================================================================
kpi_flow_base = "Reference flow"
kpi_flow_modified = "Modified flow"
kpi_flow_difference = "Flow difference"
kpi_flow_shifted = "Time-shifted flow"
kpi_traffic_base = "Reference traffic"
kpi_traffic_modified = "Modified traffic"
kpi_traffic_difference = "Traffic difference"
kpi_modal_shifted = "Flow shifted to LPT"
kpi_emissions_base = "Reference emissions"
kpi_emissions_modified = "Modified emissions"
kpi_emissions_difference = "Emissions difference"
kpi_revenue_paying = "Paying vehicles (vehicles/day)"
kpi_revenue_avg_cost = "Average cost per vehicle (\u20ac/day)"
kpi_revenue_collected = "Collected fees (\u20ac/day)"

# ===========================================================================
# Ethical visualization
# ===========================================================================

ethical_case_elderly = "Elderly"
ethical_case_minors = "Families with minors"
ethical_case_income = "Income"
ethical_indicator_care_load = "care load"
ethical_indicator_care_difficulty = "care difficulty"
ethical_indicator_care_time = "daily care"
ethical_indicator_care_on_their_own = "care on their own"
ethical_indicator_struggle = "economic struggle"
ethical_indicator_last_year = "worse than last year"
ethical_indicator_at_least_one_difficulty = "at least one difficulty"
ethical_gender_total = "Aggregated"
ethical_gender_female = "Female"
ethical_gender_male = "Male"
ethical_citizenship_total = "Aggregated"
ethical_citizenship_italiani = "Italians"
ethical_citizenship_stranieri = "Foreigners"
ethical_delta_mpi_header = "\u0394MPI {case} \u2014 {slice} ({year})"
ethical_delta_mpi_label = "\u0394MPI {case}"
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
focus_ethics_intro = (
    "Who is most exposed to the effects of the policy. For each case, the multidimensional "
    "fragility index (MPI) of each statistical area is computed without and with the policy and "
    "placed in five levels, from very low to very high. The levels are relative to the areas of "
    "Bologna without the policy and do not change with the scenario: an area raised a level is "
    "more fragile because of the policy."
)
ethics_case_description_elderly = (
    "**Elderly.** The fragility of elderly people and of those who care for them. The policy "
    "weighs on the trips for their care, and so on the time given to care. The index combines "
    "data per area (the fragility indices of the Municipality of Bologna and the users of social "
    "services) and the care load perceived in a survey, by gender; citizenship is not available "
    "for this case."
)
ethics_case_description_minors = (
    "**Families with minors.** The fragility of the families with children under age. The time "
    "window of the policy overlaps the times of care, e.g. taking children around: the trips "
    "cost more or have to move. The index combines data per area (family structure, single "
    "parents, minors followed by social services, fragility indices of the Municipality) and the "
    "care load perceived in a survey, by gender and, for single parents, by citizenship."
)
ethics_case_description_income = (
    "**Income.** Economic fragility. The policy weighs with the cost of the ticket, against the "
    "spending each group's income can bear, net of the exempt families. The index combines data "
    "per area (median income by gender and citizenship, fragility indices of the Municipality) "
    "and the economic difficulties perceived in a survey, by gender."
)
chart_fragility_levels_description = (
    "Each statistical area at its fragility level with the policy; the table compares the level "
    "without and with the policy."
)
chart_fragility_groups_description = (
    "How much the index changes (\u0394MPI) for each group of the population of the case: which "
    "groups are hit the most."
)
chart_fragility_delta_description = (
    "How much the index changes (\u0394MPI) in each traffic zone, from the statistical areas it "
    "is made of, and its distribution: where the policy weighs the most."
)
ethics_case = "Case"
ethics_axis_gender = "Gender"
ethics_axis_citizenship = "Citizenship"
ethics_not_carried_gender = "Gender not available for this case."
ethics_not_carried_citizenship = "Citizenship not available for this case."
ethics_reference = "{areas} statistical areas, data {year}."
ethical_fragility_level_0 = "Very low"
ethical_fragility_level_1 = "Low"
ethical_fragility_level_2 = "Medium"
ethical_fragility_level_3 = "High"
ethical_fragility_level_4 = "Very high"
ethics_where = "Fragility level by statistical area"
ethics_where_help = (
    "The areas raised a level have the color of the level reached. Click an area on the map or "
    "a cell of its row in the table to mark it on both and see its groups; **Clear** or a double "
    "click on the map clears it."
)
ethics_counts = (
    "**{raised}** areas raised a level ({residents} residents) \u00b7 areas in the high or very "
    "high level: {before} \u2192 {after}"
)
ethics_raised_only = "Only the areas raised a level"
ethics_unchanged = "No change"
ethics_level_reached = "Level reached"
ethics_level_after = "Level with the policy"
ethics_col_area = "Statistical area"
ethics_col_area_code = "Area code"
ethics_col_group = "Group"
ethics_col_before = "Without policy"
ethics_col_after = "With policy"
ethics_col_transition = "Level"
ethics_col_delta = "\u0394MPI"
ethics_col_residents = "Residents"
ethics_selected = "**{area}**: {transition}, \u0394MPI {delta}, {residents} residents"
ethics_clear_area = "Clear"
ethics_no_raised = "No area is raised a level for this group."
ethics_zones_count = "Number of zones"
ethics_groups = "Population groups"
ethics_groups_help = (
    "Mean over the statistical areas weighted by the residents of each group, or the area clicked "
    "on the map; in brackets the residents of the group."
)
ethics_groups_city = (
    "Mean of the city. Click an area on the map or in the table to see the groups in that area."
)
ethics_groups_area = "**Clear**, above the table, to go back to the mean of the city."
ethics_groups_caption = (
    "The travel choice rules are the same for every group: the differences come from each group's "
    "indicators, not from different behaviors."
)
ethics_group_all = "Whole population"

# ===========================================================================
# Plot labels (used in view.py)
# ===========================================================================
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

# ===========================================================================
# Plot legend (used in plot.py)
# ===========================================================================
plot_reference = "Reference"
plot_modified = "Modified (median)"
plot_zone_code = "Zone code"

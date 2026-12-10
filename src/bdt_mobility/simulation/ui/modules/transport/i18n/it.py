"""Italian texts of the transport module: Transport and Emissions pages, visualization settings,
charts, tiles."""

comparison_at = "alle {time}"
nav_transport = "Trasporti"
nav_emissions = "Emissioni"
overview_inflow_help = (
    "Veicoli che entrano ogni giorno nell'area della policy, con la policy rispetto a senza. "
    "Calano i viaggi che passano al trasporto pubblico ({mode}) e quelli a cui si rinuncia "
    "({lost}); chi sposta l'orario ({time}) entra comunque."
)
overview_traffic_help = (
    "Numero massimo di veicoli in circolazione nello stesso momento nell'area durante la "
    "giornata, con la policy rispetto a senza."
)
overview_mode_shift_help = (
    "Viaggi al giorno che con la policy passano dall'auto al trasporto pubblico; sotto, la loro "
    "quota sugli ingressi senza policy."
)
overview_change_caption = "Variazione rispetto allo scenario senza policy, sull'intera giornata."
overview_transport = "Trasporti"
overview_inflow = "Ingressi"
overview_traffic = "Picco di traffico"
overview_mode_shift = "Verso il trasporto pubblico"
overview_share_of_inflow = "{share}% degli ingressi al giorno"
overview_unit_vehicles_day = "al giorno"
overview_unit_vehicles = "veicoli"
overview_emissions = "Emissioni"
overview_nox_day = "NO\u2093 al giorno"
overview_nox_day_help = (
    "Emissioni di NO\u2093 dei veicoli in circolazione nell'area sull'intera giornata, con la "
    "policy rispetto a senza. Zone con emissioni in calo: {down} su {zones}."
)
overview_nox_peak_at = "alle {after} (prima {before})"
overview_fleet = "Effetto del parco veicoli"
overview_fleet_share = "{share}% della variazione"
overview_fleet_help = (
    "Quanta parte della variazione delle emissioni viene da un parco veicoli pi\u00f9 pulito, e "
    "non dal minor traffico. Le emissioni sono traffico \u00d7 fattore medio del parco in "
    "circolazione (dalle classi Euro, che la policy cambia): la variazione si divide in meno "
    "veicoli ({traffic} kg) e parco pi\u00f9 pulito ({fleet} kg); il fattore medio cambia del "
    "{factor}%{window}. Prova da validare con il gruppo trasporti."
)
overview_fleet_window = " tra le {start} e le {end}"
overview_nox_peak_help = (
    "Massimo delle emissioni in 5 minuti nella giornata e la sua ora, con e senza la policy."
)
overview_nox_peak = "Picco di NO\u2093"
overview_unit_kg_day = "kg al giorno"
header_inflow = "Veicoli in ingresso"
header_traffic = "Traffico"
header_emissions = "Emissioni"
viz_settings = "Impostazioni di visualizzazione"
viz_type = "Tipo di visualizzazione"
viz_full_area = "Intera Area Urbana"
viz_zone_selection = "Selezione Zone"
viz_map = "Mappa"
viz_multi_zone = "Zone multiple"
viz_zones = "Zone"
viz_zones_placeholder = "Tutte le zone"
viz_time_interval = "Intervallo"
viz_time = "Orario"
dialog_download_include_ref = "Includere dati di riferimento"
dialog_download_include_mod = "Includere dati modificati"
dialog_download_include_zones = "Includere dettagli zone"
focus_transport_intro = (
    "Quanti veicoli entrano nell'area della policy e quanti vi circolano lungo la giornata, "
    "senza e con la policy. Dalle impostazioni di visualizzazione si sceglie l'intera area, "
    "alcune zone, oppure una mappa delle zone a un'ora o in una fascia oraria."
)
focus_transport_now = (
    "Con lo scenario attivo gli ingressi del giorno cambiano di **{inflow}** veicoli ({pct}): "
    "{mode} viaggi passano al trasporto pubblico, a {lost} si rinuncia e {time} cambiano orario "
    "ma entrano comunque. Il picco di traffico cambia di **{traffic}** veicoli."
)
focus_emissions_intro = (
    "Le emissioni di NO\u2093 dei veicoli in circolazione, calcolate dal traffico e dal fattore "
    "medio di emissione del parco veicoli, che dipende dalle classi Euro. La policy cambia "
    "entrambi: quanti veicoli circolano e quali."
)
focus_emissions_now = (
    "Con lo scenario attivo le emissioni del giorno cambiano di **{total} kg** ({pct}): "
    "{traffic} kg dal cambio del traffico e {fleet} kg dal cambio del parco veicoli (una stima "
    "da validare con il gruppo trasporti)."
)
chart_inflow_description = "Veicoli che entrano nell'area, all'ora."
chart_traffic_description = "Veicoli in circolazione nell'area nello stesso momento."
chart_emissions_description = (
    "Emissioni di NO\u2093 dei veicoli in circolazione, in grammi all'ora."
)
chart_series_reading = (
    "Ogni 5 minuti: la linea di riferimento \u00e8 senza la policy, quella modificata con la "
    "policy (mediana delle simulazioni)."
)
chart_map_reading = (
    "Sulla mappa, il valore di ogni zona con la policy, all'ora o nella fascia oraria scelta."
)
plot_time = "Ora"
plot_flow_label = "Flusso in ingresso"
plot_flow_unit = "veicoli/ora"
plot_flow_map_label = "Flusso"
plot_traffic_label = "Traffico"
plot_traffic_unit = "veicoli circolanti"
plot_traffic_map_unit = "max veicoli circolanti"
plot_emissions_label = "Emissioni"
plot_emissions_unit = "NOx gr/ora"
plot_emissions_map_unit = "NOx gr/giorno"
plot_reference = "Riferimento"
plot_modified = "Modificata (mediana)"

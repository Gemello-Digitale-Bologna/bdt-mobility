"""Italian translations (default language) — dashboard and API labels."""

# ===========================================================================
# Dashboard
# ===========================================================================
dashboard_title = "Digital Twin Studio - Mobilità Bologna"
scenario_current = "SCENARIO ATTUALE"
scenario_example = "Politica di esempio"
scenario_new = "Nuovo scenario"

# ===========================================================================
# Model loading and errors
# ===========================================================================
spinner_loading_model = "Caricamento del modello…"
spinner_evaluating = "Calcolo dello scenario…"
error_invalid_parameters = "Parametri non validi: {}"
error_service = (
    "Il servizio di simulazione non è disponibile o ha restituito un errore. "
    "Riprova tra poco."
)

# ===========================================================================
# Buttons
# ===========================================================================
btn_simulate = "Simula"
btn_save = "Salva scenario"
btn_load = "Carica scenario"
btn_download = "Scarica dati"
btn_confirm = "Conferma"
btn_pin = "Fissa"
btn_unpin = "Togli"
btn_pin_help = (
    "Fissa il grafico, con i filtri di questa vista, nel Confronto: lo stesso grafico con altri "
    "filtri si fissa a parte."
)
comparison_pinned = (
    "Grafici fissati: {n}, ciascuno con i filtri della vista da cui \u00e8 stato fissato."
)
comparison_unpin_all = "Togli tutti"
comparison_change = "Variazione"
comparison_unchanged = "invariato"
comparison_at = "alle {time}"
comparison_high = "{n} in livello alto"
comparison_levels = "{net} in livello alto; {up} aree salgono, {down} scendono"
comparison_indicators_caption = (
    "Valori di ciascuno scenario con la sua policy; la variazione è dal riferimento allo "
    "scenario: in verde se migliora, in rosso se peggiora."
)
comparison_dimension = "Dimensione"
comparison_no_pins = (
    "Nessun grafico fissato: usa **Fissa** accanto ai grafici delle pagine di dettaglio per "
    "confrontarli qui, con i loro filtri."
)

nav_overview = "Panoramica"
nav_edit = "Modifica scenari"
nav_transport = "Trasporti"
nav_emissions = "Emissioni"
nav_ethics = "Fragilità"
nav_comparison = "Confronto"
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
overview_area = "area"
overview_areas = "aree"
overview_open = "Dettaglio"
overview_change_caption = "Variazione rispetto allo scenario senza policy, sull'intera giornata."
overview_ethics_caption = "Aree statistiche che salgono di livello di fragilit\u00e0 con la policy."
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
overview_ethics = "Fragilità"
overview_high = "{net} in livello alto ({before} \u2192 {after})"
overview_case_help = (
    "Aree statistiche in cui la fragilit\u00e0 della popolazione del caso (MPI) sale di almeno "
    "un livello con la policy; sotto, le aree a livello alto o molto alto prima \u2192 dopo. "
    "Residenti nelle aree che salgono: {residents}."
)
sidebar_scenario = "Scenario attivo"
sidebar_unsaved = "Nuovo scenario **non salvato**."
sidebar_unsimulated = (
    "Parametri **non ancora simulati**: premi **Simula** per applicarli a tutte le pagine."
)
sidebar_go_edit = "Vai a Modifica scenari"

# ===========================================================================
# Parameter groups
# ===========================================================================
params_policy = "Parametri generali regolamento"
params_ticket = "Costo ticket"
params_behavior = "Parametri comportamentali"
params_tpm = "Interventi su TPM"
params_tpm_behavior = "Parametri comportamentali / TPM"
params_ethics = "Parametri di fragilità"

# ===========================================================================
# Parameter labels
# ===========================================================================
params_start_time = "Ora inizio della policy (in hh:mm)"
params_end_time = "Ora termine della policy (in hh:mm)"
params_exempted = "Veicoli esonerati dalla policy (in % sul totale)"
params_ticket_cost = "Costo ingresso Euro {} (in \u20ac)"
params_acceptable_cost = "Soglia di costo accettabile (in \u20ac, mediano)"
params_propensity_forward = "Disponibilit\u00e0 anticipo viaggio (in ore, mediano)"
params_propensity_postpone = "Disponibilit\u00e0 posticipo viaggio (in ore, mediano)"
params_median_forward = "Tempo mediano di anticipo (in ore)"
params_median_postpone = "Tempo mediano mediano posticipo (in ore)"
params_pt_frequency = "Modifica % della frequenza del TPM"
params_pt_capillarity = "Modifica % della capillarit\u00e0 del TPM"
params_pt_cost = "Modifica % della tariffa del TPM"
params_pt_time = "Modifica % della differenza temporale auto-TPM"
params_behavior_capillarity = "Livello di importanza della capillat\u00e0 del TPM"
params_behavior_frequency = "Livello di importanza della frequenza del TPM"
params_behavior_cost = "Livello di importanza del costo del TPM"
params_behavior_time = "Livello di importanza della differenza temporale auto-TPM"
params_k_scale = "Intensit\u00e0 dell'effetto della policy (k)"
params_sensibility = "Sensibilit\u00e0 {case}: {indicator}"

# ===========================================================================
# Section headers
# ===========================================================================
header_parameters = "Parametri"
header_inflow = "Veicoli in ingresso"
header_traffic = "Traffico"
header_emissions = "Emissioni"
header_indicators = "Indicatori"

# ===========================================================================
# Visualization settings
# ===========================================================================
viz_settings = "Impostazioni di visualizzazione"
viz_type = "Tipo di visualizzazione"
viz_full_area = "Intera Area Urbana"
viz_zone_selection = "Selezione Zone"
viz_map = "Mappa"
viz_multi_zone = "Zone multiple"
viz_zones = "Zone"
viz_zones_placeholder = "Tutte le zone"
viz_zone = "Zona"
viz_time_interval = "Intervallo"
viz_time = "Orario"

# ===========================================================================
# Comparison view
# ===========================================================================
scenario_a = "Riferimento"
scenario_b = "Scenario"

# ===========================================================================
# Download dialog
# ===========================================================================
dialog_download_title = "Scaricamento dati"
dialog_download_progress = "Scaricamento {}..."
dialog_download_include_ref = "Includere dati di riferimento"
dialog_download_include_mod = "Includere dati modificati"
dialog_download_include_zones = "Includere dettagli zone"

# ===========================================================================
# Save dialog
# ===========================================================================
dialog_save_title = "Salvataggio scenario"
dialog_save_name = "Nome dello scenario"
dialog_save_error_empty = "**Errore:** Selezionare un nome per il salvataggio."
dialog_save_error_reserved = (
    "**Errore:** Il nome utilzzato \u00e8 riservato: scegliere un altro nome!"
)
dialog_save_error_exists = (
    "**Errore:** Il nome \u00e8 gi\u00e0 stato utilizzato: scegliere un altro nome!"
)
dialog_load_title = "Caricamento scenario"
dialog_load_warning = "**Attenzione!** Eventuali modifiche ai parametri andranno perse."
dialog_load_name = "Nome dello scenario"
dialog_load_placeholder = "Nessuno scenario disponibile"

# ===========================================================================
# Load dialog
# ===========================================================================

# ===========================================================================
# KPI categories
# ===========================================================================
kpi_flow_category = "Flusso (veicoli/giorno in ingresso nella ZOI)"
kpi_traffic_category = "Traffico (nr. massimo veicoli circolanti)"
kpi_modal_category = "Cambio modale (veicoli/giorno)"
kpi_emissions_category = "Emissioni (Nox gr/giorno)"
kpi_revenue_category = "Entrate"

# ===========================================================================
# KPI labels
# ===========================================================================
kpi_flow_base = "Flusso riferimento"
kpi_flow_modified = "Flusso modificato"
kpi_flow_difference = "Differenza flusso"
kpi_flow_shifted = "Flusso anticipato/posticipato"
kpi_traffic_base = "Traffico di riferimento"
kpi_traffic_modified = "Traffico modificato"
kpi_traffic_difference = "Differenza traffico"
kpi_modal_shifted = "Flusso trasferito su TPM"
kpi_emissions_base = "Emissioni di riferimento"
kpi_emissions_modified = "Emissioni modificate"
kpi_emissions_difference = "Differenza in emissioni"
kpi_revenue_paying = "Veicoli paganti (veicoli/giorno)"
kpi_revenue_avg_cost = "Costo medio per veicolo (\u20ac/giorno)"
kpi_revenue_collected = "Pagamenti collezionati (\u20ac/giorno)"

# ===========================================================================
# Ethical visualization
# ===========================================================================

ethical_case_elderly = "Anziani"
ethical_case_minors = "Famiglie con minori"
ethical_case_income = "Reddito"
ethical_indicator_care_load = "carico di cura"
ethical_indicator_care_difficulty = "difficolt\u00e0 della cura"
ethical_indicator_care_time = "cura quotidiana"
ethical_indicator_care_on_their_own = "cura da soli"
ethical_indicator_struggle = "difficolt\u00e0 economica"
ethical_indicator_last_year = "peggioramento nell'ultimo anno"
ethical_indicator_at_least_one_difficulty = "almeno una difficolt\u00e0"
ethical_gender_total = "Aggregato"
ethical_gender_female = "Femminile"
ethical_gender_male = "Maschile"
ethical_citizenship_total = "Aggregato"
ethical_citizenship_italiani = "Italiani"
ethical_citizenship_stranieri = "Stranieri"
ethical_delta_mpi_header = "\u0394MPI {case} \u2014 {slice} ({year})"
ethical_delta_mpi_label = "\u0394MPI {case}"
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
focus_ethics_intro = (
    "Chi \u00e8 pi\u00f9 esposto agli effetti della policy. Per ogni caso, l'indice di "
    "fragilit\u00e0 multidimensionale (MPI) di ogni area statistica \u00e8 calcolato senza e con "
    "la policy e collocato in cinque livelli, da molto bassa a molto alta. I livelli sono "
    "relativi alle aree di Bologna senza policy e non cambiano con lo scenario: un'area che sale "
    "di livello \u00e8 pi\u00f9 fragile per effetto della policy."
)
ethics_case_description_elderly = (
    "**Anziani.** La fragilit\u00e0 delle persone anziane e di chi se ne prende cura. La policy "
    "pesa sugli spostamenti per l'assistenza, e quindi sul tempo dedicato alla cura. L'indice "
    "combina dati per area (gli indici di fragilit\u00e0 del Comune di Bologna e gli utenti dei "
    "servizi sociali) e la percezione del carico di cura raccolta da un'indagine, per genere; "
    "per questo caso la cittadinanza non \u00e8 disponibile."
)
ethics_case_description_minors = (
    "**Famiglie con minori.** La fragilit\u00e0 delle famiglie con figli minori. La fascia "
    "oraria della policy si sovrappone agli orari della cura, per esempio gli accompagnamenti: "
    "gli spostamenti costano di pi\u00f9 o vanno spostati. L'indice combina dati per area "
    "(struttura delle famiglie, genitori soli, minori seguiti dai servizi sociali, indici di "
    "fragilit\u00e0 del Comune) e la percezione del carico di cura raccolta da un'indagine, per "
    "genere e, per i genitori soli, per cittadinanza."
)
ethics_case_description_income = (
    "**Reddito.** La fragilit\u00e0 economica. La policy pesa con il costo del ticket, "
    "confrontato con la spesa sostenibile per il reddito di ciascun gruppo, al netto delle "
    "famiglie esenti. L'indice combina dati per area (reddito mediano per genere e cittadinanza, "
    "indici di fragilit\u00e0 del Comune) e la percezione delle difficolt\u00e0 economiche "
    "raccolta da un'indagine, per genere."
)
chart_fragility_levels_description = (
    "Ogni area statistica nel suo livello di fragilit\u00e0 con la policy; la tabella mette a "
    "confronto il livello senza e con la policy."
)
chart_fragility_groups_description = (
    "Di quanto cambia l'indice (\u0394MPI) per ciascun gruppo della popolazione del caso: quali "
    "gruppi sono pi\u00f9 colpiti."
)
chart_fragility_delta_description = (
    "Di quanto cambia l'indice (\u0394MPI) in ogni zona di traffico, dalle aree statistiche che "
    "la compongono, e la sua distribuzione: dove la policy pesa di pi\u00f9."
)
ethics_case = "Caso"
ethics_axis_gender = "Genere"
ethics_axis_citizenship = "Cittadinanza"
ethics_not_carried_gender = "Genere non disponibile per questo caso."
ethics_not_carried_citizenship = "Cittadinanza non disponibile per questo caso."
ethics_reference = "{areas} aree statistiche, dati {year}."
ethical_fragility_level_0 = "Molto bassa"
ethical_fragility_level_1 = "Bassa"
ethical_fragility_level_2 = "Media"
ethical_fragility_level_3 = "Alta"
ethical_fragility_level_4 = "Molto alta"
ethics_where = "Livello di fragilit\u00e0 per area statistica"
ethics_where_help = (
    "Le aree che salgono di livello hanno il colore del livello raggiunto. Clicca un'area sulla "
    "mappa o una cella della sua riga nella tabella per evidenziarla in entrambe e vederne i "
    "gruppi; **Togli** o un doppio clic sulla mappa tolgono la selezione."
)
ethics_counts = (
    "**{raised}** aree salgono di livello ({residents} residenti) \u00b7 aree in livello alto o "
    "molto alto: {before} \u2192 {after}"
)
ethics_raised_only = "Solo le aree che salgono di livello"
ethics_unchanged = "Nessun passaggio"
ethics_level_reached = "Livello raggiunto"
ethics_level_after = "Livello con la policy"
ethics_col_area = "Area statistica"
ethics_col_area_code = "Codice area"
ethics_col_group = "Gruppo"
ethics_col_before = "Senza policy"
ethics_col_after = "Con policy"
ethics_col_transition = "Livello"
ethics_col_delta = "\u0394MPI"
ethics_col_residents = "Residenti"
ethics_selected = "**{area}**: {transition}, \u0394MPI {delta}, {residents} residenti"
ethics_clear_area = "Togli"
ethics_no_raised = "Nessuna area sale di livello per questo gruppo."
ethics_zones_count = "Numero di zone"
ethics_groups = "Gruppi della popolazione"
ethics_groups_help = (
    "Media sulle aree statistiche pesata sui residenti di ciascun gruppo, oppure l'area cliccata "
    "sulla mappa; tra parentesi i residenti del gruppo."
)
ethics_groups_city = (
    "Media della citt\u00e0. Clicca un'area sulla mappa o nella tabella per vedere i gruppi in "
    "quell'area."
)
ethics_groups_area = "**Togli**, sopra la tabella, per tornare alla media della citt\u00e0."
ethics_groups_caption = (
    "Le regole di scelta del viaggio sono le stesse per tutti i gruppi: le differenze vengono "
    "dagli indicatori di ciascun gruppo, non da comportamenti diversi."
)
ethics_group_all = "Tutta la popolazione"

# ===========================================================================
# Plot labels (used in view.py)
# ===========================================================================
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

# ===========================================================================
# Plot legend (used in plot.py)
# ===========================================================================
plot_reference = "Riferimento"
plot_modified = "Modificata (mediana)"
plot_zone_code = "Codice zona"

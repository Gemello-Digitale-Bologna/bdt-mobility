# Refactoring del modello etico

Cosa è cambiato rispetto a `main` nel branch `feat/ethical-model-update`, perché, e dove è finito
il codice. I concetti (indicatore, indicatore normalizzato, asse, gruppo, colonna, caso, effetto) e
le formule sono in [EthicalModel.md](EthicalModel.md).

## Perché

- **Pesi e provenienza poco visibili.** I pesi MPI, di vulnerabilità e di sensibilità erano
  sparsi in `extraction/parameters.py` (dict e DataFrame) e scritti su parquet dallo step_01.
  Da ogni indicatore non si risaliva al suo peso e alla sua fonte.
- **Input legacy.** Lo step_09 ricomponeva i parziali (step_03..08) nelle vecchie tabelle
  `df_{category}_indicators_{gender}` per il modello.
- **Una classe per tutto.** `EthicalModel` sceglieva caso e genere con `Config.case_id` e
  `gender`, dentro un `EthicalModelBundle` per genere.
- **Pesi non modificabili.** Venivano letti dentro `compute` come `ConstIndex`, quindi uno
  scenario non poteva sovrascriverli.
- **Nessuna cittadinanza.** Il reddito era `rmpe_fam`, e le famiglie monogenitoriali non erano
  disaggregate per cittadinanza.
- **Root pesante.** `MobilityModel` esponeva 36 campi `ethical_{case}_{gender}_*`, uno per
  combinazione.
- **Elaborazione dei dati nel modello.** Il modello ricomponeva e trasformava i dati (tassi,
  pivot, aggregazione della survey) prima di calcolare, mentre nel trasporto l'estrazione produce
  dati già pronti e la root si limita a leggerli.

## Cosa è cambiato

| Tema | Prima | Ora | Motivo |
| --- | --- | --- | --- |
| Estrazione | step_09 scriveva le tabelle legacy; step_01 scriveva survey e tabelle dei pesi | step_09 rimosso; gli step scrivono gli **indicatori** non normalizzati, una colonna per gruppo col nome dell'indicatore: step_01 aggiunge `survey_indicators` (percepiti già aggregati), step_05 passa al formato wide, step_06 rinomina le colonne e toglie i genitori soli 18y (ora dallo step_08), step_07 aggiunge `median_income_by_area`, step_08 aggiunge `single_parents_18y_*`; il totale dei genitori soli (step_06, step_08) è la media di madri e padri | come nel trasporto: l'estrazione produce i dati, il modello li legge senza rielaborarli |
| Indicatori, casi e pesi | parquet e dict in `parameters.py` | `model/utils/indicators.py` modella indicatori e casi: `StructuralIndicator` / `PerceivedIndicator` (nome, fonte, pesi, assi e direzione in una riga) e `Case` (indicatori, categoria della survey, pesi come Index `mpi_weights`, `vulnerability_weights`, `sensibility_weights`); `model/cases.py` li dichiara: `ELDERLY`, `MINORS`, `INCOME` in `CASES`, con `TICKET_INCOME` e `TICKET_EXEMPT` letti dall'effetto del ticket | provenienza e peso leggibili insieme; la regola strutturali/percepiti è imposta dai tipi |
| Lettura dei dati | `CaseLoader` + `INDEX_SCHEMAS` | `model/utils/data_loader.py`: `load_indicators(caso)` legge soltanto: le colonne di ogni indicatore dal suo `source`, quelle dei percepiti dalla riga del caso in `survey_indicators` e i residenti; un valore strutturale mancante è la media della colonna nell'anno pesata per i residenti del gruppo (prima 0); `MobilityModel.default_config` lo chiama per ogni caso e mette i DataFrame in `Config`, come le letture del trasporto | nessuna fase di caricamento a parte: `source` dice da dove viene ogni colonna |
| Normalizzazione | fissa in `core/normalization.py`, applicata ai DataFrame | `model/utils/normalization.py`: una tecnica è `tecnica(data, indicatore, anno) -> Scale(base, centro, ampiezza, reciproca)`, stimata sui dati del caso di tutti gli anni; `centro` e `ampiezza` sono un valore unico o uno per gruppo (array `POPULATION_SHAPE`). Tecniche (funzioni), per gli strutturali: `reference_range` (default; centro = media della colonna totale nell'anno simulato (2023) pesata per residenti, ampiezza = max − min di tutte le colonne dell'indicatore nello stesso anno, uguale per ogni gruppo), `column_min_max` (centro e ampiezza calcolati allo stesso modo ma per colonna, cioè per gruppo), `ratio` (`100 · x / centro`, reciproca sugli inversi: `100 · centro / x`); i percepiti usano sempre `as_is` (valore invariato). [H.1] `NormalizationModel` trasforma le `Scale` del caso in costanti su (asse degli indicatori, gruppi) e calcola nel grafo `base ± 100 · (x − centro) / ampiezza`: `-` per gli inversi, `1 / x` per le scale reciproche, `base` se l'ampiezza è 0. Ogni modello di caso costruisce il suo `NormalizationModel` con la tecnica del `Config` (`normalization`, default `reference_range`) | una tecnica è una funzione passata in configurazione; gli indicatori restano sovrascrivibili e vengono normalizzati di nuovo (scenari what-if) |
| Modello | `EthicalModel` unico + bundle per genere | `EthicalModel` che compone `CareEthicalModel` (elderly, minors) e `TicketBurdenEthicalModel` (income), con sotto-modelli cdt nell'ordine in cui girano: [H.1] `NormalizationModel`, [H.2] `CareTimeEffectModel` / `TicketBurdenEffectModel`, [H.3] `VulnerabilityModel`, [H.4] `MpiModel`, [H.5] `ProjectionModel`; un file per fase in `model/submodels/`; i risultati dei sotto-modelli nell'`Expose` del modello di caso (`normalized_indicators`, `effect`, `vulnerability`, `baseline_mpi`, `area_delta_mpi`, …), `delta_mpi` e `covered` negli `Outputs` | stile del modello di trasporto; ogni pezzo espone input e output riusabili (es. integrazione con il trasporto) |
| Assi | solo genere, gestito dal bundle | assi di gruppo CDT `GENDER_AXIS`, `CITIZENSHIP_AXIS` in `model/axis.py` (`POPULATION_AXES`), posizioni negli `IntEnum` `Gender` e `Citizenship` di `POPULATION` (`TOTAL = 0` = totale); un indicatore dichiara in `Indicator.axes` su quali è misurato e sugli altri ha lo stesso valore per ogni gruppo (`group_array` lo ripete). Ogni caso ha un proprio asse degli indicatori, `Case.axis`, con etichette `Case.labels` (i nomi dei suoi indicatori, nell'ordine del caso) | una sola catena di sotto-modelli invece di una per slice; il broadcasting di CDT sostituisce i cicli |
| Input e output dei modelli | `dict` di Index per indicatore, `Expose` con le parti per area | Index: gli indicatori di un caso (`indicators`, prima della normalizzazione) e quelli normalizzati (`normalized_indicators`) sono un Index su (area, `Case.axis`, genere, cittadinanza), i pesi (`mpi_weights`, `vulnerability_weights`, `sensibility_weights`) un Index su `Case.axis`, effetto e vulnerabilità `AreaGroupIndex`; le somme pesate (MPI, punteggio di vulnerabilità) sono `.sum(axis=caso.axis)`; gli indicatori sono un input della root (`ethical_indicators`), sovrascrivibile per scenari what-if | si legge come un modello |
| Indici tipizzati | `Index` generici | ogni indice dichiara i suoi assi; `AreaGroupIndex` e `ZoneInGroupIndex` in `model/axis.py` ricavano gli assi da `POPULATION_AXES`; un broadcast sbagliato dà `ValueError` alla costruzione | errori di forma visibili subito; un asse di gruppo nuovo non cambia le classi |
| Finestre di cura | tupla Python iterata nel grafo | `CARE_WINDOW_AXIS`, `i_e_care_start` / `i_e_care_end` (`CareWindowIndex`); la sovrapposizione è una `.sum(axis=CARE_WINDOW_AXIS)` | parametri sovrascrivibili, nessun ciclo |
| Pesi e parametri | costanti | in `config_vars.ethical_params`, Inputs della root come `policy_params`: `i_e_{mpi,vulnerability,sensibility}_weights_{caso}` (gli Index del caso, `Case.mpi_weights`, …), `i_e_k_scale`, `i_e_care_start`, `i_e_care_end`; i modelli di caso usano i nomi `i_p_*`, `i_b_*`, `i_e_*` del trasporto | modificabili da scenario, in futuro dalla UI |
| Proiezione su zone | un nodo per zona (`project_index_map`) | sotto-modello [H.5] `ProjectionModel` con la matrice zone × aree (`submodels/projection.py`), una media pesata su quota d'area · residenti del gruppo (sul totale come la fragilità per zona del legacy) | meno nodi nel grafo; la proiezione è un passo del modello come gli altri |
| Root | 36 campi esposti, un bundle per caso | `Config.ethical_data` e `Config.ethical_crosswalk`, `Inputs.ethical_indicators` per caso, `EthicalModel` in `compute` con i tre modelli di caso, `Expose.ethical_delta_mpi` per caso, `m.ethical.expose.<caso>`; tutto solo con `enable_ethics` | il campo resta vuoto senza etica (cdt non accetta `None` in `Expose`) |
| Grafici | `ethics/model/viz/` | `simulation/plot.py` (`plot_mpi_map`), `simulation/view.py` (`plot_ethical_delta`) | come per il trasporto, la visualizzazione sta in `simulation` |
| Dashboard | selettori caso e genere | un selettore per asse di `POPULATION_AXES`; gli assi che il caso non ha restano al totale | cittadinanza selezionabile |
| Lettura dei risultati | indici per slice | `result.labeled(indice).sel(gender=Gender.FEMALE, ...)` di CDT, per nome d'asse e posizione (membro dell'enum); `delta_mpi_map(result, delta_mpi, covered, zone, **gruppo)` per la mappa | CDT restituisce gli assi in ordine alfabetico: mai indicizzare per posizione |

## Dove sono finite le cose

Percorsi relativi a `src/bdt_mobility/modules/ethics/`.

| Su `main` | Ora |
| --- | --- |
| `extraction/parameters.py`: `fragilities["temporal"]` | `MIN_YEAR`, `MAX_YEAR` nello stesso file |
| `parameters.py`: `mpi_weights`, `vulnerability_df`, `sensibility_df`, `by_category` | campi `mpi_weight`, `vulnerability`, `sensibility` di `Indicator` e `Case.survey_category` in `model/utils/indicators.py`, valori in `model/cases.py` |
| `parameters.py`: `directions` | `Indicator.inverse` |
| `parameters.py`: `SCHOOL_SLOTS` | `model/config_vars.py`: `i_e_care_start`, `i_e_care_end` (`CARE_WINDOW_AXIS`) |
| `parameters.py`: `gender_pay_gap`, `male_factor` | rimossi: il reddito per genere viene dai redditi reali |
| `extraction/step_01_reference_tables.py`: parquet dei pesi | rimossi; lo step scrive `QUALITY_OF_LIFE_SURVEY` e `SURVEY_INDICATORS` |
| `extraction/step_09_legacy_indicator_tables.py`, `mpi_toolkit.py` | rimossi; le colonne le scrivono gli step 01 e 05-08, le legge `model/utils/data_loader.py` (`load_indicators`) |
| aggregazione della survey (scala per `care_load`, somma delle fasce dei minori, media dei generi) | `extraction/step_01_reference_tables.py`: `survey_indicator_columns` |
| tassi `single_parents_18y` per genere × cittadinanza | `extraction/step_08_foreign_families.py`: `compute_family_percentages` |
| reddito mediano per genere × cittadinanza | `extraction/step_07_redditi.py`: `median_income_columns` |
| `model/cases.py`: `EthicalCaseSpec`, `CASE_SPECS`, `resolve_case_slice` | `indicators.Case`, `cases.CASES` + assi CDT |
| `model/bundle.py`: `EthicalModelBundle`, `extract_output_maps` | un modello di caso calcola tutti i gruppi insieme; `ethical_model.delta_mpi_map(result, delta_mpi, covered, zone, **gruppo)` |
| `model/policy.py`: `CareTimePolicy`, `EconomicBurdenPolicy` | `submodels/effects.py`: `CareTimeEffectModel`, `TicketBurdenEffectModel` |
| `model/core/accept_zone.py` | `submodels/effects.py`: `TicketBurdenEffectModel`, dal reddito di ogni gruppo (indicatore non normalizzato) |
| `model/core/burden.py` | `submodels/effects.py`: `TicketBurdenEffectModel` |
| `model/core/ticket_indicators.py` | `submodels/mpi.py`: `MpiModel` (condiviso con i casi di cura) |
| `model/core/vulnerability.py` | `submodels/vulnerability.py`: `VulnerabilityModel`; la somma pesata è una `.sum(axis=…)` sull'asse degli indicatori |
| `model/core/mpi.py`, `model/core/builders.py` | `submodels/mpi.py`: `MpiModel` |
| `model/core/normalization.py` | `model/utils/normalization.py`: `reference_range`, `column_min_max`, `ratio`, `as_is`; `submodels/normalization.py`: `NormalizationModel` |
| `model/loading/loaders.py`: `CaseLoader`, `EthicalCaseInputs` | `model/utils/data_loader.py`: `load_indicators`, chiamato in `MobilityModel.default_config`; `ethical_model.yearly_indicators_index` in `default_inputs` |
| `model/loading/schemas.py`: `INDEX_SCHEMAS`, `column_roles` | rimossi: le colonne di un indicatore sono in `Indicator.columns` |
| `model/model.py`: `EthicalModel` | `ethical_model.EthicalModel`, che compone `submodels/care_ethical_model.CareEthicalModel` e `submodels/ticket_burden_ethical_model.TicketBurdenEthicalModel` |
| `model/projection.py`: `build_projection_map_from_zone_ids`, `project_index_map` | `utils/data_loader.py`: `zone_crosswalk`, `projection_matrix`; `submodels/projection.py`: `ProjectionModel` |
| `model/viz/plotting.py` | `simulation/plot.py`: `plot_mpi_map`; `simulation/view.py`: `plot_ethical_delta` |
| `utils/paths.py`: `MPI_WEIGHTS`, `VULNERABILITY_WEIGHTS`, `SENSIBILITY_WEIGHTS`, `INCOME_INDICATORS_DIRECTIONS`, `FRAGILITY_INDICATORS`, `FRAGILITY_MPI` | rimossi |
| `extraction/platform/workflow_handlers.py`: step_34 (step_09) | rimosso; handler di step_01 e step_07 con i nuovi output; file rigenerati con `scripts/generate_platform.py` |
| `tests/modules/ethics/test_minors_case.py` | `test_cases.py`, `test_data_loader.py`, `test_normalization.py`, `test_submodels.py` |

API usata da root e dashboard:

| Su `main` | Ora |
| --- | --- |
| `EthicalModelBundle(case_id=..., genders=..., projection=..., k_scale=...)` | `EthicalModel(inputs=Inputs(i_p_*, euro_class_split, i_b_*, i_e_care_*, i_e_k_scale, i_e_*_weights_{caso}, indicators), config=Config(data, year, crosswalk, zones))` |
| dati caricati dentro `compute` | `load_indicators` in `MobilityModel.default_config` (`Config.ethical_data`, `Config.ethical_crosswalk`); `yearly_indicators_index` in `default_inputs` (`Inputs.ethical_indicators`) |
| `m.ethical[case].extract_output_maps(subs)["delta_mpi"][gender]` | `delta_mpi_map(subs, m.ethical.outputs.delta_mpi[case], m.ethical.outputs.covered[case], m.in_zones, gender=Gender.FEMALE, citizenship=Citizenship.STRANIERI)` |
| slice = genere (`"None"`, `"male"`, `"female"`) | gruppo = un membro dell'enum per asse, passato per nome dell'asse; `TOTAL` = totale |
| `subs.expected_value(indice)` | `subs.labeled(indice).sel(gender=..., citizenship=...).values` per gli indici a più assi |
| chiavi i18n `ethical_gender_aggregate` | `ethical_{asse}_{membro}` (minuscolo, `total` compreso), `ethical_select_{asse}` |

## Dati da rigenerare

I parziali degli step 01, 05, 06, 07 e 08 hanno un nuovo schema, e `survey_indicators` e
`median_income_by_area` sono nuovi. Dopo il merge:

- chi esegue l'estrazione in locale rilancia quegli step (o `run_extraction.py`);
- chi scarica i dati con `download_data.py` riceve lo schema nuovo solo dopo che i dataitem sulla
  piattaforma sono stati aggiornati, eseguendo il workflow (`ingest_data.py`) o caricando i file.

Con i parziali vecchi `load_indicators` si ferma indicando le colonne mancanti. I parziali degli
step 06 e 08 scritti da versioni precedenti di questo branch hanno il totale dei genitori soli come
somma di madri e padri invece che come media: vanno rigenerati.

## Cambiamenti di modellazione rispetto a main

I risultati non coincidono con quelli di `main` per questi motivi:

- **Popolazione di riferimento** per la media pesata: viene dal parziale `POPULATION_BY_AREA` e
  non dal file grezzo `popolazione_residente`. Su `main` il grezzo ha i codici area `01`…`09`, gli
  indicatori `1`…`9`: nel merge quelle 9 aree prendevano peso 0 ed erano escluse dalla media di
  riferimento. Ora sono incluse.
- **Scala per indicatore (default).** Su `main` il min/max era per colonna, tranne le colonne di
  genere dei genitori soli, che lo condividevano. Con `reference_range` (default) ogni indicatore
  ha una sola scala per tutti i gruppi: 100 è la media cittadina della colonna totale e un punto è
  lo stesso scarto in ogni gruppo, così gruppi diversi si confrontano sulla stessa scala. Il
  prezzo: nei gruppi con poca variabilità interna le aree si distinguono meno. `column_min_max`
  dà a ogni colonna il suo centro e il suo range, come il min/max per colonna di `main` (ma anche
  per le colonne dei genitori soli): 100 è la media del gruppo.
- **Totale dei genitori soli** come media di madri e padri, sulla stessa scala di ciascuno.
- **Pesi dei minori** (valori del branch research):
  - `care_*` passa da 0.16 a 1/6, così la somma dei pesi fa 1 (su `main` era 0.98);
  - la vulnerabilità di `single_parents_14y` è 0.10 per tutti i gruppi (su `main` era 0.3 per i
    gruppi di genere);
  - i pesi MPI `perc_single_{male,female}_family_*`, che non venivano usati, sono stati tolti.
- **Genitori soli 18y.** Vengono dallo step_08, come tasso tra le famiglie con minori della
  cittadinanza del gruppo.
- **Reddito.** `median_income` (reddito mediano reale per genere × cittadinanza) sostituisce
  `rmpe_fam`. La soglia di costo accettabile si calcola per gruppo sul suo reddito, sempre
  rispetto al riferimento della colonna totale.
- **Gruppi di cittadinanza.** Esistono solo nel nuovo modello.
- **Proiezione sulle zone.** Su `main` `zona = Σ quota · ΔMPI_area`: il valore cresceva con la
  superficie di aree nella zona. Ora è la media pesata su quota · residenti del gruppo; per il
  gruppo totale coincide con la fragilità per zona del legacy (`fragility_pums_computation.py`).

## Scelte di progetto

- **Totale come posizione.** `TOTAL` (0) è una posizione degli assi di gruppo, letta dalla sua
  colonna: non si somma mai su `GENDER_AXIS` o `CITIZENSHIP_AXIS`. Gli `IntEnum` sono `int`, quindi
  vanno direttamente in `LabeledArray.sel`, che seleziona per posizione.
- **Assi di dimensione 1.** Un indice solo in broadcast (es. elderly sulla cittadinanza, eseguito
  da solo) ha dimensione 1 su quell'asse e si legge a `TOTAL`.
- **Un asse degli indicatori per caso.** In una valutazione CDT ogni asse ha una sola dimensione,
  e i casi hanno 8, 9 e 7 indicatori: un asse condiviso non andrebbe bene per tutti. Per questo
  gli Index sugli indicatori non hanno una classe tipizzata e dichiarano gli assi quando si
  costruiscono (`axes=(AREA_AXIS, case.axis, *POPULATION_AXES)`); si legge con
  `.sel(**{case.axis.name: case.labels.index(nome)})`.
- **Normalizzazione nel grafo.** La tecnica calcola solo la `Scale` sullo storico; la formula sta
  nel grafo, quindi gli indicatori sovrascritti da uno scenario vengono normalizzati di nuovo, con
  riferimenti e range fissi. Il prezzo: una tecnica può solo spostare e riscalare (niente log);
  centro e ampiezza possono essere uno per gruppo (`column_min_max`).
- **Normalizzazione in configurazione.** La tecnica è una funzione nel `Config` di `EthicalModel`,
  passata ai modelli di caso, non un input: non serve cambiarla da scenario, e si calcola una sola normalizzazione.
- **Indicatori e pesi come input della root.** CDT accetta un Index in una formula solo se è
  dichiarato negli Inputs di ogni modello fino alla root: per questo pesi e indicatori, che si
  vogliono cambiare dalla UI, sono input della root. `Inputs.ethical_indicators` è un `dict` per
  caso, come `Expose.ethical_delta_mpi`; vuoto senza etica.
- **Nomi degli Inputs.** I modelli di caso e `CareTimeEffectModel` usano `i_p_start_time`,
  `i_b_p50_postponing`, … come il trasporto; i sotto-modelli interni mantengono nomi di ruolo
  (`effect`, `vulnerability`, `k_scale`).

## Punti aperti di modellazione

Non cambiati, perché cambierebbero i numeri; da decidere.

- **Scala dei percepiti.** Gli strutturali normalizzati stanno intorno a 100, i percepiti sono
  quote 0-100 (lo step_01 moltiplica per 100): pesi MPI uguali non pesano allo stesso modo, e il
  ΔMPI viene solo dai percepiti.
- **Scala stimata sul join del caso.** Ogni indicatore è stimato sulle righe (area, anno) comuni
  a tutte le fonti del suo caso: un indicatore da una fonte con meno righe sposta di poco
  riferimento e range degli altri.

## Come fare per…

- **Aggiungere un indicatore.** Una riga nel caso in `model/cases.py`:
  - `StructuralIndicator(nome, fonte, mpi_weight=..., vulnerability=...)` per un dato per area;
  - `PerceivedIndicator(nome, mpi_weight=..., sensibility=...)` per una risposta della survey.

  Poi le sue colonne, una per gruppo, nello step del suo `source` (per un percepito: una
  chiave in `dict_quality_of_life_survey` dello step_01). Asse e pesi seguono dalla riga. Se
  manca una colonna, `load_indicators` fallisce indicandola.
- **Aggiungere una tecnica di normalizzazione.** Una funzione in
  `model/utils/normalization.py`: `tecnica(data, indicatore, anno)` riceve i dati di tutti gli anni e l'anno simulato e
  restituisce `Scale(base, centro, ampiezza)`: `base` al centro, 100 punti per ampiezza.
  `centro` e `ampiezza` sono un valore o un array
  `POPULATION_SHAPE`, uno per gruppo.
- **Aggiungere un caso:**
  1. un `Case` in `model/cases.py` e la sua voce in `CASES`;
  2. la sua categoria in `CATEGORIES` dello step_01 se è nuova;
  3. i suoi pesi `i_e_*_weights_{caso}` in `config_vars.py` e negli Inputs della root e di `EthicalModel`;
  4. il suo modello (`CareEthicalModel` o `TicketBurdenEthicalModel`) in `EthicalModel.compute`;
  5. l'etichetta i18n `ethical_case_{caso}`.
- **Aggiungere un tipo di effetto.** Un sotto-modello in `submodels/effects.py` che restituisce un
  `AreaGroupIndex`, e un modello di caso che lo usa, come `TicketBurdenEthicalModel`.
- **Aggiungere un asse di gruppo.** Un `DomainAxis` in `model/axis.py` e il suo `IntEnum`
  (`TOTAL = 0`) in `POPULATION` (`POPULATION_AXES` e le classi tipizzate lo seguono); poi le
  colonne negli step di estrazione, gli assi sugli indicatori che lo misurano e le etichette i18n
  `ethical_select_{asse}` ed `ethical_{asse}_{membro}` (minuscolo, `total` compreso).
- **Cambiare un peso.**
  - Nel codice: il campo dell'indicatore.
  - Per uno scenario: `evaluate_model(m, overrides={m.inputs.i_e_mpi_weights_elderly: array})`,
    un valore per indicatore del caso, nell'ordine di `ELDERLY.labels`.
- **Cambiare la normalizzazione.** `normalization=column_min_max` in `EthicalModel.Config`
  (`MobilityModel.compute`), per tutti i casi; l'anno è `ETHICAL_YEAR` di `config_vars.py`, per `ampi_range`
  `AMPI_BASE_YEAR` e `AMPI_YEARS` di `model/utils/normalization.py`.
- **Uno scenario what-if sugli indicatori.** `overrides={m.inputs.ethical_indicators["elderly"]:
  array}`, partendo da `.concrete_default` e cambiando le aree o i gruppi: normalizzazione,
  vulnerabilità e ΔMPI si ricalcolano, con riferimenti e range fissi sullo storico.
- **Tarare l'effetto.** Override di `m.inputs.i_e_k_scale` (default 1, tutti i casi) o di
  `i_e_care_start` / `i_e_care_end` (array in ore, uno per finestra); le altre costanti sono in
  testa a `submodels/effects.py`.
- **Leggere un gruppo.** `delta_mpi_map(result,
  m.ethical.outputs.delta_mpi["minors"], m.ethical.outputs.covered["minors"], m.in_zones, gender=Gender.FEMALE,
  citizenship=Citizenship.STRANIERI)`
  dà `{zona: ΔMPI}` sulle zone che contengono almeno un'area.
- **Leggere un valore intermedio.** I risultati dei sotto-modelli sono nell'`expose` del modello
  di caso (es. `m.ethical.expose.minors.normalized_indicators`, `.flexibility`, `.vulnerability`,
  `.baseline_mpi`): passare il loro indice a
  `evaluate_model(m, overrides, extra_indexes=[...])`, poi `result.labeled(indice).sel(...)`.

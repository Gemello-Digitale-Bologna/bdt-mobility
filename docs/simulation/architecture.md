# Simulation architecture

How the mobility model reaches its frontends. The layering follows the one of the
overtourism digital twin (computation backend, stateless REST API, dashboard with
in-process and HTTP adapters). All of it lives in `bdt_mobility.simulation`, the last
stage of the preparation → extraction → model → simulation workflow:

```
src/bdt_mobility/simulation/
  backend/          computation backend over the model
  api/              REST API over the backend
  i18n/             translation tables (Streamlit-free, shared by API and dashboard)
  session_lang.py   dashboard language in the Streamlit session (t, get_lang, set_lang)
  adapter.py, local_adapter.py, http_adapter.py
  dashboard.py, view.py, plot.py, utils.py
  ui/               dashboard frame, pages and components
```

```
┌────────────────────────────────────────────────────────────────────────┐
│  Frontend — bdt_mobility.simulation (dashboard, adapters)              │
│  Streamlit dashboard · MobilityAdapter (LocalAdapter | HttpAdapter)    │
├────────────────────────────────────────────────────────────────────────┤
│  REST API — bdt_mobility.simulation.api    (only used by HttpAdapter)  │
│  FastAPI · /models/{model_key}/schema|zones|evaluate · /health         │
├────────────────────────────────────────────────────────────────────────┤
│  Computation backend — bdt_mobility.simulation.backend                 │
│  MobilityBackend · MobilityEvaluator (CDT ModelEvaluator) · outputs    │
├────────────────────────────────────────────────────────────────────────┤
│  Model — bdt_mobility.model (MobilityModel, evaluate_model,            │
│  compute_kpis) on civic_digital_twins                                  │
└────────────────────────────────────────────────────────────────────────┘
```

Only parameter names, plain values and numpy arrays cross the boundary between
the backend and its frontends: no `Index` objects, no `EvaluationResult`.

## Computation backend — `bdt_mobility.simulation.backend`

| Module | Contents |
|---|---|
| `backend.py` | `MobilityBackend`, `load_zones()`, `load_areas()` |
| `evaluator.py` | `MobilityEvaluator` (CDT `ModelEvaluator`), `MobilityModelOutput` (CDT `ModelOutput`) |
| `parameters.py` | `MobilityParameterMeta`, `build_parameter_schema()`, `parameter_indexes()`, `validate_overrides()` |
| `errors.py` | `InvalidParameters` (no dependencies) |
| `output.py` | `MobilityOutput`, `MetricSeries`, `EthicsMap`, `EthicsData`, `METRICS`, `ethics_group` (numpy only) |
| `presentation.py` | KPI groups and display names |

### Scenario-runner protocol of CDT

The evaluation follows the scenario-runner protocol of `civic_digital_twins`
(`dt_model.simulation.runner`), as the overtourism backends do:

- `MobilityEvaluator(ModelEvaluator)` provides the model-specific parts:
  `input_schema()` (the parameter schema, keyed by `Index.name`), `eval_functions`
  (`MOBILITY_FUNCTIONS` of the model), `make_scenario()` (validated overrides →
  `Scenario`, via `build_scenario`) and `post_process()` (series, KPIs, ethics maps).
  The lifecycle comes from the library: `evaluate(scenario, config)`,
  `start()`/`extend()`/`resume()` for incremental and resumable runs, `run_async()`,
  `get_index_diffs()`, `get_model_values()`.
- `MobilityModelOutput(ModelOutput)` is the result of the evaluator: `to_dict()` /
  `from_dict()` save and load it (with the resume payload of a resumable snapshot).
  Its `to_output()` gives the plain `MobilityOutput` of the API and the dashboard.
- The ensemble size and seed are an `EvaluationConfig` (`ENSEMBLE_SIZE`, seed 89):
  the same parameters always give the same result. The default `evaluate()` of the
  library runs the same evaluation as `bdt_mobility.model.evaluate_model`.

`MobilityBackend` builds the model, its evaluator and the zones once, and adds the
presentation layer (translated schema, KPI groups, zones):

```python
backend = MobilityBackend()                 # config_params from bdt_mobility.model
backend.parameter_schema(lang="it")         # list[MobilityParameterMeta]
backend.schema(lang="it")                   # {"metadata": {...}, "indexes": [...]}
backend.zones()                             # GeoDataFrame: index, id_zone, name, geometry
backend.areas()                             # GeoDataFrame: index, code, name, geometry
backend.evaluate({"start time": 28800})     # MobilityOutput
backend.evaluator, backend.eval_config      # the CDT evaluator and its EvaluationConfig
```

As in overtourism, the REST API returns plain JSON (`EvaluateResponse`, from
`MobilityOutput`), not `ModelOutput.to_snapshot()`: its base64 arrays suit persistence
and resume, and the HTTP dashboard stays free of `civic_digital_twins`.

### Parameters

Parameters are keyed by `Index.name`, the convention of CDT (`input_schema()`,
`build_scenario()`, `get_index_diffs()`). The names are a public contract (API, saved
parameter sets): `tests/simulation/backend/test_parameters.py` pins the list, so that
renaming an index in `bdt_mobility.model.config_vars` is a deliberate change. Schema
entries and their model indexes come from the same list in `parameters.py`
(`build_parameter_schema()`, `parameter_indexes()`).

`MobilityParameterMeta` extends the library's `ParameterMeta` with the slider metadata
(`group`, `label`, `unit`, `min_value`, `max_value`, `step`, `default_range`); labels
are translated with the tables in `bdt_mobility.simulation.i18n`. Which behavioural
parameters appear depends on `time_shift_strategy` and `modal_shift_option`; with
`enable_ethics`, an ethics group adds `"ethical k_scale"` and one
`"sensibility <case> <indicator>"` per perceived indicator of each case.

Override values:

- scalar: a number; `unit == "time"` means seconds since midnight (`"start time"`,
  `"end time"`);
- distribution: a `[lo, hi]` pair with `lo <= hi`, rebuilt by `build_scenario` as
  `scipy.stats.uniform(loc=lo, scale=hi - lo)`;
- every number must lie in `[min_value, max_value]` of its parameter (both ends of a pair);
- the ticket cost is exposed as one parameter per euro class
  (`"cost per euro level[0]"` … `[6]`), and the sensibility weights of a case as one
  parameter per perceived indicator. These are views of one element of a vector input,
  not indexes of the model: `make_scenario()` folds them into one override of each
  vector (`parameters.vector_slots` maps each name to its vector and position).

There is no check across parameters: an end time before the start time is accepted,
as with the two independent sliders of the dashboard.

`validate_overrides()` runs before `build_scenario()`, which silently ignores unknown
names and does not check values: unknown names and malformed or out-of-range values
raise `InvalidParameters` (a `ValueError`). Any other exception from `evaluate()` is a
failure of the model.

### Output

`MobilityOutput` holds the expected values over the ensemble:

- `series[metric]` for `inflow`, `traffic`, `emissions`: `base` and `modified` totals over
  the ZOI, shape `(288,)` (5-minute steps), and `base_zone` / `modified_zone`, shape
  `(zones, 288)`, rows in the order of `zones()` (`index` column);
- `kpis`: the dict of `compute_kpis()`;
- `ethics`: `{case: {group: EthicsMap}}` with the Δ-MPI per covered zone, or `None` when
  `enable_ethics` is off. A group is one group per population axis (`ethical_axes` of the
  schema), joined by `ethics_group`, e.g. `"female/total"`: a case has the groups of the axes it
  carries (`ethical_cases`), `total` on the others;
- `ethics_data`: `{case: EthicsData}`, the fragility data: `thresholds` between the levels and,
  per group, the `baseline` and `modified` MPI, their fragility levels (`baseline_level`,
  `modified_level`, computed by the model) and the `residents`, by statistical area (keys:
  `index` of `areas()`) and by covered zone. Indicators (raised areas, means, groups) are
  computed by the dashboard from these.

`output.py` imports only numpy, so the HTTP dashboard can build these objects from JSON
without loading the model.

## REST API — `bdt_mobility.simulation.api`

```bash
uv run uvicorn bdt_mobility.simulation.api.main:app --host 127.0.0.1 --port 8001 \
    --log-config uvicorn_log_config.json
```

Stateless: saved scenarios and comparisons stay in the frontend. One generic route set
keyed by `{model_key}`; `bdt_mobility.simulation.api.registry` maps keys to backends (today only
`bologna`).

| Endpoint | Description |
|---|---|
| `GET /models` | `[{key, title}]` |
| `GET /models/{model_key}/schema?lang=it\|en` | `{metadata: {kpi_groups, ethics_enabled, ethical_year, ethical_cases, ethical_axes, ensemble_size}, indexes: [parameter, ...]}` |
| `GET /models/{model_key}/zones` | GeoJSON FeatureCollection (lat/long); properties `index`, `id_zone`, `name` |
| `GET /models/{model_key}/areas` | statistical areas of the ethical model, same format; properties `index`, `code`, `name` (empty without ethics) |
| `POST /models/{model_key}/evaluate` | `{param_overrides: {name: value}}` → `{series, kpis, ethics}` (as `MobilityOutput`, plain JSON lists; non-finite values as `null`) |
| `GET /health/live` | `200` while the process answers |
| `GET /health/ready` | `200` once every backend is built (see below) |

Unknown models give `404`; unknown parameters, malformed or out-of-range values, or an
unsupported `lang` give `422`; a failure inside the model gives `500` (logged by the
server, details not returned).

### Startup and probes

The backends are built in the FastAPI lifespan (a few seconds), before uvicorn accepts
connections: missing data stops the process. During the build no endpoint answers, so
`/health/ready` is in practice `200` as soon as the server answers. In Kubernetes, cover
the model build with a startup probe (or a generous initial delay) on `/health/live`.

### Known limitations

- **No authentication.** Keep the API on a private network.
- **CORS.** `CORS_ALLOWED_ORIGINS` defaults to `*`, with credentials allowed: browsers
  from any origin may call the API. Set it explicitly (and consider
  `allow_credentials=False`) before exposing the API.
- **No limit on concurrent evaluations.** The endpoints are synchronous and run in the
  thread pool of FastAPI (about 40 threads): a burst of `/evaluate` calls runs that many
  ensemble evaluations at once and may exhaust memory. A semaphore around
  `backend.evaluate` would cap it.
- **Large responses.** An evaluation response is about 3 MB of JSON (6 × zones × 288
  values); `GZipMiddleware` would shrink it.
- Not included: scenario persistence, data download from the platform at startup,
  container image.

## Frontend — dashboard and adapters

| Module | Contents |
|---|---|
| `adapter.py` | `MobilityAdapter` (abstract: `schema(lang)`, `zones()`, `areas()`, `run(overrides)`), `ParameterSpec`, `DashboardSchema`, `AdapterError` |
| `local_adapter.py` | `LocalAdapter`: wraps `MobilityBackend` in-process |
| `http_adapter.py` | `HttpAdapter`: calls the REST API with `httpx` |
| `dashboard.py` | Streamlit app; picks the adapter from `BDT_MOBILITY_API_URL` |
| `view.py`, `plot.py` | Figures from `MetricSeries` arrays and the zone shapes |
| `ui/ethics_thresholds.py` | Ethics indicators from `EthicsData` (numpy only): the levels per area and zone as the model sends them, the indicators of a case, the mean delta MPI of a group. The model computes the levels; what to show is decided here |
| `ui/emissions_indicators.py` | Emissions indicators from the traffic and emissions series (numpy only): the peak and its time, and the change of the day split into fewer vehicles and a cleaner fleet (emissions / traffic is the mean factor of the fleet). A trial, to validate with the transport group |
| `ui/components/` | One component per dimension, `transport.py`, `emissions.py`, `ethics.py` (the fragility): each draws its views and declares its charts in `CHARTS`, `{id: Chart}`. A `Chart` (`components/__init__.py`) is the title, drawing, description, help and CSV download of a chart, all from the parameters of its view; the series of the transport model (inflow, traffic, emissions) share `transport.series_chart` and the visualization settings |
| `ui/charts.py` | The registry of the charts (`CHARTS`, those of the components), so that the comparison can draw a chart again for another scenario; `chart_section` draws one in a focus page: title, download and pin buttons, description, chart. To add a chart: the figure in `plot.py`, a `Chart` in `CHARTS` of its component, a `chart_section` in `ui/pages/focus.py` |
| `ui/pins.py` | Charts pinned to the comparison: a chart id with a copy of the parameters of the view it was pinned from, so the same chart with other parameters (another group, area or zones) is another pin. The comparison draws each pin for scenarios A and B, with an unpin button and one to unpin all; the pin button of a focus page unpins its view too |
| `ui/widgets.py` | Widgets shared by the pages; `view_key(page, name, default)`: the key of a widget whose value outlives its page (the settings of every view, kept by `keep_view_state` at every run, across pages and languages: the options are codes, the labels follow the language) |
| `session_lang.py` | Current language in the Streamlit session; `t()` over `simulation.i18n` |

Both adapters return the same `DashboardSchema` and `MobilityOutput`, and raise
`InvalidParameters` on rejected overrides; `HttpAdapter` raises `AdapterError` when the
API cannot be reached or fails. `LocalAdapter` goes through the same JSON-shaped schema
conversion as `HttpAdapter`.

The dashboard shows these errors as a message (not a traceback) and stops the run; the
next interaction retries. It caches the schema for 5 minutes, so a restarted API with a
new configuration is picked up without restarting the dashboard.

In HTTP mode the dashboard process imports neither `bdt_mobility.model` nor
`civic_digital_twins`, and the API does not import Streamlit (both checked by
`tests/simulation/test_adapters.py`). For the same reason the Δ-MPI maps are computed by
the backend and drawn by `plot.plot_ethics_map` from plain per-zone values.

## Tests

| Marker | Files | Data |
|---|---|---|
| `unit` | `tests/simulation/api/`, `backend/`, `test_adapters.py`, `test_views.py`, `test_ethics_thresholds.py`, `test_emissions_indicators.py`, `test_dashboard_http.py` | none — `tests/fakes.py` provides a fake backend built on real `Index` objects |
| `simulation` | `tests/simulation/test_backend.py` | real data: backend and API against the model |

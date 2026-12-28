# bdt-mobility

Data extraction and simulation toolkit for predicting the direct and indirect impacts of the different possible
policies for regulating the traffic in a Zone of Interest (ZOI) of the city of Bologna.

This package has been developed in the scope of the Civic Digital Twin / Bologna Digital Twin project.

See [docs/glossary.md](docs/glossary.md) for definitions of domain and codebase terms.

## Environment Setup

We use [uv](https://astral.sh/uv) for managing the development environment.

To get started, run:

```bash
git clone https://github.com/Gemello-Digitale-Bologna/bdt-mobility
cd bdt-mobility
uv venv
source .venv/bin/activate
uv sync --group dev
```

## Running the extraction pipeline

Run the full pipeline locally:

```bash
uv run python run_extraction.py
```

See `src/bdt_mobility/modules/transport/extraction/README.md` for running individual steps.

Alternatively, if the pipeline has already been executed on the platform, download all outputs
(raw inputs + step results) to the local data directory:

```bash
uv run python src/bdt_mobility/extraction/platform/download_data.py
```

For the moment, dynamic step outputs (seed-indexed files) are not downloaded automatically.

## Running the simulation

The dashboard evaluates the model in its own process:

```bash
uv run python -m bdt_mobility.simulation.dashboard
```

### Through the REST API

The model can also run as a separate service (FastAPI), with the dashboard driving it over
HTTP. Start the API (it builds the model at startup, so it needs the extracted data):

```bash
uv run uvicorn bdt_mobility.simulation.api.main:app --host 127.0.0.1 --port 8001 \
    --log-config uvicorn_log_config.json
```

and wait for `curl --fail http://127.0.0.1:8001/health/ready` to succeed. Then, in another terminal:

```bash
BDT_MOBILITY_API_URL=http://127.0.0.1:8001 uv run python -m bdt_mobility.simulation.dashboard
```

In this mode the dashboard process does not load the model. The endpoints are documented at
`http://127.0.0.1:8001/docs`; see [docs/simulation/architecture.md](docs/simulation/architecture.md)
for the layers and the API contract.

| Variable | Where | Purpose |
|---|---|---|
| `BDT_MOBILITY_API_URL` | dashboard | Base URL of the API; unset = in-process evaluation. |
| `BDT_MOBILITY_MODEL_KEY` | dashboard | Model key in the API registry; default `bologna`. |
| `CORS_ALLOWED_ORIGINS` | API | Comma-separated allowed browser origins; default `*`. |

The API has no authentication and does not limit concurrent evaluations: keep it on a
private network. See the known limitations in
[docs/simulation/architecture.md](docs/simulation/architecture.md).

### Ethics module

The ethics module is disabled by default in the model and dashboard; enable it with
`"enable_ethics": True` in `config_params` (`src/bdt_mobility/model/config_vars.py`).
The ethics extraction steps always run as part of the extraction pipeline.

### Fragility groups

`"fragility_groups": True` (default `False`) splits the drivers into fragility groups, each origin
zone with its own group make-up from the ethics data (extraction steps 02, 03, 04, 06). The
transport KPIs then change; with `enable_ethics` the ethics effects come from what each group does,
per statistical area of origin, and the dashboard shows the per-area map and a fragility groups
section. One default evaluation (100 samples) peaks at about 8.5 GB with both on (6 GB without).

In the dashboard and the REST API the flag makes the groups a choice of each evaluation: the
parameters panel gets a "Fragility groups" switch (on by default), and `POST .../evaluate` accepts
`fragility_groups: true|false`. To see how the social component changes the transport results,
save one scenario with the switch on and one with it off, then compare them. The backend builds a
second model, without the groups, to serve the "off" evaluations.

## Optional checks

### Tests

There are three categories of tests:

- **unit** — fast, no data required
- **simulation** — regression tests for the simulation model, require real data
- **integration** — end-to-end pipeline tests, require real data

Run all tests:

```bash
uv run pytest
```

Run a specific category:

```bash
uv run pytest -m unit
uv run pytest -m simulation
uv run pytest -m integration
```

Tests that require data fail explicitly when data is absent.

## Before merging to main

- [ ] Regenerate the platform dependency snapshot (strip the local editable entry). Sync the
  environment first, so that packages installed by hand and not in `uv.lock` are left out:
  ```bash
  uv sync --group dev
  uv pip freeze | grep -v "^-e file" > src/bdt_mobility/extraction/platform/req.txt
  echo "bdt-mobility @ git+https://github.com/Gemello-Digitale-Bologna/bdt-mobility.git" >> src/bdt_mobility/extraction/platform/req.txt
  ```
- [ ] Update `TAG_GITHUB` in `src/bdt_mobility/extraction/config.py`
  to the target branch or commit SHA.
- [ ] Verify the platform handler fingerprint is current:
  ```bash
  uv run python scripts/generate_platform.py
  ```
  The command should report the same fingerprint as embedded in `workflow_handlers.py`
  (i.e. produce no diff). If it differs, commit the regenerated files.

### Linting and formatting (ruff)

Check only — no files modified:

```bash
uv run ruff check .
uv run ruff format --check .
```

Check and auto-fix:

```bash
uv run ruff check --fix .
uv run ruff format .
```

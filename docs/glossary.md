# Glossary

Terms specific to this project — domain concepts, platform conventions, and
codebase vocabulary. Alphabetical order.

---

**attributed share**
Share of the ZOI inflow sent by statistical areas with ethics data
(`MobilityModel.attributed_share`, with fragility groups); the rest (outside Bologna, or without
data) has no MPI.

**BDT / Bologna Digital Twin / Civic Digital Twin**
The umbrella research project in which this package is developed. BDT infrastructure
includes DigitalHub (platform) and the `bdt_mobility` Python package.

**DATA_TAG** (`BDT_DATA_TAG` env var)
A string identifier that selects which version of the dataset to use. The tag for the last stable data
version is `san_felice` (a Bologna gate). The newer development data version is tagged `saragozza`.
The development tag is the default one in the code. Override with `export BDT_DATA_TAG=<tag>`
before running any step that requires stable data. Data lives under `data/<DATA_TAG>/`.

**DigitalHub**
The FBK-operated MLOps/data platform used to orchestrate and store pipeline runs. The
`digitalhub` SDK is used to register functions, trigger workflows, and log artifacts and
dataitems. DigitalHub is the remote execution target; local execution (`run_extraction.py`)
does not require a DigitalHub connection.

**exposure**
Trips into the ZOI per resident of a statistical area. The behavior effects of an area are scaled
by `min(1, exposure / median exposure)`; areas sending no drivers have no value (blank on the
area map).

**extraction pipeline**
The ordered sequence of `step_*.py` modules that transform raw inputs into analysis
artifacts. Assembled in `extraction/pipeline.py` as `PIPELINE`. Runs in full via
`run_extraction.py` or on the platform via `ingest_data.py`.

**fragility group**
One of the 8 combinations of the fragility cases (income, minors, elderly), `non_fragile` included
(`GROUP_LABELS`). With `fragility_groups` the transport behavior is computed per group, each origin
zone with its own group make-up, and the ethics effects come from what each group does.

**LTZ (Limited Traffic Zone)**
Bologna's existing limited traffic zone (ZTL) in the city centre (`ltz_boundary_{YEAR}`
dataitem, `PathRegistry.LTZ_BOUNDARY`). Distinct from the ZOI.

**statistical area**
Bologna's *area statistica* (`codice_area_statistica`), the unit of the ethics data. Mapped to the
OD zones by `map_as_zonepums` (inside the ZOI) and `map_as_zonepums_outside`.

**ZOI (Zone of Interest)**
The area subject to the access-restriction policy being modeled, defined by a manually
drawn perimeter (`zoi_manual_border` dataitem, `PathRegistry.ZOI_BORDER`). OD zones are
classified as inside or outside the ZOI.

# EthicalModel

How much the policy changes the fragility of some populations, area by area and for
each subgroup of those populations.

## Concepts

| Term | Meaning | Example |
| --- | --- | --- |
| **area** | Statistical area, the unit the data is measured on | area 101 |
| **zone** | Simulation zone, the unit results are shown on | a ZOI zone |
| **indicator** | One measured aspect of fragility in an area, **structural** or **perceived**, before normalization | share of residents over 80, median income, survey care load |
| **normalized indicator** | An indicator on the scale of the MPI, after the normalization technique | `ultra80` = 100 at the city average |
| **group axis** | A CDT `DomainAxis` splitting the population; an `IntEnum` gives its positions, `TOTAL` (0) is the **total** | `GENDER_AXIS`: `Gender.TOTAL`, `MALE`, `FEMALE`; `CITIZENSHIP_AXIS`: `Citizenship.TOTAL`, `ITALIANI`, `STRANIERI` |
| **group** | One member per group axis | FEMALE/STRANIERI, FEMALE/TOTAL, TOTAL/TOTAL (everyone) |
| **column** | The data column of one indicator for one group of its axes | `single_parents_18y_female_stranieri` |
| **case** | A fragile population, defined by its indicators | elderly, minors, income |
| **indicator axis** | `Case.axis`, one per case; its positions are the case's indicators, in the order of `Case.labels` | `elderly indicators`: `ultra80`, …, `care_on_their_own` |
| **effect** | How the policy reaches a case | care time, ticket burden; with fragility groups, the expected harm per trip |

The indicators of a case are one Index over (area, the case's indicators, gender, citizenship),
the weights one Index per kind over the case's indicators, and the sums over indicators are
`.sum(axis=case.axis)`. An indicator measured only on some group axes repeats its column on the
others. For the minors group female/stranieri:

- `single_parents_18y` (gender × citizenship) reads its `female_stranieri` column;
- `single_parents_14y` (gender only) reads `female`;
- `minori1gen` (no axes) reads its only column.

Indicators are of two kinds, by modelling rule, enforced by the types:

| | Structural (`StructuralIndicator`) | Perceived (`PerceivedIndicator`) |
| --- | --- | --- |
| What | measured per area, read from an extraction partial | survey answers, one city-wide value per gender |
| Normalization | the technique of the case model's `Config` | always as is |
| Weights | `mpi_weight`, `vulnerability` | `mpi_weight`, `sensibility` |
| Role | describes the area; can make it more vulnerable | moved by the policy |

| Case | Model | Effect |
| --- | --- | --- |
| elderly | `CareEthicalModel(fixed_overlap=True)` | care time, with a fixed overlap: no care windows |
| minors | `CareEthicalModel` | care time: the policy window against the care windows |
| income | `TicketBurdenEthicalModel` | ticket burden: the ticket cost on the acceptable band scaled by each group's income (`TICKET_INCOME`), net of the exempt families (`TICKET_EXEMPT`) |

Elderly has no citizenship indicator, so its values are the same along that axis and the
dashboard shows only its gender selector (`Case.axes`).

## MPI, vulnerability and sensibility

`x` is a normalized indicator.

- **MPI** (`mpi_weight`): how fragile is this group in this area? `MPI = Σ mpi_weight · x`. It is
  computed on the normalized indicators (baseline) and on the normalized indicators changed by
  the policy (modified). ΔMPI is the difference.
- **Sensibility** (`sensibility`, perceived): how much does the policy move this indicator?
  `x' = x · (1 + k · effect · sensibility · v)`. Structural indicators have sensibility 0.
- **Vulnerability** (`vulnerability`, structural): does this area feel the policy more than the
  others? `v = score / mean(score of the total group)`, `score = Σ vulnerability · x`, 1 for
  the average area of the whole population; a group structurally more vulnerable is above 1.
  The ticket burden case uses `v = 1`.

Together: `ΔMPI = k · effect · v · Σ mpi_weight · sensibility · x`. It is linear in `k`, one value
for every case: `k` sets the unit, not any ranking between areas, groups, cases or policies.

## Behavior effects (fragility groups)

`config_params["fragility_groups"]` picks where the effect comes from:

| `fragility_groups` | Effect |
| --- | --- |
| `False` (default) | the effects above, from the policy parameters, as if every driver behaved alike |
| `True` | `BehaviorEffectModel`: the expected harm per trip of the case's fragility groups, from what they do in the transport model, per area of origin |

With fragility groups, every trip of the daily inflow of the groups carrying the case's flag ends in one
outcome, and `effect = exposure · Σ_k share_k · h_k`, in 0–1:

| Outcome k | Harm `h_k` |
| --- | --- |
| pay | the ticket burden on the cell's acceptable band: `clip((fee − 4 € · r) / (7 € · r), 0, 1)`, `r = income / income_ref` (`ACCEPT_ZONE_MIN/MAX`), per euro class of the payers |
| time shift | median shift hours / `MAX_AVAILABILITY_HOURS` |
| mode shift | `min(1, extra PT minutes of the origin zone / i_e_max_extra_pt_time)` |
| lost | `i_e_lost_harm` |
| pay for lack of alternatives | at least `i_e_forced_harm`: `max(h_pay, i_e_forced_harm)` (default 0: as pay) |
| exempt, outside the policy window | 0 |

A trip pays for lack of alternatives when it can't be skipped (`i_b_unskippable_*`) and its driver would
not pay the fee with a choice: `r · (1 − 0.5^(fee / p50))` of the trips that may pay. `harms.forced` is
the top-up over its ticket burden, so no trip counts twice.

The cases differ only in which groups they read (`group_flag(case)`); a group with two flags counts
in both cases, so **case ΔMPIs must never be summed**. The shares are per area of origin: each
area's drivers, from the outcomes of the origin zones they leave from (`m.expose.area_outcomes`),
the groups weighted by the area's make-up; `exposure = min(1, e_a / median e)`, `e_a` the trips into
the ZOI per resident. Areas sending no drivers get 0.

The harm terms are in `m.ethical.expose.<case>.harms` (`pay`, `forced`, `time`, `mode`, `lost`, before the
exposure scale; empty without fragility groups). The values of `i_e_k_scale`, `i_e_forced_harm`, `i_e_lost_harm` and
`i_e_max_extra_pt_time` are placeholders: read the results as relative (which areas, groups,
policies fare worse), not as absolute ΔMPI.

## Files

| File (`modules/ethics/model/`) | Holds |
| --- | --- |
| `utils/indicators.py` | how indicators and cases are modelled: `StructuralIndicator`, `PerceivedIndicator`, `Case` (with its weight Indexes), `BY_GENDER`, `BY_GENDER_AND_CITIZENSHIP` |
| `cases.py` | what is declared: the partials (`FRAGILITY`, …), `TICKET_INCOME` and `TICKET_EXEMPT`, the cases `ELDERLY`, `MINORS`, `INCOME` (`CASES`) |
| `utils/normalization.py` | the techniques `as_is`, `reference_range`, `column_min_max`, `ratio`; `Scale`, `value_range`, `reference_value` |
| `utils/data_loader.py` | `load_indicators(case)`, `indicator_array`, `group_array`, `zone_crosswalk`, `projection_matrix` |
| `submodels/` | [H.1] `NormalizationModel`, [H.2] `CareTimeEffectModel`, `TicketBurdenEffectModel`, [H.3] `VulnerabilityModel`, [H.4] `MpiModel`, [H.6] `MpiLevelsModel`, [H.5] `ProjectionModel` |
| `ethical_model.py` | [H] `EthicalModel`, the three case models; `yearly_indicators_index`, `delta_mpi_map`, `group_values`, `fragility_levels` |
| `submodels/care_ethical_model.py` | [H] `CareEthicalModel` |
| `submodels/ticket_burden_ethical_model.py` | [H] `TicketBurdenEthicalModel` |

Outside the module: `model/axis.py` has the group axes, their enums (`Gender`, `Citizenship`,
`POPULATION`, `POPULATION_AXES`) and the typed `AreaGroupIndex`, `ZoneInGroupIndex`; `model/config_vars.py` the
`i_e_*` parameters; `model/model.py` loads the data in `default_config`, builds the indicators in
`default_inputs` and the `EthicalModel` in `compute`; `simulation/view.py` draws the ΔMPI map.

## Data flow

As in the transport model, the extraction writes the data, `default_config` reads it into
`Config`, and the models compute on it:

```
extraction steps 01, 03..08     indicators, one column per group, not normalized
        │
        ▼
MobilityModel.default_config   Config.ethical_data[case] = load_indicators(case): every year, with `residenti`
                               Config.ethical_crosswalk = zone_crosswalk(...)
        │
        ▼
MobilityModel.default_inputs   Inputs.ethical_indicators[case] = yearly_indicators_index(case, data, ETHICAL_YEAR)
        │
        ▼
MobilityModel.compute          EthicalModel   Inputs: indicators per case, weights, …
                                              Config: data per case, year, crosswalk, zones, normalization
        │
        ▼
EthicalModel.compute           CareEthicalModel (elderly, minors), TicketBurdenEthicalModel (income)
                               Config: case, data (every year), year, crosswalk, zones, normalization
```

`load_indicators(case)` only reads: structural columns from the `source` partial of each
indicator, joined on (area, year); perceived columns from the row of the case's survey category,
the same for every area; residents from the population partial. It fails naming the missing
columns. A missing structural value is the mean of its column in the year, weighted by the
group's residents (logged); a column without values in a year fails. `default_config` checks that
all cases cover the same areas.

`yearly_indicators_index` takes the rows of one year: an Index over (area, the case's indicators,
gender, citizenship). It is a root input, so a scenario can override it.

| Partial (`PathRegistry`) | Step | Columns |
| --- | --- | --- |
| `FRAGILITY_INDEX_BY_AREA` | step_03 | `ultra80`, `soli_65`, `perfragsan`, `minori1gen`, `peraffit`, `perfam_r60`, `bil` |
| `SOCIAL_SERVICES_BY_AREA` | step_05 | `perc_elderly_soc_service`, `perc_minors_soc_service` |
| `FAMILY_STRUCTURE_BY_AREA` | step_06 | `single_parents_14y{,_male,_female}`, `perc_family_minors_{14y,18y}` |
| `MEDIAN_INCOME_BY_AREA` | step_07 | `median_income{_sex}{_citizenship}`, all ages |
| `FOREIGN_FAMILIES_PERCENTAGES` | step_08 | `single_parents_18y{_sex}{_citizenship}`, rate (0-1) among the families whose minors have that citizenship |
| `SURVEY_INDICATORS` | step_01 | one row per category (`elderly`, `minors`, `economic`): `care_*`, `struggle`, … per gender and total, 0-100 |
| `POPULATION_BY_AREA` | step_04 | residents, weight of the reference values |

The lone-parent total columns (`single_parents_14y`, `single_parents_18y{,_italiani,_stranieri}`)
are the mean of mothers and fathers, on the same scale as each of them.

After changing a step, rerun it: locally the parquet files are rewritten; the data on the
platform changes only when the extraction workflow runs there (`ingest_data.py`) or the files are
uploaded, and `download_data.py` downloads those.

## Indicator fields

| Field | Kind | Used for |
| --- | --- | --- |
| `name` | both | label on the case's indicator axis, column prefix; a column is `name` + `_member` (lowercase) for each axis not at the total |
| `mpi_weight` | both | weight in the MPI; sums to 1 per case |
| `axes` | both | group axes it is measured on, in `POPULATION_AXES` order (`()`, `BY_GENDER`, `BY_GENDER_AND_CITIZENSHIP`) |
| `source` | structural (perceived: always the survey) | partial its columns are read from |
| `vulnerability` | structural | weight in the area vulnerability `v`; 0 = not used |
| `inverse` | structural | higher = less fragile (income): flips the sign of the normalization |
| `sensibility` | perceived | how much the effect moves it |

## Normalization

A technique is a function `technique(data, indicator, year) -> Scale`: it reads `data`, the case's
columns of every year with `residenti`, and `year`, the simulated year (`Config.year`), and says where the scale sits; `center` and `span` are one value or one per group:

```
Scale(base, center, span)      normalized = base ± 100 · (x − center) / span
```

`base` at `center`, 100 points per `span`, `-` for `inverse` indicators, `base` everywhere when
`span` is 0. `Scale(..., reciprocal=True)` reads `1 / x` for `x`, without the `-`. [H.1] `NormalizationModel` stacks the scales on the case's indicator axis and applies
the formula in the graph, so the indicators can be overridden and normalized again.

| Technique | `Scale` | `normalized` |
| --- | --- | --- |
| `reference_range` (default) | `(100, ref, max − min)` | `100 ± 100 · (x − ref) / (max − min)` |
| `column_min_max` | `(100, ref, max − min)`, `ref` and `max − min` per group | `100 ± 100 · (x − ref) / (max − min)` |
| `ratio` | `(100, ref, ref)`; inverse `(100, 1/ref, 1/ref, reciprocal)` | `100 · x / ref`; inverse: `100 · ref / x` |
| `ampi_range` (AMPI, not used) | as `reference_range`, `ref` in `AMPI_BASE_YEAR` (2023), `min`, `max` over `AMPI_YEARS` (2022-2023) | as `reference_range` |
| `as_is` (perceived indicators) | `(0, 0, 100)` | `x` |

- `ref`: population-weighted mean of the total column in the simulated year, so 100 is the city average
  of the whole population; in `column_min_max`, of each group column (weighted by the area's
  residents), so 100 is the city average of the group;
- `min`, `max`: in `reference_range`, over every area and group of the indicator in
  the simulated year (some fragility indicators change definition between years), one range per indicator, so all groups are on one scale; in `column_min_max`, over every
  area of each group column, so each group spans 100 points and differences between groups are
  not kept;

The helpers are `value_range(data, indicator, years)` and `reference_value(data, column, year)`.
A technique fails if its years have no data.

Each case model builds its `NormalizationModel` with the technique in its `Config`
(`normalization`, default `reference_range`), which `EthicalModel` sets from its own `Config`.
`ampi_range` keeps one scale for every year, so the MPI and the levels of different years compare;
with it, `history_years=AMPI_YEARS` takes σ of the levels over the areas of every year.

## Sub-models

Every model takes `case: Case` in `Config`, which gives the names and the indicator axis.
`AreaGroupIndex` and `ZoneInGroupIndex` are typed; Indexes over a case's indicators declare
`(AREA_AXIS, case.axis, *POPULATION_AXES)` when they are built.

```
CareEthicalModel (elderly, minors)        Inputs: i_p_* policy window, i_b_* behaviour, i_e_* care windows,
                                                  indicators, weights, k
  [H.1] NormalizationModel                Config.normalization: base ± 100 · (x − center) / span
  [H.2] CareTimeEffectModel               overlap(policy window, care windows) · (1 − flexibility) · hours
  [H.3] VulnerabilityModel                v = Σ w · x relative to the mean area of the total
  [H.4] MpiModel                          x' = x · (1 + k · effect · sensibility · v)
                                          Σ w · x (baseline) and Σ w · x' (modified); ΔMPI
  [H.2'] BehaviorEffectModel            fragility_groups on: expected harm per trip, replaces [H.2]
  [H.6] MpiLevelsModel                    thresholds of the fragility levels 0–4: center ± 0.5σ / ± 1σ,
                                          center the MPI of the reference area, σ over the areas
  [H.5] ProjectionModel                   ΔMPI, baseline and modified MPI per area → zones,
                                          Σ w · area / Σ w, w = share · residents of the group
TicketBurdenEthicalModel (income)         Inputs: i_p_cost, euro class split, indicators, weights, k
  [H.1] NormalizationModel                as above
  [H.2] TicketBurdenEffectModel           ticket cost on the acceptable band scaled by each group's income
                                          (indicators median_income and perfam_r60, not normalized)
  [H.2'] BehaviorEffectModel            as above
  [H.4] MpiModel                          as above, with v = 1
  [H.6] MpiLevelsModel                    as above
  [H.5] ProjectionModel                   as above
```

The outputs of a case model are `delta_mpi`, a `ZoneInGroupIndex`, and `covered` (1 on the zones
with at least one area); `m.ethical.outputs` has both keyed by case. The root `MobilityModel`
exposes `ethical_delta_mpi`, the `delta_mpi` of `m.ethical`. The results of
the sub-models of a case are in `m.ethical.expose.<case>`:

| Sub-model | Case model `expose` |
| --- | --- |
| `NormalizationModel` | `normalized_indicators` |
| `CareTimeEffectModel` | `effect`, `overlap_factor`, `flexibility`, `median_shift_hours` |
| `TicketBurdenEffectModel` | `effect`, `burden_per_euro_class`, `burden` (before the exempt share) |
| `BehaviorEffectModel` | `effect`, `harms` (`pay`, `time`, `mode`, `lost`) |
| `VulnerabilityModel` (care cases) | `vulnerability`, `vulnerability_score` |
| `MpiModel` | `area_delta_mpi`, `baseline_mpi`, `modified_normalized_indicators`, `modified_mpi` |

To read one of their Indexes, evaluate it with the model:

```python
baseline = m.ethical.expose.elderly.baseline_mpi
subs = evaluate_model(m, overrides=None, extra_indexes=[baseline])
subs.labeled(baseline).sel(gender=Gender.FEMALE, citizenship=Citizenship.TOTAL).values
```

Results come back with the domain axes in alphabetical order. Read them by axis name with CDT's
`result.labeled(index).sel(...)`, which takes positions: the enum members for the group axes, and
`ELDERLY.labels.index("ultra80")` on `ELDERLY.axis.name` for an indicator. An axis of size 1 (an
indicator not measured on it) is read at `TOTAL`.
`delta_mpi_map(result, m.ethical.outputs.delta_mpi[case], m.ethical.outputs.covered[case], m.in_zones, **group)` gives
`{zone: ΔMPI}` for one group on the covered zones, the total on the axes not given; it reads
the zone MPI (`expose.<case>.zone_baseline_mpi`, `zone_modified_mpi`) the same way.
`group_values(result, index, **group)` gives the values of one group, e.g. the MPI per area;
`fragility_levels(values, thresholds)` the level of each value on `expose.<case>.fragility_thresholds`.

## Scenarios

None of these rebuild the model:

| What if | Override |
| --- | --- |
| an area had other indicators | `{m.inputs.ethical_indicators["elderly"]: array}`, the default from `.concrete_default` with some entries changed |
| other weights | `{m.inputs.i_e_sensibility_weights_minors: array}`, one value per indicator of the case |
| a stronger or weaker effect | `i_e_k_scale`, `i_e_care_start` / `i_e_care_end` |
| a lost trip or a slow PT trip weighs more | `i_e_lost_harm`, `i_e_max_extra_pt_time` (fragility groups) |
| having no alternative to paying is a harm | `i_e_forced_harm` (0–1, fragility groups) |
| low-income families are exempt | `i_p_low_income_exempted` (0–1, fragility groups) |

## Extending and tuning

| Change | Where |
| --- | --- |
| Add an indicator | a row in the case in `cases.py`; its columns in the step writing its `source` (perceived: `step_01`); its weights follow |
| Add a normalization technique | a function in `utils/normalization.py` returning a `Scale` |
| Change the normalization | `normalization=` in `EthicalModel.Config` (`MobilityModel.compute`), for every case |
| Add a case | a `Case` in `cases.py`; its weight Indexes in `config_vars.py` and in the root and `EthicalModel` `Inputs`; its model in `EthicalModel.compute`; i18n `ethical_case_{case}` |
| Add an effect type | an effect sub-model in `submodels/effects.py` and a case model that uses it, like `TicketBurdenEthicalModel` |
| Add a group axis | a `DomainAxis` and its `IntEnum` (`TOTAL = 0`) in `POPULATION` in `model/axis.py`; its columns in the steps; i18n `ethical_select_{axis}`, `ethical_{axis}_{member}` (lowercase, `total` included) |
| Change a default weight | the indicator's field in `cases.py` |
| Tune the effect | `i_e_k_scale` (all cases), `i_e_care_start` / `i_e_care_end`; the constants on top of `submodels/effects.py` (incl. `ACCEPT_ZONE_MIN/MAX`, with or without groups); with fragility groups: `i_e_forced_harm`, `i_e_lost_harm`, `i_e_max_extra_pt_time` |
| Change normalization years | `year` in `EthicalModel.Config` (`ETHICAL_YEAR` in `config_vars.py`); `AMPI_BASE_YEAR`, `AMPI_YEARS` in `utils/normalization.py` for `ampi_range` |

The changes from `main` and where the old code went are in [REFACTORING.md](REFACTORING.md).
